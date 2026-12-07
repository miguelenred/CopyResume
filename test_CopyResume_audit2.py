#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (pruebas de regresion de la auditoria final) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Una prueba por cada fallo importante de la auditoria final (copias de
seguridad, flujos FTP/WebDAV, motor local y remotos), para que no vuelva a
aparecer. Ejecutar / run:  python -m pytest test_CopyResume_audit2.py -q
"""
import argparse
import importlib.util
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")
sys.path.insert(0, HERE)

_spec = importlib.util.spec_from_file_location("copyresume_audit2", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

import test_CopyResume_remote as tr  # noqa: E402  (mini servidores FTP/WebDAV)

MB = 1024 * 1024


def run(args, timeout=240, **kw):
    return subprocess.run([sys.executable, SCRIPT] + args + ["--lines"],
                          capture_output=True, text=True, timeout=timeout, **kw)


def rd(p):
    with open(p, "rb") as f:
        return f.read()


def wr(p, data, mtime=None):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="taud2_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        self.dst = os.path.join(self.dir, "dst")
        os.makedirs(self.src)
        os.makedirs(self.dst)

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r

    def no_tb(self, r):
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r


# =========================================================== copias de seguridad
class TestBackupAudit(Base):
    def repo(self):
        return os.path.join(self.dir, "repo")

    def test_restore_never_writes_outside_destination(self):
        wr(os.path.join(self.src, "ok.txt"), b"bien")
        self.ok(run([self.src, self.repo(), "--backup"]))
        R = m.Repo(m.LOCAL, self.repo()).open()
        R.load_index()
        snap = R.snapshots()[-1]
        files = {}
        m._flatten_tree(R, bytes.fromhex(snap["root"]), "", files)
        content = files["ok.txt"][2][1]
        evil = ["../fuera.txt", "..", "a/../../fuera2.txt"]
        if os.name == "nt":
            evil += ["..\\fuera3.txt", "C:\\fuera4.txt", "x:ads"]
        entries = [[n, "f", 4, files["ok.txt"][1], content] for n in evil]
        entries.append(["ok.txt", "f", 4, files["ok.txt"][1], content])
        root = R.put_json({"e": entries}, m.KIND_TREE)
        R.flush()
        bad = dict(snap, id="badbad01", root=root.hex(), time_ns=snap["time_ns"] + 10**9)
        bad.pop("_name", None)
        bad.pop("sum", None)
        R.write_snapshot(bad)
        out = os.path.join(self.dir, "out", "dentro")
        r = self.no_tb(run([self.repo(), out, "--restore"]))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(rd(os.path.join(out, "ok.txt")), b"bien")
        for p in ("fuera.txt", "fuera2.txt", "fuera3.txt"):
            self.assertFalse(os.path.exists(os.path.join(self.dir, "out", p)), p)
        self.assertFalse(os.path.exists("C:\\fuera4.txt"))

    def test_prune_refuses_when_an_index_is_unreadable(self):
        wr(os.path.join(self.src, "a.bin"), os.urandom(300_000))
        self.ok(run([self.src, self.repo(), "--backup"]))
        wr(os.path.join(self.src, "b.bin"), os.urandom(300_000))
        self.ok(run([self.src, self.repo(), "--backup"]))
        idx = os.path.join(self.repo(), "index")
        name = sorted(os.listdir(idx))[0]
        with open(os.path.join(idx, name), "r+b") as f:
            f.write(b"XX")
        before = sorted(os.listdir(os.path.join(self.repo(), "packs", "20")))
        r = self.no_tb(run([self.repo(), "--prune", "--keep", "1"]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no se poda", r.stdout)
        self.assertEqual(before, sorted(os.listdir(os.path.join(self.repo(), "packs", "20"))))
        self.ok(run([self.repo(), "--check", "--repair"]))
        self.ok(run([self.repo(), "--prune", "--keep", "1"]))
        out = os.path.join(self.dir, "out")
        self.ok(run([self.repo(), out, "--restore"]))
        self.assertEqual(rd(os.path.join(out, "b.bin")), rd(os.path.join(self.src, "b.bin")))

    def test_repack_keeps_damaged_block_repairable(self):
        keep = os.urandom(MB)
        wr(os.path.join(self.src, "keep.bin"), keep)
        wr(os.path.join(self.src, "drop.bin"), os.urandom(6 * MB))
        self.ok(run([self.src, self.repo(), "--backup", "--chunk-kb", "256"]))
        os.remove(os.path.join(self.src, "drop.bin"))
        self.ok(run([self.src, self.repo(), "--backup"]))
        R = m.Repo(m.LOCAL, self.repo()).open()
        R.load_index()
        files = {}
        m._flatten_tree(R, bytes.fromhex(R.snapshots()[-1]["root"]), "", files)
        h = R.content_hashes(files["keep.bin"][2][1])[1]
        pn, off, slen = R.index[h][:3]
        with open(R.pack_path(R.packs[pn]), "r+b") as f:
            f.seek(off + slen // 2)
            f.write(os.urandom(32))
        self.ok(run([self.repo(), "--prune", "--keep", "1"]))
        out = os.path.join(self.dir, "out")
        r = self.ok(run([self.repo(), out, "--restore"]))
        self.assertNotIn("irrecuperable", r.stdout)
        self.assertEqual(rd(os.path.join(out, "keep.bin")), keep)

    def test_retention_is_per_source(self):
        a, b = os.path.join(self.dir, "docs"), os.path.join(self.dir, "fotos")
        wr(os.path.join(a, "d.txt"), b"docs")
        wr(os.path.join(b, "f.txt"), b"fotos")
        self.ok(run([a, self.repo(), "--backup", "--keep", "3"]))
        self.ok(run([b, self.repo(), "--backup", "--keep", "3"]))
        self.ok(run([b, self.repo(), "--backup", "--keep", "1"]))
        r = self.ok(run([self.repo(), "--list"]))
        self.assertIn("docs", r.stdout)
        self.assertIn("fotos", r.stdout)

    def test_new_source_does_not_reuse_other_source_files(self):
        a, b = os.path.join(self.dir, "A"), os.path.join(self.dir, "B")
        t = time.time() - 1000
        wr(os.path.join(a, "cfg.txt"), b"password=AAAA", mtime=t)
        wr(os.path.join(b, "cfg.txt"), b"password=BBBB", mtime=t)
        self.ok(run([a, self.repo(), "--backup"]))
        self.ok(run([b, self.repo(), "--backup"]))
        out = os.path.join(self.dir, "out")
        self.ok(run([self.repo(), out, "--restore", "--at", "-1"]))
        self.assertEqual(rd(os.path.join(out, "cfg.txt")), b"password=BBBB")

    def test_damaged_snapshot_record_falls_back_to_its_copy(self):
        wr(os.path.join(self.src, "a.txt"), b"uno")
        self.ok(run([self.src, self.repo(), "--backup"]))
        snaps = os.path.join(self.repo(), "snapshots")
        name = os.listdir(snaps)[0]
        d = json.loads(rd(os.path.join(snaps, name)))
        root = d["root"]
        d["root"] = ("0" if root[0] != "0" else "1") + root[1:]     # un caracter
        wr(os.path.join(snaps, name), json.dumps(d).encode())
        out = os.path.join(self.dir, "out")
        self.ok(run([self.repo(), out, "--restore"]))
        self.assertEqual(rd(os.path.join(out, "a.txt")), b"uno")
        r = self.no_tb(run([self.repo(), "--check"]))
        self.assertEqual(r.returncode, 1)
        self.ok(run([self.repo(), "--check", "--repair"]))
        self.ok(run([self.repo(), "--check"]))

    def test_at_with_invalid_or_extreme_dates(self):
        wr(os.path.join(self.src, "a.txt"), b"uno")
        self.ok(run([self.src, self.repo(), "--backup"]))
        r = self.no_tb(run([self.repo(), "--show", "--at", "2026-13-45"]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("fecha no valida", r.stdout)
        self.ok(run([self.repo(), "--show", "--at", "9999-12-31"]))
        r = self.no_tb(run([self.repo(), "--show", "--at", "0001-01-01"]))
        self.assertEqual(r.returncode, 1)

    def test_deep_check_sees_lost_parity_and_repair_rebuilds_it(self):
        wr(os.path.join(self.src, "a.bin"), os.urandom(2 * MB))
        self.ok(run([self.src, self.repo(), "--backup"]))
        for root, _d, fs in os.walk(os.path.join(self.repo(), "packs")):
            for f in fs:
                if f.endswith(".par"):
                    os.remove(os.path.join(root, f))
        r = self.no_tb(run([self.repo(), "--check", "--verify-sha256"]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("paridad", r.stdout)
        self.ok(run([self.repo(), "--check", "--repair"]))
        self.ok(run([self.repo(), "--check", "--verify-sha256"]))

    def test_finished_packs_without_index_are_reused(self):
        # el proceso murio despues de terminar los paquetes y antes de
        # escribir sus indices y la ficha: la copia siguiente los reutiliza
        wr(os.path.join(self.src, "big.bin"), os.urandom(3 * MB))
        self.ok(run([self.src, self.repo(), "--backup"]))
        for d in ("index", "snapshots", "snapshots-copia"):
            p = os.path.join(self.repo(), d)
            for n in os.listdir(p):
                os.remove(os.path.join(p, n))
        r = self.ok(run([self.src, self.repo(), "--backup"]))
        self.assertIn("se reutilizan", r.stdout)
        self.assertIn("datos nuevos 0 B", r.stdout)
        out = os.path.join(self.dir, "out")
        self.ok(run([self.repo(), out, "--restore"]))
        self.assertEqual(rd(os.path.join(out, "big.bin")), rd(os.path.join(self.src, "big.bin")))

    def test_deleted_files_gone_from_latest_but_kept_in_older(self):
        wr(os.path.join(self.src, "docs", "a.txt"), b"a")
        wr(os.path.join(self.src, "docs", "b.txt"), b"b")
        wr(os.path.join(self.src, "fotos", "c.jpg"), b"c")
        self.ok(run([self.src, self.repo(), "--backup"]))
        os.remove(os.path.join(self.src, "docs", "b.txt"))
        shutil.rmtree(os.path.join(self.src, "fotos"))
        self.ok(run([self.src, self.repo(), "--backup"]))
        last = self.ok(run([self.repo(), "--show"])).stdout
        self.assertNotIn("b.txt", last)
        self.assertNotIn("fotos", last)
        first = self.ok(run([self.repo(), "--show", "--at", "1"])).stdout
        self.assertIn("b.txt", first)
        self.assertIn("c.jpg", first)


# =========================================================== FTP / WebDAV
class _FTP550(tr._FTPHandler):
    """Servidor FTP que no deja listar la carpeta 'fotos'."""

    def _dispatch(self, verb, arg):
        if verb in ("NLST", "LIST", "MLSD") and "fotos" in (arg or ""):
            self._say("550 Permission denied")
            return None
        return super()._dispatch(verb, arg)


class TestStreamAudit(Base):
    def test_ftp_sync_rewrites_block_zero_of_several_files(self):
        srv = os.path.join(self.dir, "srv")
        os.makedirs(os.path.join(srv, "data"))
        for n in ("a.bin", "b.bin"):
            wr(os.path.join(self.src, n), os.urandom(3 * MB))
        with tr.MiniFTP(srv) as ftp:
            url = ftp.url("/data")
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
            time.sleep(1.1)
            for n in ("a.bin", "b.bin"):
                p = os.path.join(self.src, n)
                data = bytearray(rd(p))
                data[:16] = b"BLOQUE CERO NUEV"
                wr(p, bytes(data))
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
        for n in ("a.bin", "b.bin"):
            self.assertEqual(rd(os.path.join(srv, "data", n)), rd(os.path.join(self.src, n)))

    def test_interrupted_delta_is_resumed_never_published_mixed(self):
        srv = os.path.join(self.dir, "srv")
        os.makedirs(os.path.join(srv, "data"))
        v1 = os.urandom(4 * MB)
        p = wr(os.path.join(self.src, "big.bin"), v1)
        with tr.MiniFTP(srv) as ftp:
            url = ftp.url("/data")
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
            time.sleep(1.1)
            v2 = bytearray(v1)
            v2[MB:MB + 4] = b"NEW1"
            v2[2 * MB:2 * MB + 4] = b"NEW2"
            wr(p, bytes(v2))
            # se corta justo despues de reescribir el PRIMER bloque distinto
            code = (
                "import sys, importlib.util\n"
                f"spec = importlib.util.spec_from_file_location('cr', r'{SCRIPT}')\n"
                "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
                "orig = m.FTPEnd.patch\n"
                "def patch(self, *a):\n"
                "    r = orig(self, *a)\n"
                "    raise KeyboardInterrupt\n"
                "m.FTPEnd.patch = patch\n"
                f"sys.argv = ['CopyResume.py', r'{self.src}', '{url}', '--sync', "
                "'--block-mb', '1', '--lines']\n"
                "m.main()\n")
            r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                               text=True, timeout=120)
            self.assertEqual(r.returncode, 130, r.stdout + r.stderr)
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
        self.assertEqual(rd(os.path.join(srv, "data", "big.bin")), bytes(v2))

    def test_ftp_listing_error_does_not_empty_the_mirror(self):
        srv = os.path.join(self.dir, "srv")
        wr(os.path.join(srv, "data", "fotos", "1.jpg"), b"uno")
        wr(os.path.join(srv, "data", "a.txt"), b"a")
        handler = type("H", (_FTP550,), {"root": srv, "no_size": False,
                                          "reject_login": False})
        s = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        s.daemon_threads = True
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            wr(os.path.join(self.dst, "fotos", "1.jpg"), b"uno")
            url = f"ftp://127.0.0.1:{s.server_address[1]}/data"
            r = self.no_tb(run([url, self.dst, "--mirror", "--mirror-delete-delay", "0"]))
        finally:
            s.shutdown()
            s.server_close()
        self.assertEqual(r.returncode, 1)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "fotos", "1.jpg")))

    def test_dav_sync_without_partial_updates_uploads_whole(self):
        srv = os.path.join(self.dir, "srv")
        os.makedirs(os.path.join(srv, "data"))
        p = wr(os.path.join(self.src, "big.bin"), os.urandom(3 * MB))
        with tr.MiniDAV(srv) as dav:
            url = dav.url("/data")
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
            time.sleep(1.1)
            data = bytearray(rd(p))
            data[MB + 10:MB + 20] = b"0123456789"
            wr(p, bytes(data))
            self.ok(run([self.src, url, "--sync", "--block-mb", "1"]))
        self.assertEqual(rd(os.path.join(srv, "data", "big.bin")), bytes(data))

    def test_small_partial_is_restarted_not_mixed(self):
        srv = os.path.join(self.dir, "srv")
        os.makedirs(os.path.join(srv, "data"))
        new = b"N" * 4096 + b"x" * 60000
        wr(os.path.join(self.src, "s.bin"), new)
        wr(os.path.join(srv, "data", "s.bin.cpypart"), b"O" * 4096 + b"x" * 30000)
        with tr.MiniFTP(srv) as ftp:
            self.ok(run([self.src, ftp.url("/data")]))
        self.assertEqual(rd(os.path.join(srv, "data", "s.bin")), new)


# =========================================================== motor local
class TestLocalAudit(Base):
    def test_no_empty_dirs_with_new_subfolders(self):
        wr(os.path.join(self.src, "sub", "deep", "x.txt"), b"x")
        self.ok(run([self.src, self.dst, "--no-empty-dirs"]))
        self.assertEqual(rd(os.path.join(self.dst, "sub", "deep", "x.txt")), b"x")

    def test_mirror_delay_zero_keeps_earlier_quarantine(self):
        wr(os.path.join(self.src, "a.txt"), b"a")
        wr(os.path.join(self.dst, "viejo.docx"), b"importante")
        self.ok(run([self.src, self.dst, "--mirror"]))
        wr(os.path.join(self.dst, "otro.tmp"), b"tmp")
        self.ok(run([self.src, self.dst, "--mirror", "--mirror-delete-delay", "0"]))
        found = [f for r, _d, fs in os.walk(os.path.join(self.dst, ".mirror-trash"))
                 for f in fs]
        self.assertIn("viejo.docx", found)

    def test_mirror_converges_when_file_becomes_folder_and_back(self):
        wr(os.path.join(self.src, "a"), b"archivo")
        self.ok(run([self.src, self.dst, "--mirror"]))
        os.remove(os.path.join(self.src, "a"))
        wr(os.path.join(self.src, "a", "b.txt"), b"ahora carpeta")
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertEqual(rd(os.path.join(self.dst, "a", "b.txt")), b"ahora carpeta")
        shutil.rmtree(os.path.join(self.src, "a"))
        wr(os.path.join(self.src, "a"), b"otra vez archivo")
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertEqual(rd(os.path.join(self.dst, "a")), b"otra vez archivo")

    def test_moved_file_with_same_ends_but_other_middle_is_fixed(self):
        t = time.time() - 1000
        a = b"\0" * MB + os.urandom(2 * MB) + b"\0" * MB
        b = b"\0" * MB + os.urandom(2 * MB) + b"\0" * MB
        wr(os.path.join(self.src, "disk_a.img"), a, mtime=t)
        self.ok(run([self.src, self.dst, "--mirror"]))
        os.remove(os.path.join(self.src, "disk_a.img"))
        wr(os.path.join(self.src, "disk_b.img"), b, mtime=t)
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertEqual(rd(os.path.join(self.dst, "disk_b.img")), b)

    def test_filter_file_keeps_hash_inside_names(self):
        wr(os.path.join(self.src, "Notas #1.txt"), b"n")
        wr(os.path.join(self.src, "b.txt"), b"b")
        ff = wr(os.path.join(self.dir, "f.txt"), b"exclude Notas #1.txt   # comentario\n")
        self.ok(run([self.src, self.dst, "--filter-file", ff]))
        self.assertFalse(os.path.exists(os.path.join(self.dst, "Notas #1.txt")))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "b.txt")))

    def test_torn_journal_is_cut_exactly_after_last_good_line(self):
        dst = os.path.join(self.dst, "f.bin")
        wr(dst + m.PART, b"\0" * (2 * MB))
        m.state_create(dst, 3 * MB, 123, MB)
        m.state_append(dst, m.journal_line(0, "a" * 16))
        m.state_append(dst, m.journal_line(1, "b" * 16))
        with open(dst + m.STATE, "ab") as f:
            f.write(b"2 cccc\xff\xfe\xfd")
        done, _why = m.state_load(dst, 3 * MB, 123, MB, 3)
        self.assertEqual(sorted(done), [0, 1])
        self.assertTrue(rd(dst + m.STATE).endswith(m.journal_line(1, "b" * 16).encode()))

    def test_remote_names_that_escape_are_ignored(self):
        class FakeRemote:
            remote = True

            def scandir(self, path):
                return [("ok.txt", "file", False, 1, 0),
                        ("..", "dir", False, None, None),
                        ("..\\fuera.txt", "file", False, 1, 0),
                        ("a/b", "file", False, 1, 0)]

            def join(self, a, *p):
                return "/".join((a,) + p)
        names = [f for _dp, _d, files, _o, _m in m.fs_walk(FakeRemote(), "/x") for f in files]
        self.assertEqual(names, ["ok.txt"])

    @unittest.skipIf(os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0,
                     "como root todo se puede leer")
    def test_unreadable_subfolder_does_not_stop_the_copy(self):
        wr(os.path.join(self.src, "ok", "a.txt"), b"a")
        priv = os.path.join(self.src, "privado")
        wr(os.path.join(priv, "s.txt"), b"s")
        wr(os.path.join(self.dst, "privado", "s.txt"), b"copia anterior")
        if os.name == "nt":
            # solo listar/leer (RD): con RX se niega tambien leer los permisos
            # y luego icacls no puede quitar la regla (la carpeta no se borraba)
            user = os.environ.get("USERNAME", "")
            subprocess.run(["icacls", priv, "/deny", f"{user}:(OI)(CI)(RD)"],
                           capture_output=True)
        else:
            os.chmod(priv, 0)
        try:
            r = self.no_tb(run([self.src, self.dst, "--mirror"]))
        finally:
            if os.name == "nt":
                subprocess.run(["icacls", priv, "/remove:d", user], capture_output=True)
            else:
                os.chmod(priv, 0o755)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(rd(os.path.join(self.dst, "ok", "a.txt")), b"a")
        self.assertEqual(rd(os.path.join(self.dst, "privado", "s.txt")), b"copia anterior")


# =========================================================== remotos
class TestRemoteAudit(unittest.TestCase):
    def ns(self, **kw):
        base = dict(user=None, password=None, password_file=None, ask_password=False,
                    src_user=None, src_password=None, src_password_file=None,
                    dst_user=None, dst_password=None, dst_password_file=None,
                    smb_auth="negotiate")
        base.update(kw)
        return argparse.Namespace(**base)

    def test_side_password_file_wins_over_generic_password(self):
        d = tempfile.mkdtemp()
        try:
            f = wr(os.path.join(d, "pw.txt"), b"CLAVE_ORIGEN\n")
            info = m.parse_remote("ftp://ana@h/x")
            out = m.resolve_credentials(info, self.ns(src_password_file=f,
                                                      password="GENERICA"), "src")
            self.assertEqual(out["pw"], "CLAVE_ORIGEN")
            out = m.resolve_credentials(info, self.ns(password="GENERICA"), "dst")
            self.assertEqual(out["pw"], "GENERICA")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipIf(importlib.util.find_spec("paramiko") is None, "sin paramiko")
    def test_bad_known_hosts_line_is_skipped(self):
        import paramiko
        d = tempfile.mkdtemp()
        old = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
        try:
            key = paramiko.RSAKey.generate(1024)
            wr(os.path.join(d, ".ssh", "known_hosts"),
               (f"otro.servidor ssh-rsa AAAAB3NzaC1yc2E\n"
                f"bueno.servidor ssh-rsa {key.get_base64()}\n").encode())
            os.environ["HOME"] = os.environ["USERPROFILE"] = d
            v = object.__new__(m.SFTPVFS)
            v.paramiko = paramiko
            client = v._new_client()
            self.assertIsNotNone(client.get_host_keys().lookup("bueno.servidor"))
        finally:
            for k, val in old.items():
                if val is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = val
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
