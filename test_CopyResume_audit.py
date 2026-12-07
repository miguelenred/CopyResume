#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (pruebas de regresion de la auditoria) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Una prueba por cada fallo encontrado en la auditoria del codigo, para que
no vuelva a aparecer. Ejecutar / run:  python -m pytest test_CopyResume_audit.py -q
"""
import json
import os
import shutil
import socket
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

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("copyresume_audit", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def run(args, timeout=180, **kw):
    return subprocess.run([sys.executable, SCRIPT] + args + ["--lines"],
                          capture_output=True, text=True, timeout=timeout, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="taud_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        self.dst = os.path.join(self.dir, "dst")
        os.makedirs(self.src)
        os.makedirs(self.dst)

    def w(self, base, rel, data=b"hola", mtime=None):
        p = os.path.join(base, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        if mtime is not None:
            os.utime(p, ns=(mtime, mtime))
        return p

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-2500:])
        self.assertNotIn("Traceback", r.stdout + r.stderr)


class TestLocks(Base):
    def test_pid_alive_posix_and_windows(self):
        # antes: en Linux/macOS un proceso VIVO se daba por muerto
        self.assertTrue(m._pid_alive(os.getpid()))
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        time.sleep(0.2)
        self.assertFalse(m._pid_alive(p.pid))

    def test_copy_does_not_remove_its_own_file_lock(self):
        # antes: copy_file borraba el bloqueo por archivo que acababa de tomar
        src = self.w(self.src, "a.bin", os.urandom(3 * 1024 * 1024))
        dst = os.path.join(self.dst, "a.bin")
        m.acquire_file_lock(dst + m.PART_LOCK, "a.bin")
        args = type("A", (), dict(block_mb=1, threads=2, delta=False, verify_tail=4,
                                  verify_all=False, verify_final=False,
                                  verify_sha256=False))()
        m.copy_file(src, dst, "a.bin", args)
        self.assertTrue(os.path.exists(dst + m.PART_LOCK))

    def test_reused_pid_is_stale(self):
        # Un bloqueo cuyo PID existe pero es de OTRO programa (el numero se
        # reutilizo tras reiniciar) se da por abandonado.
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            real = None
            for _ in range(50):
                real = m._proc_start_time(p.pid)
                if real is not None:
                    break
                time.sleep(0.1)
            if real is None:
                self.skipTest("este sistema no informa del arranque de procesos")
            me = socket.gethostname()
            self.assertTrue(m._lock_owner_alive({"host": me, "pid": p.pid,
                                                 "proc_start": real}))
            self.assertFalse(m._lock_owner_alive({"host": me, "pid": p.pid,
                                                  "proc_start": real - 3600}))
            self.assertIsNone(m._lock_owner_alive({"host": "otro", "pid": p.pid}))
        finally:
            p.kill()
            p.wait()

    def test_src_inside_dest_by_token(self):
        lock = m.DestLock(self.dst)
        lock.acquire()
        try:
            sub = os.path.join(self.dst, "sub", "inner")
            os.makedirs(sub)
            self.assertTrue(m._src_inside_dest(m.LOCAL, sub, lock.token))
            self.assertFalse(m._src_inside_dest(m.LOCAL, self.src, lock.token))
        finally:
            lock.release()


class TestDestinationSafety(Base):
    def test_user_file_named_cpypart_is_kept(self):
        # antes: 'informe.cpypart' del usuario se borraba como resto
        self.w(self.src, "x.txt")
        self.w(self.dst, "informe.cpypart", b"del usuario")
        self.ok(run([self.src, self.dst]))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "informe.cpypart")))

    def test_delta_base_partial_is_never_an_orphan(self):
        part = self.w(self.dst, "vm.img.cpypart", b"datos del destino anterior")
        with open(os.path.join(self.dst, "vm.img.cpypart.state"), "w") as f:
            f.write(json.dumps({"v": 2, "size": 1, "mtime_ns": 1,
                                "block_size": 1, "delta": True}) + "\n")
        flt = m.Filters([], [])
        orphans, _e, _d, _m = m.scan_destination(self.dst, flt, [], want_extras=False)
        self.assertNotIn(part, [p for p, _r in orphans])

    def test_owned_orphan_is_removed(self):
        self.w(self.src, "x.txt")
        self.w(self.dst, "viejo.bin.cpypart", b"parcial")
        with open(os.path.join(self.dst, "viejo.bin.cpypart.state"), "w") as f:
            f.write(json.dumps({"v": 2, "size": 1, "mtime_ns": 1, "block_size": 1}) + "\n")
        r = run([self.src, self.dst])
        self.ok(r)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "viejo.bin.cpypart")))

    def test_mirror_case_only_rename_keeps_file(self):
        # antes (macOS/exFAT/SMB montado): 'Foto.JPG' se iba a cuarentena
        t = 1_700_000_000_123_456_700
        self.w(self.src, "foto.jpg", b"imagen", mtime=t)
        self.w(self.dst, "Foto.JPG", b"imagen", mtime=t)
        if not os.path.exists(os.path.join(self.dst, "foto.jpg")):
            self.skipTest("sistema de archivos que distingue mayusculas")
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "foto.jpg")))

    def test_mirror_does_not_follow_links_in_dest(self):
        outside = os.path.join(self.dir, "fuera")
        self.w(outside, "importante.docx", b"no tocar")
        self.w(self.src, "a.txt")
        link = os.path.join(self.dst, "enlace")
        if os.name == "nt":
            r = subprocess.run(["cmd", "/c", "mklink", "/J", link, outside],
                               capture_output=True)
            if r.returncode != 0:
                self.skipTest("no se pudo crear la union")
        else:
            os.symlink(outside, link)
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertTrue(os.path.exists(os.path.join(outside, "importante.docx")))

    def test_purge_only_touches_its_own_quarantines(self):
        user = self.w(os.path.join(self.dst, m.TRASH_DIR), "Proyectos 2019/tesis.docx",
                      b"del usuario", mtime=1_000_000_000 * 10 ** 9)
        old_run = self.w(os.path.join(self.dst, m.TRASH_DIR),
                         "20000101-000000-abcd1234/x.txt", b"viejo")
        self.w(self.src, "a.txt")
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertTrue(os.path.exists(user))
        self.assertFalse(os.path.exists(old_run))

    def test_log_inside_dest_is_not_quarantined(self):
        self.w(self.src, "a.txt")
        logf = os.path.join(self.dst, "copia.log")
        self.ok(run([self.src, self.dst, "--mirror", "--log", logf]))
        self.ok(run([self.src, self.dst, "--mirror", "--log", logf]))
        self.assertTrue(os.path.exists(logf))


class TestDelta(Base):
    def test_delta_does_not_write_through_hardlinks(self):
        t = 1_700_000_000_000_000_000
        self.w(self.src, "doc.bin", os.urandom(3 * 1024 * 1024), mtime=t)
        old = self.w(self.dir, "snapshot/doc.bin", os.urandom(3 * 1024 * 1024))
        try:
            os.link(old, os.path.join(self.dst, "doc.bin"))
        except OSError:
            self.skipTest("sin enlaces duros")
        before = open(old, "rb").read()
        r = run([self.src, self.dst, "--delta", "--block-mb", "1"])
        self.ok(r)
        self.assertIn("enlaces duros", r.stdout)
        self.assertEqual(open(old, "rb").read(), before)

    def test_manifest_delta_reads_only_source(self):
        big = self.w(self.src, "vm.img", os.urandom(6 * 1024 * 1024))
        self.ok(run([self.src, self.dst, "--sync", "--block-mb", "1"]))
        with open(big, "r+b") as f:
            f.seek(2 * 1024 * 1024 + 10)
            f.write(b"X" * 100)
        r = run([self.src, self.dst, "--sync", "--block-mb", "1"])
        self.ok(r)
        self.assertIn("huellas de bloques del destino validas", r.stdout)
        self.assertIn("reutilizados", r.stdout)
        with open(big, "rb") as a, open(os.path.join(self.dst, "vm.img"), "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_delta_shrinking_file_with_sha(self):
        self.w(self.src, "f.bin", os.urandom(3 * 1024 * 1024))
        self.w(self.dst, "f.bin", os.urandom(5 * 1024 * 1024))
        r = run([self.src, self.dst, "--delta", "--block-mb", "1", "--verify-sha256"])
        self.ok(r)
        self.assertIn("SHA-256 correcto", r.stdout)


class TestCompare(Base):
    def test_same_size_rewrite_1_9s_later_is_copied(self):
        # antes: 2 s de tolerancia siempre -> una reescritura del mismo
        # tamano 1,9 s despues pasaba por 'al dia'
        t = 1_700_000_000_123_456_700
        self.w(self.src, "a.txt", b"BB", mtime=t + 1_900_000_000)
        self.w(self.dst, "a.txt", b"AA", mtime=t)
        self.ok(run([self.src, self.dst]))
        self.assertEqual(open(os.path.join(self.dst, "a.txt"), "rb").read(), b"BB")

    def test_coarse_dest_dates_still_match(self):
        t = 1_700_000_001_000_000_000          # destino con resolucion de 2 s
        self.w(self.src, "a.txt", b"AA", mtime=t + 900_000_000)
        self.w(self.dst, "a.txt", b"AA", mtime=t + 1_000_000_000)
        self.assertTrue(m.mtimes_equal(t + 900_000_000, t))


class TestFilters(unittest.TestCase):
    def test_anchor_dironly_literal_and_include_dir(self):
        f = m.Filters([], ["/private"])
        self.assertTrue(f.dir_excluded("private"))
        self.assertFalse(f.dir_excluded("a/private"))
        f = m.Filters([], ["tmp/"])
        self.assertTrue(f.dir_excluded("x/tmp"))
        self.assertTrue(f.file_ok("x/tmp.txt"))
        f = m.Filters([], ["Fotos [2019]"])
        self.assertTrue(f.dir_excluded("Fotos [2019]"))
        f = m.Filters(["docs"], [])
        self.assertTrue(f.file_ok("docs/a/b.pdf"))
        self.assertFalse(f.file_ok("otros/b.pdf"))
        self.assertEqual(f.unused(), [])
        g = m.Filters([], ["no-existe-nunca"])
        g.file_ok("a.txt")
        self.assertEqual(g.unused(), ["--exclude no-existe-nunca"])

    def test_filter_file_inline_comment(self):
        d = tempfile.mkdtemp()
        try:
            ff = os.path.join(d, "f.txt")
            with open(ff, "w", encoding="utf-8") as fh:
                fh.write("exclude private/   # solo en el NAS\n")
            src, dst = os.path.join(d, "s"), os.path.join(d, "d")
            os.makedirs(os.path.join(src, "private"))
            os.makedirs(os.path.join(dst, "private"))
            with open(os.path.join(dst, "private", "nas.txt"), "w") as fh:
                fh.write("x")
            with open(os.path.join(src, "a.txt"), "w") as fh:
                fh.write("x")
            r = run([src, dst, "--mirror", "--filter-file", ff])
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(os.path.exists(os.path.join(dst, "private", "nas.txt")))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestCLI(Base):
    def test_single_file_trailing_separator_is_a_folder(self):
        src = self.w(self.dir, "uno.mkv", b"VIDEO UNO")
        r = run([src, os.path.join(self.dst, "Videos") + os.sep, "--sync"])
        self.ok(r)
        self.assertTrue(os.path.isfile(os.path.join(self.dst, "Videos", "uno.mkv")))

    @unittest.skipUnless(os.name == "nt", "solo Windows")
    def test_drive_relative_rejected(self):
        r = run([self.src, "C:", "--mirror", "--dry-run"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("carpeta ACTUAL", r.stderr)

    def test_unicode_names_with_redirected_output(self):
        self.w(self.src, "日本語.txt", b"x")
        out = os.path.join(self.dir, "out.txt")
        with open(out, "w") as fo:
            r = subprocess.run([sys.executable, SCRIPT, self.src, self.dst],
                               stdout=fo, stderr=subprocess.STDOUT, timeout=120)
        self.assertEqual(r.returncode, 0, open(out, encoding="utf-8", errors="replace").read())
        self.assertTrue(os.path.exists(os.path.join(self.dst, "日本語.txt")))

    def test_internal_suffix_files_in_source_are_skipped(self):
        self.w(self.src, "a.bin", os.urandom(1000))
        self.w(self.src, "a.bin.cpypart", b"resto de otra copia")
        r = run([self.src, self.dst])
        self.ok(r)
        self.assertIn("temporales de CopyResume", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "a.bin.cpypart")))

    def test_compare_only_sync_does_not_create(self):
        self.w(self.src, "a.txt")
        new = os.path.join(self.dir, "nuevo")
        r = run([self.src, new, "--sync", "--compare-only"])
        self.ok(r)
        self.assertFalse(os.path.exists(new))

    def test_size_only_with_sync_rejected(self):
        r = run([self.src, self.dst, "--sync", "--size-only"])
        self.assertEqual(r.returncode, 2)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "sin FIFO")
    def test_fifo_in_source_does_not_hang(self):
        os.mkfifo(os.path.join(self.src, "tuberia"))
        self.w(self.src, "z.txt")
        r = run([self.src, self.dst], timeout=60)
        self.ok(r)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "z.txt")))


@unittest.skipUnless(os.name == "nt", "solo Windows")
class TestLockedFile(Base):
    """Archivo abierto SIN compartir por otro proceso (como un correo
    abierto): con administrador se copia desde una instantanea VSS; sin
    administrador se avisa con claridad y se copia el resto."""

    def _lock(self, path):
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        h = k32.CreateFileW(path, 0x80000000, 0, None, 3, 0x80, None)
        if h in (None, wintypes.HANDLE(-1).value):
            self.skipTest("no se pudo bloquear el archivo")
        return k32, h

    def test_locked_file(self):
        p = self.w(self.src, "correo.dat", os.urandom(2 * 1024 * 1024))
        self.w(self.src, "otro.txt", b"libre")
        data = open(p, "rb").read()
        k32, h = self._lock(p)
        try:
            r = run([self.src, self.dst], timeout=600)
        finally:
            k32.CloseHandle(h)
        out = r.stdout + r.stderr
        self.assertNotIn("Traceback", out)
        self.assertTrue(os.path.exists(os.path.join(self.dst, "otro.txt")))
        if m._is_admin():
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("instantanea VSS", out)
            self.assertEqual(open(os.path.join(self.dst, "correo.dat"), "rb").read(), data)
        else:
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("administrador", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
