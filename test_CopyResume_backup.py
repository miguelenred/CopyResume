#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (pruebas del sistema de copias de seguridad) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Copias versionadas por bloques: incrementales, deduplicacion, compresion,
historial, ver/extraer una copia concreta (todo o parte), poda, comprobacion,
reanudacion y explorador interactivo; con el repositorio en local, FTP,
WebDAV, SFTP y (si se configura) SMB real.

Ejecutar / run:  python -m pytest test_CopyResume_backup.py -q
"""
import filecmp
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")
sys.path.insert(0, HERE)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m = _load("copyresume_bk", SCRIPT)
remote = _load("cr_remote_servers", os.path.join(HERE, "test_CopyResume_remote.py"))
HAVE_PARAMIKO = importlib.util.find_spec("paramiko") is not None
if HAVE_PARAMIKO:
    sftp = _load("cr_sftp_servers", os.path.join(HERE, "test_CopyResume_sftp.py"))

MB = 1024 * 1024


def run(args, timeout=300, env=None, stdin=None):
    return subprocess.run([sys.executable, SCRIPT] + args + ["--lines"],
                          capture_output=True, text=True, timeout=timeout,
                          env=env, input=stdin)


def same_tree(a, b):
    c = filecmp.dircmp(a, b, ignore=[".copyresume"])
    out = []

    def walk(x):
        out.extend(x.left_only + x.right_only + x.diff_files)
        for sub in x.subdirs.values():
            walk(sub)
    walk(c)
    if out:
        return False
    # dircmp compara por stat: se comprueba tambien el contenido
    for root, _d, files in os.walk(a):
        for f in files:
            pa = os.path.join(root, f)
            pb = os.path.join(b, os.path.relpath(pa, a))
            if not filecmp.cmp(pa, pb, shallow=False):
                return False
    return True


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="tbk_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        os.makedirs(os.path.join(self.src, "docs", "vacia_no"))
        os.makedirs(os.path.join(self.src, "vacia"))
        os.makedirs(os.path.join(self.src, "vm"))
        with open(os.path.join(self.src, "vm", "disco.img"), "wb") as f:
            f.write(os.urandom(6 * MB + 333))
        for i in range(12):
            with open(os.path.join(self.src, "docs", f"d{i:02d}.txt"), "w") as f:
                f.write(f"linea repetida {i}\n" * 3000)
        with open(os.path.join(self.src, "docs", "vacia_no", "cero.bin"), "wb"):
            pass
        with open(os.path.join(self.src, "acentos ñ é.txt"), "wb") as f:
            f.write("unicode".encode())
        self.env = dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)

    extra = []

    def r(self, args, **kw):
        kw.setdefault("env", self.env)
        return run(args + self.extra, **kw)

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r

    def bump(self, rel, data=None, offset=None):
        p = os.path.join(self.src, rel)
        t = os.stat(p).st_mtime_ns + 5_000_000_000
        if offset is not None:
            with open(p, "r+b") as f:
                f.seek(offset)
                f.write(data)
        else:
            with open(p, "ab") as f:
                f.write(data)
        os.utime(p, ns=(t, t))

    # ---- escenario completo, reutilizado por cada protocolo
    def scenario(self, repo, chunk_kb=256):
        r = self.ok(self.r([self.src, repo, "--backup", "--chunk-kb", str(chunk_kb)]))
        self.assertIn("Copia ", r.stdout)
        # sin cambios: no se lee nada y no se guarda nada
        r = self.ok(self.r([self.src, repo, "--backup"]))
        self.assertIn("Cambios: 0 archivos", r.stdout)
        self.assertIn("datos nuevos 0 B", r.stdout)
        # cambia 4 KB en medio del disco: se guarda ~1 bloque
        self.bump("vm/disco.img", os.urandom(4096), offset=3 * MB)
        os.remove(os.path.join(self.src, "docs", "d03.txt"))
        r = self.ok(self.r([self.src, repo, "--backup"]))
        self.assertIn("Cambios: 1 archivos", r.stdout)
        line = next(ln for ln in r.stdout.splitlines() if "datos nuevos" in ln)
        new = line.split("datos nuevos", 1)[1].split("->")[0]
        self.assertIn("KB", new, line)          # un bloque de 256 KB, no el disco entero
        # lista, imagen y extraccion de la copia actual
        r = self.ok(self.r([repo, "--list"]))
        self.assertIn("  3  ", r.stdout)
        r = self.ok(self.r([repo, "--show", "--at", "3"]))
        self.assertIn("* ", r.stdout)            # disco cambiado
        self.assertNotIn("d03.txt", r.stdout)    # borrado del origen: ya no consta
        r = self.ok(self.r([repo, "--show", "--at", "1"]))
        self.assertIn("d03.txt", r.stdout)       # sigue en la copia antigua
        out = os.path.join(self.dir, "rest3")
        self.ok(self.r([repo, out, "--restore"]))
        self.assertTrue(same_tree(self.src, out))
        self.assertTrue(os.path.isdir(os.path.join(out, "vacia")))
        # parte de una copia antigua: el archivo borrado vuelve
        out1 = os.path.join(self.dir, "rest1")
        self.ok(self.r([repo, out1, "--restore", "--at", "1", "--path", "docs/d03.txt"]))
        with open(os.path.join(out1, "docs", "d03.txt")) as f:
            self.assertEqual(f.read(), "linea repetida 3\n" * 3000)
        self.assertFalse(os.path.exists(os.path.join(out1, "vm")))
        # poda y comprobacion completa
        self.ok(self.r([repo, "--prune", "--keep", "1"]))
        r = self.ok(self.r([repo, "--list"]))
        self.assertNotIn("  2  ", r.stdout)
        r = self.ok(self.r([repo, "--check", "--verify-sha256"]))
        self.assertIn("Repositorio correcto", r.stdout)


class TestBackupLocal(Base):
    def test_full_scenario(self):
        self.scenario(os.path.join(self.dir, "repo"))

    def test_dedup_and_compression_save_space(self):
        repo = os.path.join(self.dir, "repo")
        with open(os.path.join(self.src, "docs", "copia.txt"), "w") as f:
            f.write("linea repetida 0\n" * 3000)          # = d00.txt
        self.ok(run([self.src, repo, "--backup", "--parity", "0"]))
        used = sum(os.path.getsize(os.path.join(r, f))
                   for r, _d, fs in os.walk(os.path.join(repo, "packs")) for f in fs
                   if f.endswith(".pack"))
        raw = sum(os.path.getsize(os.path.join(r, f))
                  for r, _d, fs in os.walk(self.src) for f in fs)
        # el disco aleatorio no comprime; los textos casi desaparecen
        self.assertLess(used, raw - 300_000)
        self.assertLess(used, 6 * MB + 200_000)

    def test_prune_frees_space(self):
        repo = os.path.join(self.dir, "repo")
        self.ok(run([self.src, repo, "--backup"]))
        with open(os.path.join(self.src, "vm", "disco.img"), "wb") as f:
            f.write(os.urandom(6 * MB))
        self.ok(run([self.src, repo, "--backup"]))

        def size():
            return sum(os.path.getsize(os.path.join(r, f))
                       for r, _d, fs in os.walk(os.path.join(repo, "packs")) for f in fs)
        before = size()
        r = self.ok(run([repo, "--prune", "--keep", "1"]))
        self.assertIn("liberados", r.stdout)
        self.assertLess(size(), before - 5 * MB)
        out = os.path.join(self.dir, "out")
        self.ok(run([repo, out, "--restore"]))
        self.assertTrue(same_tree(self.src, out))

    def test_keep_runs_after_backup(self):
        repo = os.path.join(self.dir, "repo")
        for i in range(4):
            self.bump(f"docs/d{i:02d}.txt", b"x")
            self.ok(run([self.src, repo, "--backup", "--keep", "2"]))
        r = self.ok(run([repo, "--list"]))
        self.assertEqual(sum(1 for ln in r.stdout.splitlines()
                             if ln.strip()[:1].isdigit()), 2)

    def test_check_detects_corruption_without_parity(self):
        repo = os.path.join(self.dir, "repo")
        self.ok(run([self.src, repo, "--backup", "--parity", "0"]))
        R = m.Repo(m.LOCAL, repo).open()
        R.load_index()
        h, ent = next((h, e) for h, e in R.index.items() if e[5] == m.KIND_DATA
                      and e[2] > 1000)
        with open(R.pack_path(R.packs[ent[0]]), "r+b") as f:
            f.seek(ent[1] + 500)
            f.write(b"\xff" * 64)
        r = run([repo, "--check", "--verify-sha256"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("irrecuperables", r.stdout)
        self.assertIn("afectados", r.stdout)

    def test_restore_is_resumable_and_skips_equal(self):
        repo = os.path.join(self.dir, "repo")
        self.ok(run([self.src, repo, "--backup"]))
        out = os.path.join(self.dir, "out")
        self.ok(run([repo, out, "--restore"]))
        r = self.ok(run([repo, out, "--restore"]))
        self.assertIn("0 archivos escritos", r.stdout)

    def test_interrupted_backup_reuses_uploaded_data(self):
        repo = os.path.join(self.dir, "repo")
        with open(os.path.join(self.src, "vm", "grande.img"), "wb") as f:
            f.write(os.urandom(80 * MB))
        p = subprocess.Popen([sys.executable, SCRIPT, self.src, repo, "--backup",
                              "--bwlimit", "20M", "--lines"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        while time.time() - t0 < 60 and p.poll() is None:
            idx = os.path.join(repo, "index")
            if os.path.isdir(idx) and any(n.endswith(".idx") for n in os.listdir(idx)):
                break
            time.sleep(0.1)
        p.kill()
        p.wait(timeout=20)
        r = self.ok(run([self.src, repo, "--backup"]))
        line = next(ln for ln in r.stdout.splitlines() if "datos nuevos" in ln)
        self.assertNotIn("datos nuevos 86", line)    # no se volvio a subir todo
        out = os.path.join(self.dir, "out")
        self.ok(run([repo, out, "--restore"]))
        self.assertTrue(same_tree(self.src, out))

    def test_select_by_date_and_negative_index(self):
        repo = os.path.join(self.dir, "repo")
        self.ok(run([self.src, repo, "--backup"]))
        self.bump("docs/d00.txt", b"v2")
        self.ok(run([self.src, repo, "--backup"]))
        r = self.ok(run([repo, "--show", "--at", "-2", "--path", "docs"]))
        self.assertIn("d00.txt", r.stdout)
        r = self.ok(run([repo, "--show", "--at", "2999-01-01"]))
        r = run([repo, "--show", "--at", "1999-01-01"])
        self.assertEqual(r.returncode, 1)

    def test_browse_interactive_extract(self):
        repo = os.path.join(self.dir, "repo")
        self.ok(run([self.src, repo, "--backup"]))
        out = os.path.join(self.dir, "elegido")
        # elegir la ultima copia, entrar en 'docs', marcar 2 archivos, extraer
        cmds = "\n".join(["", "1", "m 3,4", "l", f"x {out}", "q"]) + "\n"
        r = run([repo, "--browse"], stdin=cmds)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        got = []
        for root, _d, fs in os.walk(out):
            got += [os.path.relpath(os.path.join(root, f), out).replace("\\", "/")
                    for f in fs]
        self.assertEqual(len(got), 2, r.stdout[-2000:])
        self.assertTrue(all(g.startswith("docs/") for g in got))

    def test_repo_refuses_non_empty_folder(self):
        busy = os.path.join(self.dir, "ocupada")
        os.makedirs(busy)
        with open(os.path.join(busy, "algo.txt"), "w") as f:
            f.write("x")
        r = run([self.src, busy, "--backup"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("no esta vacio", r.stdout)


class TestBackupResilience(Base):
    """Bloques danados: paridad, copia de los arboles, rescate parcial,
    reparacion desde el origen, indices perdidos y fichas danadas."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.dir, "repo")
        self.ok(run([self.src, self.repo, "--backup", "--chunk-kb", "256"]))
        self.R = m.Repo(m.LOCAL, self.repo).open()
        self.R.load_index()
        snap = self.R.snapshots()[-1]
        files = {}
        m._flatten_tree(self.R, bytes.fromhex(snap["root"]), "", files)
        self.disk_hashes = self.R.content_hashes(files["vm/disco.img"][2][1])
        self.root = bytes.fromhex(snap["root"])
        self.R.close_readers()      # abierto, Windows no dejaria borrarlo

    def corrupt(self, h, primary=True):
        ent = self.R.index[h] if primary else self.R.alt[h][0]
        pn, off, slen = ent[0], ent[1], ent[2]
        path = self.R.pack_path(self.R.packs[pn])
        with open(path, "r+b") as f:
            f.seek(off + slen // 2)
            f.write(os.urandom(32))

    def restore_ok(self):
        out = os.path.join(self.dir, "out")
        shutil.rmtree(out, ignore_errors=True)
        r = run([self.repo, out, "--restore"])
        return r, out

    def test_parity_repairs_on_the_fly_and_repair_rewrites(self):
        self.corrupt(self.disk_hashes[3])
        r, out = self.restore_ok()
        self.ok(r)
        self.assertIn("reparado con la paridad", r.stdout)
        self.assertTrue(same_tree(self.src, out))
        r = run([self.repo, "--check", "--verify-sha256"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("--check --repair", r.stdout)
        self.ok(run([self.repo, "--check", "--repair"]))
        r = self.ok(run([self.repo, "--check", "--verify-sha256"]))
        self.assertIn("Repositorio correcto", r.stdout)
        self.assertNotIn("reparado", r.stdout)

    def test_tree_copy_survives_damaged_tree(self):
        self.corrupt(self.root)                 # arbol raiz, copia principal
        r = self.ok(run([self.repo, "--show"]))
        self.assertIn("disco.img", r.stdout)
        r, out = self.restore_ok()
        self.ok(r)
        self.assertTrue(same_tree(self.src, out))

    def same_group_pair(self):
        """Dos bloques seguidos del disco en el MISMO grupo de paridad."""
        for i in range(len(self.disk_hashes) - 1):
            a, b = self.disk_hashes[i], self.disk_hashes[i + 1]
            ea, eb = self.R.index[a], self.R.index[b]
            if ea[0] != eb[0]:
                continue
            head = self.R._par_info(ea[0])[0]
            mem = head["m"]
            ia = next(k for k, (o, _s) in enumerate(mem) if o == ea[1])
            ib = next(k for k, (o, _s) in enumerate(mem) if o == eb[1])
            for start, count, _ml, _po in head["g"]:
                if start <= ia < start + count and start <= ib < start + count:
                    return i, a, b
        self.skipTest("no hay dos bloques en el mismo grupo")

    def test_salvage_when_unrecoverable(self):
        # dos bloques del MISMO grupo de paridad: la paridad no basta
        i, a, b = self.same_group_pair()
        self.corrupt(a)
        self.corrupt(b)
        r, out = self.restore_ok()
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("recuperados en parte", r.stdout)
        bad = os.path.join(out, "vm", "disco.img.DANADO")
        self.assertTrue(os.path.exists(bad))
        self.assertTrue(os.path.exists(bad + ".txt"))
        self.assertFalse(os.path.exists(os.path.join(out, "vm", "disco.img")))
        with open(os.path.join(self.src, "vm", "disco.img"), "rb") as a, open(bad, "rb") as b:
            orig, got = a.read(), b.read()
        self.assertEqual(len(orig), len(got))
        q = 256 * 1024
        self.assertEqual(got[:i * q], orig[:i * q])                 # antes, intacto
        self.assertEqual(got[i * q:(i + 2) * q], b"\0" * (2 * q))   # los 2, a ceros
        self.assertEqual(got[(i + 2) * q:], orig[(i + 2) * q:])     # el resto intacto
        # los demas archivos salen bien
        with open(os.path.join(out, "docs", "d01.txt")) as f:
            self.assertEqual(f.read(), "linea repetida 1\n" * 3000)

    def test_repair_from_source_folder(self):
        _i, a, b = self.same_group_pair()
        self.corrupt(a)
        self.corrupt(b)
        r = run([self.repo, "--check", "--repair", "--repair-from", self.src])
        self.assertIn("recuperados", r.stdout)
        r = self.ok(run([self.repo, "--check", "--verify-sha256"]))
        r, out = self.restore_ok()
        self.ok(r)
        self.assertTrue(same_tree(self.src, out))

    def test_lost_index_is_rebuilt_from_packs(self):
        idx = os.path.join(self.repo, "index")
        for n in os.listdir(idx):
            os.remove(os.path.join(idx, n))
        self.ok(run([self.repo, "--check", "--repair"]))
        r, out = self.restore_ok()
        self.ok(r)
        self.assertTrue(same_tree(self.src, out))

    def test_damaged_snapshot_file_uses_its_copy(self):
        snaps = os.path.join(self.repo, "snapshots")
        name = os.listdir(snaps)[0]
        with open(os.path.join(snaps, name), "w") as f:
            f.write("{basura")
        r = self.ok(run([self.repo, "--list"]))
        self.assertIn("  1  ", r.stdout)
        r, out = self.restore_ok()
        self.ok(r)

    def test_backup_verify(self):
        self.bump("docs/d00.txt", b"mas")
        r = self.ok(run([self.src, self.repo, "--backup", "--verify-sha256"]))
        self.assertIn("verificacion correcta", r.stdout)


class TestBackupFTP(Base):
    def test_full_scenario_ftp(self):
        srv = os.path.join(self.dir, "ftp")
        os.makedirs(srv)
        with remote.MiniFTP(srv) as s:
            self.scenario(s.url("/repo", "u", "p"))


class TestBackupDAV(Base):
    def test_full_scenario_webdav(self):
        srv = os.path.join(self.dir, "dav")
        os.makedirs(srv)
        with remote.MiniDAV(srv) as s:
            self.scenario(s.url("/repo", "u", "p"))


@unittest.skipUnless(HAVE_PARAMIKO, "paramiko no esta instalado")
class TestBackupSFTP(Base):
    def test_full_scenario_sftp(self):
        srv = os.path.join(self.dir, "sftp")
        os.makedirs(srv)
        with sftp.MiniSFTP(srv) as s:
            self.scenario(s.url("/repo"))


@unittest.skipUnless(os.environ.get("CR_SMB_URL") and os.environ.get("CR_SMB_USER")
                     and importlib.util.find_spec("smbclient"),
                     "define CR_SMB_URL/CR_SMB_USER/CR_SMB_PASSWORD para SMB real")
class TestBackupSMB(Base):
    def test_full_scenario_smb(self):
        import uuid
        url = os.environ["CR_SMB_URL"].rstrip("/") + "/bk-" + uuid.uuid4().hex[:8]
        user, pw = os.environ["CR_SMB_USER"], os.environ.get("CR_SMB_PASSWORD", "")
        self.env.update(COPYRESUME_PASSWORD=pw)
        self.extra = ["--user", user]
        try:
            self.scenario(url)
        finally:
            try:
                info = m.parse_remote(url)
                info["user"], info["pw"] = user, pw
                fs = m.SMBVFS(info, 30, {})
                fs.rmtree(fs.base)
                fs.close()
            except Exception:
                pass


class TestRetentionPolicy(unittest.TestCase):
    def test_keep_daily_weekly_monthly(self):
        day = 86400 * 10 ** 9
        base = int(time.mktime((2026, 6, 15, 12, 0, 0, 0, 0, -1))) * 10 ** 9
        snaps = [{"_name": f"s{i}", "time_ns": base - i * day // 2} for i in range(120)]
        keep = m.snapshots_to_keep(snaps, keep=3, daily=7, weekly=4, monthly=3)
        self.assertIn("s0", keep)                        # la ultima siempre
        self.assertTrue({"s0", "s1", "s2"} <= keep)
        self.assertLess(len(keep), 25)
        self.assertGreaterEqual(len(keep), 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
