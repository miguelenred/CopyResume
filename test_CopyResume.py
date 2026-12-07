#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume 1.0.0 (pruebas) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Pruebas de CopyResume.py / Tests for CopyResume.py.

Ejecutar / run:  python3 test_CopyResume.py
(o pytest test_CopyResume.py)
"""
import errno
import filecmp
import importlib.util
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

# Windows no tiene SIGKILL: se usa SIGTERM (TerminateProcess).
KILL = getattr(signal, "SIGKILL", signal.SIGTERM)

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")

_spec = importlib.util.spec_from_file_location("copyresume", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def run(args, timeout=120, **kw):
    return subprocess.run([sys.executable, SCRIPT] + args,
                          capture_output=True, text=True, timeout=timeout, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="t4_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        self.dst = os.path.join(self.dir, "dst")
        os.makedirs(self.src)
        os.makedirs(self.dst)

    def w(self, rel, data=b"hola"):
        p = os.path.join(self.src, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        return p


# ----------------------------------------------------------------- filtros
class TestFilters(unittest.TestCase):
    def test_glob_backslash_cmd(self):
        # cmd/PowerShell envia \*.txt -> la barra delante de comodin se ignora
        f = m.Filters([], ["\\*.txt"])
        self.assertFalse(f.file_ok("a/b/x.txt"))
        self.assertTrue(f.file_ok("a/b/x.pdf"))
        # barra invertida normal = separador de ruta de Windows
        f = m.Filters([], ["docs\\temp"])
        self.assertFalse(f.file_ok("docs/temp/x.txt"))
        self.assertTrue(f.file_ok("otras/docs/x.txt"))
        f = m.Filters([], ["docs\\*.pdf"])
        self.assertFalse(f.file_ok("docs/a.pdf"))
        self.assertTrue(f.file_ok("docs/a.txt"))
        self.assertTrue(f.file_ok("otros/a.pdf"))

    def test_regex(self):
        f = m.Filters([], ["re:(^|/)node_modules/"])
        self.assertFalse(f.file_ok("web/node_modules/pkg/i.js"))
        self.assertFalse(f.file_ok("node_modules/i.js"))
        self.assertTrue(f.file_ok("web/my_node_modules/i.js"))
        f = m.Filters([], [r"re:\.(tmp|bak)$"])
        self.assertFalse(f.file_ok("a/x.bak"))
        self.assertTrue(f.file_ok("a/x.bak.txt"))
        f = m.Filters([r"re:(?-i:README)"], [])
        self.assertTrue(f.file_ok("README.md"))
        self.assertFalse(f.file_ok("readme.md"))

    def test_exclude_wins_and_include(self):
        f = m.Filters(["*.pdf"], ["re:(^|/)privado/"])
        self.assertFalse(f.file_ok("privado/a.pdf"))
        self.assertTrue(f.file_ok("publico/a.pdf"))
        f = m.Filters(["*.pdf"], [])
        self.assertFalse(f.file_ok("a/x.txt"))

    def test_invalid_regex(self):
        with self.assertRaises(ValueError):
            m.Filters([], ["re:([a-z"])


# ----------------------------------------------------------------- bwlimit
class TestBwlimit(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(m.parse_bwlimit("5M"), 5 * 1024 * 1024)
        self.assertEqual(m.parse_bwlimit("500K"), 500 * 1024)
        self.assertEqual(m.parse_bwlimit("1500"), 1500 * 1024)
        self.assertEqual(m.parse_bwlimit("0"), 0)
        with self.assertRaises(ValueError):
            m.parse_bwlimit("rapido")

    def test_limiter(self):
        lim = m.RateLimiter(4 * 1024 * 1024)   # 4 MB/s
        t0 = time.monotonic()
        for _ in range(3):
            lim.consume(1024 * 1024)           # 3 MB -> ~0.5 s
        self.assertGreaterEqual(time.monotonic() - t0, 0.4)


# ----------------------------------------------------------------- diario CRC
class TestJournal(unittest.TestCase):
    def test_crc_roundtrip_and_corruption(self):
        d = tempfile.mkdtemp(prefix="t4j_")
        try:
            part = os.path.join(d, "f.bin.cpypart")
            open(part, "wb").close()
            dst = os.path.join(d, "f.bin")
            m.state_create(dst, 100, 12345, 1048576)
            m.state_append(dst, m.journal_line(0, "abc123"))
            m.state_append(dst, m.journal_invalidate(0))
            m.state_append(dst, m.journal_line(1, "def456"))
            done, why = m.state_load(dst, 100, 12345, 1048576, 4)
            self.assertIsNotNone(done, why)
            self.assertIn(1, done)
            self.assertNotIn(0, done)          # invalidado
            # linea antigua de 2 campos (version previa) sigue valiendo
            m.state_append(dst, "2 oldhash\n")
            done, why = m.state_load(dst, 100, 12345, 1048576, 4)
            self.assertEqual(done.get(2), "oldhash")
            # una linea danada: solo ese bloque se vuelve a copiar
            with open(dst + m.STATE) as f:
                lines = f.readlines()
            bad = lines[:]
            bad[3] = bad[3].replace("def456", "DEF456")
            with open(dst + m.STATE, "w") as f:
                f.writelines(bad)
            done, why = m.state_load(dst, 100, 12345, 1048576, 4)
            self.assertEqual(done, {2: "oldhash"})
            # danada la que invalida un bloque: no se sabe cual, desde cero
            lines[2] = lines[2].replace("! 0", "! 1")
            with open(dst + m.STATE, "w") as f:
                f.writelines(lines)
            done, why = m.state_load(dst, 100, 12345, 1048576, 4)
            self.assertIsNone(done)
            self.assertIn("CRC", why)
        finally:
            shutil.rmtree(d, ignore_errors=True)


# ----------------------------------------------------------------- reintentos
class TestRetry(unittest.TestCase):
    def test_max_retries_default_and_limit(self):
        self.assertEqual(m.MAX_RETRIES, 30)     # valor por defecto
        old_r, old_t = m.MAX_RETRIES, m.RETRY_MAX_SEC
        try:
            m.MAX_RETRIES, m.RETRY_MAX_SEC = 3, 0
            calls = {"n": 0}

            def boom():
                calls["n"] += 1
                raise OSError(errno.EIO, "EIO simulado")

            with self.assertRaises(OSError):
                m.retry_io(boom, __import__("threading").Event(), "prueba")
            self.assertEqual(calls["n"], 4)      # 1 intento + 3 reintentos
        finally:
            m.MAX_RETRIES, m.RETRY_MAX_SEC = old_r, old_t

    def test_transient(self):
        self.assertTrue(m.is_transient_io_error(FileNotFoundError(errno.ENOENT, "x")))
        self.assertTrue(m.is_transient_io_error(OSError(errno.ENODEV, "usb")))
        self.assertFalse(m.is_transient_io_error(PermissionError()))
        self.assertFalse(m.is_transient_io_error(OSError(errno.ENOSPC, "lleno")))


# ----------------------------------------------------------------- SHA
class TestSha(unittest.TestCase):
    def test_prefetch_matches_local(self):
        d = tempfile.mkdtemp(prefix="t4s_")
        try:
            p = os.path.join(d, "x.bin")
            with open(p, "wb") as f:
                f.write(os.urandom(3 * 1024 * 1024 + 17))
            import hashlib
            import threading
            with open(p, "rb") as f:
                h1 = hashlib.sha256(f.read()).hexdigest()
            h2 = m.sha256_prefetch(p, os.path.getsize(p), 1048576, 3,
                                   threading.Event(), {"bytes": 0}, is_src=True)
            self.assertEqual(h1, h2)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_platform_detected(self):
        self.assertIn(m.PLATFORM, ("windows", "linux", "macos"))
        self.assertEqual(m.lp("/cualquier/cosa"), "/cualquier/cosa")  # no Windows


# ----------------------------------------------------------------- CLI
class TestCLI(Base):
    def test_help(self):
        r = run(["--help"])
        self.assertEqual(r.returncode, 0)
        for opt in ("--file-threads", "--bwlimit", "--filter-file",
                    "--max-retries", "--no-empty-dirs", "--log"):
            self.assertIn(opt, r.stdout)

    def test_origin_equals_dest(self):
        r = run([self.src, self.src])
        self.assertEqual(r.returncode, 2)

    def test_invalid_regex_exit2(self):
        self.w("a.txt")
        r = run([self.src, self.dst, "--exclude", "re:("])
        self.assertEqual(r.returncode, 2)
        self.assertIn("no valida", r.stderr)

    def test_lock(self):
        self.w("a.txt")
        lock = os.path.join(self.dst, m.LOCK_FILE)
        with open(lock, "w") as f:
            f.write('{"host": "otro-equipo", "pid": 1, "start": "x"}')
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("otra copia", r.stdout)
        r = run([self.src, self.dst, "--lines", "--force-unlock"])
        self.assertEqual(r.returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.txt")))

    def test_cr_launcher_is_the_same_program(self):
        """python cr.py == python CopyResume.py (mismas opciones, mismo nombre
        en la ayuda, mismos codigos de salida), con el script ya compilado."""
        def cr(args):
            return subprocess.run([sys.executable, os.path.join(HERE, "cr.py")] + args,
                                  capture_output=True, text=True, timeout=120)
        self.w("sub/a.txt", b"datos")
        r = cr([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.dst, "sub", "a.txt"), "rb") as f:
            self.assertEqual(f.read(), b"datos")
        r = cr(["--opcion-que-no-existe"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage: CopyResume.py", r.stderr)
        self.assertEqual(cr([self.src, self.src]).returncode, 2)


# ----------------------------------------------------------------- copia
class TestCopy(Base):
    def test_file_threads_and_log(self):
        for i in range(12):
            self.w(f"sub/f{i:02d}.txt", os.urandom(2000))
        logf = os.path.join(self.dir, "copia.log")
        r = run([self.src, self.dst, "--file-threads", "4", "--lines",
                 "--log", logf, "--verify-sha256"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Sistema:", r.stdout)
        for i in range(12):
            got = os.path.join(self.dst, "sub", f"f{i:02d}.txt")
            self.assertTrue(filecmp.cmp(os.path.join(self.src, "sub",
                                                     f"f{i:02d}.txt"),
                                        got, shallow=False))
        self.assertTrue(os.path.exists(logf))
        with open(logf, encoding="utf-8") as f:
            txt = f.read()
        self.assertRegex(txt, r"\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\]")
        self.assertIn("Terminado", txt)
        # se anade, no se trunca
        size1 = os.path.getsize(logf)
        r = run([self.src, self.dst, "--lines", "--log", logf])
        self.assertEqual(r.returncode, 0)
        self.assertGreater(os.path.getsize(logf), size1)

    def test_backslash_exclude_cli(self):
        self.w("a.txt", b"uno")
        self.w("b.pdf", b"dos")
        r = run([self.src, self.dst, "--lines", "--exclude", "\\*.txt"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "a.txt")))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "b.pdf")))

    def test_filter_file(self):
        self.w("a.pdf", b"1")
        self.w("b.txt", b"2")
        self.w("c.log", b"3")
        ff = os.path.join(self.dir, "filtros.txt")
        with open(ff, "w", encoding="utf-8") as f:
            f.write("# comentario\n"
                    "exclude *.log\n"
                    "include re:\\.(pdf|txt)$\n")
        r = run([self.src, self.dst, "--lines", "--filter-file", ff])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.pdf")))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "b.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.dst, "c.log")))

    def test_empty_dirs_default_and_flag(self):
        os.makedirs(os.path.join(self.src, "vacia"))
        self.w("x.txt")
        # por defecto se crean
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0)
        self.assertTrue(os.path.isdir(os.path.join(self.dst, "vacia")))
        # con --no-empty-dirs no
        shutil.rmtree(self.dst)
        os.makedirs(self.dst)
        r = run([self.src, self.dst, "--lines", "--no-empty-dirs"])
        self.assertEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "vacia")))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "x.txt")))

    def test_mirror_quarantine_and_no_empty_dirs(self):
        self.w("a.txt", b"uno")
        os.makedirs(os.path.join(self.src, "vacia"))
        with open(os.path.join(self.dst, "sobra.txt"), "w") as f:
            f.write("basura")
        # dry-run: no cambia nada
        r = run([self.src, self.dst, "--mirror", "--dry-run", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "sobra.txt")))
        self.assertIn("sobra.txt", r.stdout)
        # espejo real: cuarentena + carpetas vacias creadas
        r = run([self.src, self.dst, "--mirror", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "sobra.txt")))
        self.assertTrue(os.path.isdir(os.path.join(self.dst, "vacia")))
        trash = os.path.join(self.dst, m.TRASH_DIR)
        self.assertTrue(os.path.isdir(trash))
        found = False
        for _dp, _dn, fnames in os.walk(trash):
            if "sobra.txt" in fnames:
                found = True
        self.assertTrue(found, "sobra.txt deberia estar en la cuarentena")
        # --mirror --no-empty-dirs con destino nuevo
        shutil.rmtree(self.dst)
        os.makedirs(self.dst)
        r = run([self.src, self.dst, "--mirror", "--no-empty-dirs", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "vacia")))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.txt")))

    def test_verify_existing_sha256_detects_corruption(self):
        data = os.urandom(100000)
        p = self.w("doc.bin", data)
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0)
        got = os.path.join(self.dst, "doc.bin")
        st = os.stat(got)
        # mismo tamano y fecha, distinto contenido
        with open(got, "r+b") as f:
            f.write(b"X" * 100000)
        os.utime(got, ns=(st.st_atime_ns, st.st_mtime_ns))
        r = run([self.src, self.dst, "--lines", "--verify-existing-sha256"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("distinto contenido", r.stdout)
        self.assertTrue(filecmp.cmp(p, got, shallow=False))


# ----------------------------------------------------------------- reanudar
def wait_for_partial(part, state, proc, min_blocks=3, timeout=30):
    """Espera a que la copia lleve algunos bloques escritos antes de matarla
    (con un sleep fijo la prueba fallaba en maquinas lentas o cargadas)."""
    t0 = time.time()
    while time.time() - t0 < timeout and proc.poll() is None:
        try:
            with open(state, "rb") as f:
                if f.read().count(b"\n") > min_blocks:
                    return
        except OSError:
            pass
        time.sleep(0.05)


class TestResume(Base):
    def test_kill_and_resume(self):
        big = os.path.join(self.src, "gran.bin")
        with open(big, "wb") as f:
            f.write(os.urandom(150 * 1024 * 1024))
        # bwlimit lo suficientemente lento como para matarlo a mitad
        proc = subprocess.Popen(
            [sys.executable, SCRIPT, self.src, self.dst, "--lines",
             "--block-mb", "1", "--threads", "1", "--bwlimit", "40M"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        part = os.path.join(self.dst, "gran.bin" + m.PART)
        state = os.path.join(self.dst, "gran.bin" + m.STATE)
        wait_for_partial(part, state, proc)
        proc.send_signal(KILL)
        proc.wait(timeout=10)
        self.assertTrue(os.path.exists(part) or os.path.exists(state),
                        "la copia deberia haber quedado a medias")
        # reanudar SIN bwlimit y comprobar SHA-256
        r = run([self.src, self.dst, "--lines", "--block-mb", "1",
                 "--threads", "1", "--verify-sha256"], timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("reanudando", r.stdout)
        self.assertIn("SHA-256 correcto", r.stdout)
        self.assertTrue(filecmp.cmp(big, os.path.join(self.dst, "gran.bin"),
                                    shallow=False))
        # no quedan restos
        self.assertFalse(os.path.exists(part))
        self.assertFalse(os.path.exists(state))



# ----------------------------------------------------------------- v5
class TestResumeIntegrity(Base):
    def _big_and_kill(self, mb=40):
        big = os.path.join(self.src, "gran.bin")
        with open(big, "wb") as f:
            f.write(os.urandom(mb * 1024 * 1024))
        proc = subprocess.Popen(
            [sys.executable, SCRIPT, self.src, self.dst, "--lines",
             "--block-mb", "1", "--threads", "1", "--bwlimit", "40M"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_for_partial(os.path.join(self.dst, "gran.bin" + m.PART),
                         os.path.join(self.dst, "gran.bin" + m.STATE), proc)
        proc.send_signal(KILL)
        proc.wait(timeout=10)
        self.assertTrue(
            os.path.exists(os.path.join(self.dst, "gran.bin" + m.PART))
            or os.path.exists(os.path.join(self.dst, "gran.bin" + m.STATE)),
            "la copia deberia haber quedado a medias")
        return big

    def test_edges_changed_same_mtime_restarts(self):
        # Cambia el CONTENIDO con la misma fecha y el mismo tamano -> huella
        big = self._big_and_kill()
        st = os.stat(big)
        with open(big, "r+b") as f:
            f.seek(st.st_size - 1024 * 1024)
            f.write(b"X" * 4096)
        os.utime(big, ns=(st.st_atime_ns, st.st_mtime_ns))
        r = run([self.src, self.dst, "--lines", "--block-mb", "1",
                 "--threads", "1"], timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("huella", r.stdout)
        self.assertIn("empezando desde cero", r.stdout)
        self.assertTrue(filecmp.cmp(big, os.path.join(self.dst, "gran.bin"),
                                    shallow=False))

    def test_mtime_changed_restarts(self):
        # Cualquier cambio de fecha reinicia (mas seguro)
        big = self._big_and_kill()
        st = os.stat(big)
        os.utime(big, ns=(st.st_atime_ns, st.st_mtime_ns + 1000_000_000_000))
        r = run([self.src, self.dst, "--lines", "--block-mb", "1",
                 "--threads", "1"], timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("empezando desde cero", r.stdout)
        self.assertIn("fecha distinta", r.stdout)
        self.assertTrue(filecmp.cmp(big, os.path.join(self.dst, "gran.bin"),
                                    shallow=False))


class TestPerFileLock(Base):
    def _write_lock(self, host, pid):
        p = os.path.join(self.dst, "a.txt" + m.PART_LOCK)
        import json as _json
        with open(p, "w") as f:
            _json.dump({"host": host, "pid": pid, "file": "a.txt"}, f)
        return p

    # Copiando UN archivo (sin escanear el destino) se usa el bloqueo por
    # archivo; copiando carpetas, las copias que se solapan se detectan al
    # empezar (ver TestOverlappingCopies en test_CopyResume_audit3.py)
    def test_foreign_lock_blocks_and_force_works(self):
        a = self.w("a.txt", b"contenido")
        p = self._write_lock("otro-equipo", 12345)
        r = run([a, self.dst, "--lines"])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("otra copia esta trabajando en este archivo", r.stdout)
        r = run([a, self.dst, "--lines", "--force-unlock"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.txt")))
        self.assertFalse(os.path.exists(p))

    def test_stale_lock_recovered(self):
        a = self.w("a.txt", b"contenido")
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait(timeout=10)
        p = self._write_lock(m.socket.gethostname(), proc.pid)
        r = run([a, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("bloqueo de archivo descartado", r.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.txt")))
        self.assertFalse(os.path.exists(p))

    def test_stale_lock_cleaned_when_copying_a_folder(self):
        self.w("a.txt", b"contenido")
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait(timeout=10)
        p = self._write_lock(m.socket.gethostname(), proc.pid)
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.txt")))
        self.assertFalse(os.path.exists(p))


class TestAsk(Base):
    def _prepare(self):
        self.w("a.txt", b"contenido nuevo grande")
        p = os.path.join(self.dst, "a.txt")
        with open(p, "wb") as f:
            f.write(b"viejo")
        os.utime(p, ns=(time.time_ns() - 60_000_000_000,) * 2)
        return p

    def test_ask_no_skips(self):
        p = self._prepare()
        r = run([self.src, self.dst, "--ask", "--lines"], input="n\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("omitido por el usuario", r.stdout)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"viejo")

    def test_ask_yes_replaces(self):
        p = self._prepare()
        r = run([self.src, self.dst, "--ask", "--lines"], input="s\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"contenido nuevo grande")

    def test_default_replaces_without_asking(self):
        p = self._prepare()
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("va a sustituirse", r.stdout)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"contenido nuevo grande")


class TestDelta(Base):
    def test_delta_same_size_partial_change(self):
        data = b"A" * (4 * 1024 * 1024)
        p = self.w("doc.bin", data)
        got = os.path.join(self.dst, "doc.bin")
        old = bytearray(data)
        old[1024 * 1024:2 * 1024 * 1024] = b"B" * (1024 * 1024)
        with open(got, "wb") as f:
            f.write(bytes(old))
        os.utime(got, ns=(time.time_ns() - 60_000_000_000,) * 2)
        r = run([self.src, self.dst, "--delta", "--block-mb", "1", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("delta: se reutiliza", r.stdout)
        self.assertTrue(filecmp.cmp(p, got, shallow=False))

    def test_delta_different_sizes(self):
        p = self.w("doc.bin", b"C" * (3 * 1024 * 1024 + 17))
        got = os.path.join(self.dst, "doc.bin")
        with open(got, "wb") as f:
            f.write(b"D" * (2 * 1024 * 1024))
        os.utime(got, ns=(time.time_ns() - 60_000_000_000,) * 2)
        r = run([self.src, self.dst, "--delta", "--block-mb", "1", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("delta: se reutiliza", r.stdout)
        self.assertTrue(filecmp.cmp(p, got, shallow=False))

    def test_no_delta_by_default(self):
        self.w("doc.bin", b"E" * 1000)
        got = os.path.join(self.dst, "doc.bin")
        with open(got, "wb") as f:
            f.write(b"F" * 900)
        os.utime(got, ns=(time.time_ns() - 60_000_000_000,) * 2)
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("delta:", r.stdout)


class TestSync(Base):
    def test_sync_creates_dest(self):
        self.w("a.txt", b"hola")
        shutil.rmtree(self.dst)
        r = run([self.src, self.dst, "--sync", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Creando destino", r.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "a.txt")))

    def test_without_sync_missing_dest_fails(self):
        self.w("a.txt", b"hola")
        shutil.rmtree(self.dst)
        r = run([self.src, self.dst, "--lines"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no existe", (r.stderr + r.stdout).lower())

    def test_size_only_delta_conflict(self):
        self.w("a.txt", b"hola")
        r = run([self.src, self.dst, "--size-only", "--delta"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("incompatibles", r.stderr)

    def test_sync_dry_run_does_not_create(self):
        self.w("a.txt", b"hola")
        shutil.rmtree(self.dst)
        r = run([self.src, self.dst, "--sync", "--dry-run", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.dst))


class TestSizeOnlyUpdate(Base):
    def test_size_only_skips_same_size(self):
        self.w("a.txt", b"1234567890abcdef")          # 16 bytes
        got = os.path.join(self.dst, "a.txt")
        with open(got, "wb") as f:
            f.write(b"ZZZZZZZZZZZZZZZ1")              # 16 bytes, distinto
        os.utime(got, ns=(time.time_ns() - 60_000_000_000,) * 2)
        r = run([self.src, self.dst, "--size-only", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(got, "rb") as f:
            self.assertEqual(f.read(), b"ZZZZZZZZZZZZZZZ1")  # sin tocar
        # sin --size-only si lo copia
        r = run([self.src, self.dst, "--lines"])
        self.assertEqual(r.returncode, 0)
        with open(got, "rb") as f:
            self.assertEqual(f.read(), b"1234567890abcdef")

    def test_update_keeps_newer_dest(self):
        self.w("a.txt", b"origen corto")
        got = os.path.join(self.dst, "a.txt")
        with open(got, "wb") as f:
            f.write(b"destino mas reciente y con otro tamano")
        os.utime(got, ns=(time.time_ns() + 60_000_000_000,) * 2)
        r = run([self.src, self.dst, "--update", "--lines"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(got, "rb") as f:
            self.assertEqual(f.read(), b"destino mas reciente y con otro tamano")


if __name__ == "__main__":
    unittest.main(verbosity=2)
