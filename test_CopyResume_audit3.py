#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (pruebas de regresion de la auditoria externa) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Pruebas de lo corregido tras la auditoria externa: Ctrl+C y reintentos,
progreso y log, filtros, --ask sin teclado, restauracion segura, paridad,
delta sin huellas y archivos grandes solapados (sin paron entre archivos).
Ejecutar / run:  python -m pytest test_CopyResume_audit3.py -q
"""
import argparse
import contextlib
import errno
import importlib.util
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")

_spec = importlib.util.spec_from_file_location("copyresume_audit3", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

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


def run_here(*args):
    """Como run(), en este mismo proceso (con lo que la prueba haya cambiado
    en m). Devuelve (codigo de salida, texto)."""
    out = io.StringIO()
    m.STOP.clear()
    m._MANIFEST_SEEN.clear()
    m.NET_DOWN.clear()
    with mock.patch.object(sys, "argv", [SCRIPT, *args, "--lines"]), \
            contextlib.redirect_stdout(out):
        try:
            code = m.main()
        except SystemExit as e:
            code = e.code
    return code or 0, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="taud3_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        self.dst = os.path.join(self.dir, "dst")
        os.makedirs(self.src)
        os.makedirs(self.dst)
        # lo que el programa recuerda un rato (cliente SMB ganador): en la
        # carpeta de cada prueba, nunca en el perfil del usuario
        env = mock.patch.dict(os.environ, {"COPYRESUME_STATE_DIR":
                                           os.path.join(self.dir, "estado")})
        env.start()
        self.addCleanup(env.stop)

    def tearDown(self):
        m.STOP.clear()

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r

    def no_tb(self, r):
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r


# ================================================== Ctrl+C, progreso y log
class TestStopProgressLog(Base):
    def test_retry_io_stops_at_once_on_ctrl_c(self):
        """M-5: con la red caida, Ctrl+C no espera a que acaben los reintentos."""
        def down():
            raise OSError(errno.ETIMEDOUT, "red caida")
        threading.Timer(0.5, m.STOP.set).start()
        t0 = time.time()
        with self.assertRaises(m.Interrupted):
            m.retry_io(down, threading.Event(), "prueba")
        self.assertLess(time.time() - t0, 3)

    def test_retry_io_does_not_start_after_ctrl_c(self):
        m.STOP.set()
        with self.assertRaises(m.Interrupted):
            m.retry_io(lambda: 1, threading.Event(), "prueba")

    @unittest.skipIf(os.name == "nt", "Ctrl+C a otro proceso solo en Linux/macOS")
    def test_ctrl_c_stops_within_seconds_and_resume_finishes(self):
        data = os.urandom(48 * MB)
        wr(os.path.join(self.src, "grande.bin"), data)
        p = subprocess.Popen([sys.executable, SCRIPT, self.src, self.dst, "--lines",
                              "--block-mb", "1", "--bwlimit", "6M"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        # Ctrl+C cuando ya hay bloques anotados (con la maquina cargada, a los
        # 2,5 s la copia podia no haber empezado y no habia nada que reanudar)
        state = os.path.join(self.dst, "grande.bin" + m.STATE)
        t_wait = time.time()
        while time.time() - t_wait < 60 and p.poll() is None:
            try:
                with open(state, "rb") as f:
                    if f.read().count(b"\n") > 2:
                        break
            except OSError:
                pass
            time.sleep(0.1)
        t0 = time.time()
        p.send_signal(signal.SIGINT)
        out, _ = p.communicate(timeout=30)
        self.assertLess(time.time() - t0, 10, out[-2000:])
        self.assertEqual(p.returncode, 130, out[-2000:])
        self.assertNotIn("Traceback", out)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "grande.bin")))
        r = self.ok(run([self.src, self.dst, "--block-mb", "1"]))
        self.assertIn("reanudando", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "grande.bin")), data)

    def test_times_over_a_day_in_days(self):
        self.assertEqual(m.human_time(3 * 86400 + 2 * 3600 + 10 * 60), "3d 02h 10m")
        self.assertEqual(m.human_time(3600 + 5 * 60), "1h 05m")
        self.assertEqual(m.human_time(59), "59s")

    def test_total_counts_what_was_already_there(self):
        """Al reanudar, lo que ya estaba cuenta: el TOTAL llega al 100 %."""
        p = m.GlobalProgress()
        p.start(1000, 4, present_bytes=600, present_files=2)
        self.assertIn("60.0%", p.status())
        p.add(400)
        p.file_done()
        p.file_done()
        s = p.status()
        self.assertIn("100.0%", s)
        self.assertIn("4 de 4 archivos", s)

    def test_status_shows_current_file_on_its_own_line(self):
        """Linea 1: el total; linea 2: el archivo y en que va (desde que
        empieza a prepararlo). En consola se reescriben las dos en su sitio."""
        import io
        tick = m.Ticker(label="carpeta/copia.img", weight=7 * 1024 ** 3)
        try:
            tick("preparando: leyendo su diario en el destino")
            m.PROGRESS.start(1000, 2)
            total, cur = m.UI.lines(120)
            self.assertTrue(total.startswith("TOTAL"))
            self.assertIn("copia.img", cur)
            self.assertIn("leyendo su diario", cur)
            out = io.StringIO()
            with mock.patch.object(m, "TTY", True), \
                mock.patch.object(m.sys, "stdout", out):
                m.UI.vt, m.UI.rows = True, 0
                m.UI.render()
                m.UI.render()
                m.UI.clear()
            text = out.getvalue()
            self.assertIn("\x1b[K\n  carpeta/copia.img", text)
            self.assertIn("\r\x1b[1A", text)                    # se reescribe en su sitio
            self.assertTrue(text.endswith("\r\x1b[2K\x1b[1A\x1b[2K"))
        finally:
            tick.end()
            m.PROGRESS.active = False
            m.UI.rows = 0

    def test_network_share_errors_are_retried(self):
        """Corte de VPN con un recurso de red: el archivo abierto deja de
        valer (Windows 6 -> 'Bad file descriptor'), o el recurso ya no esta
        (55, 51, 67), o el montaje se cae (ENOTCONN). Todo se reintenta."""
        self.assertTrue(m.is_transient_io_error(OSError(errno.EBADF, "Bad file descriptor")))
        if hasattr(errno, "ENOTCONN"):
            self.assertTrue(m.is_transient_io_error(OSError(errno.ENOTCONN, "x")))
        if os.name == "nt":
            for w in (6, 51, 55, 64, 67, 1231):
                self.assertTrue(m.is_transient_io_error(OSError(None, "red", "x", w)), w)
            self.assertFalse(m.is_transient_io_error(OSError(None, "denegado", "x", 5)))
        self.assertFalse(m.is_transient_io_error(OSError(errno.ENOSPC, "lleno")))

    def test_copy_survives_lost_handles_during_a_vpn_drop(self):
        """Durante el corte, escribir en el parcial falla con el archivo
        abierto invalidado; la copia reintenta y termina bien."""
        data = os.urandom(3 * MB + 5)
        src = wr(os.path.join(self.src, "a.bin"), data)
        dst = os.path.join(self.dst, "a.bin")
        args = m.build_parser().parse_args([self.src, self.dst, "--block-mb", "1",
                                            "--threads", "2"])
        real_open = m.LOCAL.open
        fails = {"n": 0}

        def flaky(path, mode="rb"):
            if mode == "r+b" and fails["n"] < 2:
                fails["n"] += 1
                if os.name == "nt":
                    raise OSError(None, "Controlador no valido", path, 6)
                raise OSError(errno.EBADF, "Bad file descriptor", path)
            return real_open(path, mode)
        said = []
        with mock.patch.object(m.LOCAL, "open", flaky), \
                mock.patch.object(m, "log", lambda msg, console=True: said.append(msg)):
            m.copy_file(src, dst, "a.bin", args)
        self.assertEqual(fails["n"], 2)
        self.assertEqual(rd(dst), data)
        self.assertTrue(any("reintento 1" in x for x in said), said)
        self.assertTrue(any("la conexion ha vuelto" in x for x in said), said)

    @unittest.skipIf(os.name != "nt", "escritura directa solo en Windows")
    def test_direct_writes_with_odd_size_and_resume(self):
        """Escritura sin cache (la de los recursos de red), forzada en disco
        local, que exige alineacion estricta: tamano no multiplo de 4 KB,
        corte a medias y reanudacion."""
        env = dict(os.environ, COPYRESUME_DIRECT_IO="force")
        data = os.urandom(20 * MB + 12345)
        wr(os.path.join(self.src, "vm.img"), data)
        state = os.path.join(self.dst, "vm.img.cpypart.state")
        p = subprocess.Popen([sys.executable, SCRIPT, self.src, self.dst, "--lines",
                              "--block-mb", "1", "--bwlimit", "4M"], env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                if len(open(state, "rb").read().splitlines()) > 4:
                    break
            except OSError:
                pass
            time.sleep(0.1)
        p.kill()
        p.wait(timeout=20)
        r = self.ok(run([self.src, self.dst, "--block-mb", "1"], env=env))
        self.assertIn("reanudando", r.stdout)
        self.assertNotIn("no admite escritura directa", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "vm.img")), data)

    def test_buffered_io_option(self):
        data = os.urandom(3 * MB + 7)
        wr(os.path.join(self.src, "a.bin"), data)
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--buffered-io"]))
        self.assertEqual(rd(os.path.join(self.dst, "a.bin")), data)

    def test_journal_is_written_in_groups(self):
        """El diario se anota por grupos tras forzar a disco: tras copiar,
        el resultado es identico y no quedan restos."""
        data = os.urandom(30 * MB + 5)
        wr(os.path.join(self.src, "g.bin"), data)
        calls = []
        real = m.state_append

        def spy(dst, text, *a):
            calls.append(text.count("\n"))
            return real(dst, text, *a)
        args = m.build_parser().parse_args([self.src, self.dst, "--block-mb", "1",
                                            "--threads", "4"])
        with mock.patch.object(m, "state_append", spy):
            m.copy_file(os.path.join(self.src, "g.bin"), os.path.join(self.dst, "g.bin"),
                        "g.bin", args)
        self.assertEqual(rd(os.path.join(self.dst, "g.bin")), data)
        self.assertEqual(sum(calls), 31)                 # todos los bloques anotados
        self.assertLess(len(calls), 31)                  # pero no uno a uno

    def test_summary_says_which_side_limits(self):
        """Al final se dice si la copia la limita el origen o el destino."""
        st = m._SideTimes()
        st.add("src", 1.0, 100 * MB)
        st.add("dst", 9.0, 100 * MB)
        line = st.summary(wall=10.0)
        self.assertIn("DESTINO", line)
        self.assertIn("destino 90 %", line)
        st.reset()
        st.add("src", 8.0, 100 * MB)
        st.add("dst", 2.0, 100 * MB)
        self.assertIn("ORIGEN", st.summary(wall=10.0))
        st.reset()
        st.add("src", 5.0, 100 * MB)
        st.add("dst", 5.0, 100 * MB)
        self.assertIn("son los dos lados", st.summary(wall=10.0))
        st.reset()
        st.add("src", 0.01, MB)
        self.assertIsNone(st.summary(wall=1.0))          # poco que medir: nada

    def test_response_time_of_each_side_is_shown(self):
        wr(os.path.join(self.src, "a.txt"), b"x")
        log = os.path.join(self.dir, "c.log")
        r = self.ok(run([self.src, self.dst, "--log", log]))
        self.assertIn("Respuesta (una consulta): origen", r.stdout)
        with open(log, encoding="utf-8") as f:
            self.assertIn("Respuesta (una consulta): origen", f.read())

    def test_bwlimit_b_suffix_is_bytes(self):
        """L-5: '500B' son 500 bytes/s, no 500 KB/s."""
        self.assertEqual(m.parse_bwlimit("500B"), 500)
        self.assertEqual(m.parse_bwlimit("500"), 500 * 1024)
        self.assertEqual(m.parse_bwlimit("5M"), 5 * MB)

    def test_log_command_never_shows_passwords(self):
        argv = ["CopyResume.py", "a", "smb://ana:secreto1@nas/x", "--password",
                "secreto2", "--dst-password=secreto3"]
        with mock.patch.object(sys, "argv", argv):
            line = m._masked_command()
        self.assertNotIn("secreto", line)
        self.assertEqual(line.count("***"), 3)

    def test_log_is_readable(self):
        """El --log se puede leer o enviar: cabecera, una linea por archivo,
        resultado, y nunca lineas de progreso."""
        wr(os.path.join(self.src, "a.txt"), b"hola")
        wr(os.path.join(self.src, "sub", "b.bin"), os.urandom(3 * MB))
        log = os.path.join(self.dir, "copia.log")
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--log", log]))
        with open(log, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Orden:", text)
        self.assertIn("Resultado: CORRECTO", text)
        self.assertIn("copiado: a.txt", text)
        self.assertIn("b.bin", text)
        self.assertNotIn("[progreso]", text)
        self.assertNotIn("\r", text)


# ================================================== motor de copia
class TestCopyEngine(Base):
    def test_big_files_overlap_and_all_arrive(self):
        files = {}
        for k in range(6):
            files[f"g{k}.bin"] = os.urandom(3 * MB + k * 1000)
        for k in range(15):
            files[f"p/{k}.txt"] = os.urandom(2000 + k)
        for rel, data in files.items():
            wr(os.path.join(self.src, rel), data)
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--threads", "3"]))
        for rel, data in files.items():
            self.assertEqual(rd(os.path.join(self.dst, rel)), data, rel)
        self.assertEqual(sum("copiado: g" in ln for ln in r.stdout.splitlines()), 6)
        left = [n for n in os.listdir(self.dst) if ".cpypart" in n]
        self.assertEqual(left, [])

    def test_copy_file_honours_shared_gate_and_announces_tail(self):
        data = os.urandom(5 * MB + 123)
        src = wr(os.path.join(self.src, "a.bin"), data)
        dst = os.path.join(self.dst, "a.bin")
        args = m.build_parser().parse_args([self.src, self.dst, "--block-mb", "1",
                                            "--threads", "4"])
        gate = threading.Semaphore(2)
        busy = {"now": 0, "max": 0}
        lk = threading.Lock()
        real = gate.acquire

        def acquire(*a, **k):
            got = real(*a, **k)
            if got:
                with lk:
                    busy["now"] += 1
                    busy["max"] = max(busy["max"], busy["now"])
            return got

        def release():
            with lk:
                busy["now"] -= 1
            threading.Semaphore.release(gate)
        gate.acquire, gate.release = acquire, release
        tails = []
        m.copy_file(src, dst, "a.bin", args, gate=gate, on_tail=lambda: tails.append(1))
        self.assertEqual(rd(dst), data)
        self.assertGreaterEqual(len(tails), 1)
        self.assertLessEqual(busy["max"], 2)       # nunca mas bloques que el semaforo
        self.assertEqual(busy["now"], 0)           # todos devueltos

    def test_delta_without_fingerprints_sees_change_past_first_64k(self):
        """El delta mira primero 64 KB; un cambio despues tiene que verse."""
        data = bytearray(os.urandom(4 * MB))
        p = wr(os.path.join(self.src, "vm.img"), bytes(data))
        self.ok(run([self.src, self.dst, "--block-mb", "1"]))
        data[MB + MB // 2:MB + MB // 2 + 10] = b"X" * 10      # bloque 1, tras 64 KB
        data[2 * MB + 5:2 * MB + 15] = b"Y" * 10               # bloque 2, dentro
        wr(p, bytes(data), mtime=time.time() + 60)
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync",
                         "--no-manifest"]))
        self.assertEqual(rd(os.path.join(self.dst, "vm.img")), bytes(data))
        self.assertIn("reutilizados", r.stdout)

    def test_moved_big_file_is_not_reread_or_recopied(self):
        """Mover archivos de carpeta en el origen: en el destino se mueven y
        se confirman por muestras, sin releerlos enteros ni copiarlos."""
        t = time.time() - 1000
        data = os.urandom(6 * MB)
        wr(os.path.join(self.src, "viejo", "copia.img"), data, mtime=t)
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync", "--mirror"]))
        os.makedirs(os.path.join(self.src, "nuevo"))
        os.replace(os.path.join(self.src, "viejo", "copia.img"),
                   os.path.join(self.src, "nuevo", "copia.img"))
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync", "--mirror",
                         "--mirror-delete-delay", "0"]))
        self.assertIn("movido en el destino", r.stdout)
        self.assertIn("comprobado en su nuevo sitio", r.stdout)
        self.assertNotIn("copiado: nuevo", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "nuevo", "copia.img")), data)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "viejo", "copia.img")))

    def test_moved_big_file_with_other_middle_is_fixed(self):
        """Mismo tamano, fecha y extremos pero otro centro: se corrige."""
        t = time.time() - 1000
        a = b"\0" * MB + os.urandom(4 * MB) + b"\0" * MB
        b = b"\0" * MB + os.urandom(4 * MB) + b"\0" * MB
        wr(os.path.join(self.src, "disk_a.img"), a, mtime=t)
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--mirror"]))
        os.remove(os.path.join(self.src, "disk_a.img"))
        wr(os.path.join(self.src, "disk_b.img"), b, mtime=t)
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--mirror"]))
        self.assertIn("movido en el destino", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "disk_b.img")), b)

    def _half_copied(self, rel, mb=24):
        """Deja 'rel' copiado a medias en el destino (proceso cortado)."""
        data = os.urandom(mb * MB)
        wr(os.path.join(self.src, rel), data, mtime=time.time() - 1000)
        state = os.path.join(self.dst, rel) + ".cpypart.state"
        p = subprocess.Popen([sys.executable, SCRIPT, self.src, self.dst, "--lines",
                              "--block-mb", "1", "--bwlimit", "4M"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                if len(open(state, "rb").read().splitlines()) > 6:
                    break
            except OSError:
                pass
            time.sleep(0.1)
        p.kill()
        p.wait(timeout=20)
        self.assertTrue(os.path.exists(state))
        return data

    def test_half_copied_file_moved_in_source_keeps_its_progress(self):
        """Mover de carpeta en el origen un archivo copiado a medias: su
        parcial se va con el y sigue donde iba (no empieza de cero)."""
        data = self._half_copied("A/grande.img")
        os.replace(os.path.join(self.src, "A"), os.path.join(self.src, "C"))
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--mirror",
                         "--mirror-delete-delay", "0"]))
        self.assertIn("copia a medias movida con su archivo", r.stdout)
        self.assertIn("reanudando", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "C", "grande.img")), data)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "A")))

    def test_destination_moved_as_is_still_resumes(self):
        """Mover la copia del destino tal cual (con sus parciales) a otra
        carpeta, igual que el origen: se sigue donde iba."""
        data = self._half_copied("A/grande.img")
        os.replace(os.path.join(self.src, "A"), os.path.join(self.src, "C"))
        os.replace(os.path.join(self.dst, "A"), os.path.join(self.dst, "C"))
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync", "--mirror"]))
        self.assertIn("reanudando", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "C", "grande.img")), data)

    def test_block_fingerprints_are_checked_with_first_and_last_mb(self):
        """Las huellas de bloques guardan la del primer y ultimo MB: antes de
        fiarse de ellas se leen 2 MB del destino. Un destino tocado a mano
        (mismo tamano y fecha) se detecta y se corrige igual."""
        data = bytearray(os.urandom(6 * MB))
        p = wr(os.path.join(self.src, "vm.img"), bytes(data), mtime=time.time() - 500)
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
        mpath = m.manifest_path(m.LOCAL, self.dst, "vm.img")
        with open(mpath, encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["fp"]), 2)
        d = os.path.join(self.dst, "vm.img")
        st = os.stat(d)
        with open(d, "r+b") as f:          # tocado a mano, misma fecha
            f.write(b"ZZZZ")
        os.utime(d, ns=(st.st_atime_ns, st.st_mtime_ns))
        data[4 * MB:4 * MB + 4] = b"QQQQ"
        wr(p, bytes(data))
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
        self.assertEqual(rd(d), bytes(data))

    def test_sync_of_new_file_does_not_compare(self):
        """--sync con un archivo que no esta en el destino: no hay nada con
        que comparar (antes leia trozos de lo que iba escribiendo y decia
        'casi todos los bloques cambian')."""
        data = os.urandom(12 * MB)
        wr(os.path.join(self.src, "nuevo.img"), data)
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
        self.assertNotIn("casi todos los bloques", r.stdout)
        self.assertNotIn("reutilizados", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "nuevo.img")), data)

    def _delta_same_file(self, gain):
        """Copia con delta sobre un destino IGUAL y sin huellas de bloques,
        con un umbral de 'compensa comparar' dado. Devuelve (stats, avisos)."""
        data = os.urandom(12 * MB)
        src = wr(os.path.join(self.src, "vm.img"), data)
        dst = wr(os.path.join(self.dst, "vm.img"), data, mtime=time.time() - 3600)
        args = m.build_parser().parse_args([self.src, self.dst, "--block-mb", "1",
                                            "--threads", "1", "--sync"])
        said = []
        with mock.patch.object(m, "DELTA_READ_GAIN", gain), \
                mock.patch.object(m, "log", lambda msg, console=True: said.append(msg)):
            stats = m.copy_file(src, dst, "vm.img", args, delta=True)
        self.assertEqual(rd(dst), data)
        return stats, said

    def test_delta_stops_comparing_when_reading_is_not_faster(self):
        """Sin huellas, comparar lee el destino: si leer no es mas rapido que
        escribir, deja de comparar y escribe (y lo dice)."""
        stats, said = self._delta_same_file(1e9)          # leer nunca compensa
        self.assertTrue(any("no es mas rapido" in x for x in said), said)
        self.assertGreater(stats["written"], 6 * MB)      # el resto se escribio

    def test_delta_keeps_comparing_when_reading_is_faster(self):
        stats, said = self._delta_same_file(0.0)          # leer siempre compensa
        self.assertFalse(any("no es mas rapido" in x for x in said), said)
        self.assertGreaterEqual(stats["reused"], 8 * MB)  # casi todo reutilizado
        self.assertLessEqual(stats["written"], 4 * MB)    # solo las muestras

    def test_ask_without_keyboard_replaces_nothing(self):
        """L-9: sin teclado, --ask no sustituye."""
        wr(os.path.join(self.src, "a.txt"), b"nuevo", mtime=time.time())
        wr(os.path.join(self.dst, "a.txt"), b"viejo!", mtime=time.time() - 3600)
        self.ok(run([self.src, self.dst, "--ask"], stdin=subprocess.DEVNULL))
        self.assertEqual(rd(os.path.join(self.dst, "a.txt")), b"viejo!")

    def test_path_wildcards_do_not_cross_folders(self):
        """L-15: en una ruta, '*' no pasa de carpeta; '**' si."""
        for rel in ("docs/a.log", "docs/2024/a.log", "docs/b.txt"):
            wr(os.path.join(self.src, rel), b"x")
        self.ok(run([self.src, self.dst, "--exclude", "docs/*.log"]))
        self.assertFalse(os.path.exists(os.path.join(self.dst, "docs", "a.log")))
        self.assertTrue(os.path.exists(os.path.join(self.dst, "docs", "2024", "a.log")))
        d2 = os.path.join(self.dir, "dst2")
        os.makedirs(d2)
        self.ok(run([self.src, d2, "--exclude", "docs/**/*.log"]))
        self.assertFalse(os.path.exists(os.path.join(d2, "docs", "a.log")))
        self.assertFalse(os.path.exists(os.path.join(d2, "docs", "2024", "a.log")))
        self.assertTrue(os.path.exists(os.path.join(d2, "docs", "b.txt")))

    @unittest.skipIf(os.name != "nt", "rutas UNC solo en Windows")
    def test_share_root_destination_does_not_hang(self):
        """Destino = raiz de un recurso (\\\\servidor\\recurso): la comprobacion
        de enlaces en las carpetas del destino se quedaba en un bucle sin fin
        (el padre de '\\\\servidor\\recurso\\' es el mismo)."""
        root = r"\\servidor-de-prueba\copias"
        seen = []

        def fake_lstat(p):
            seen.append(p)
            raise FileNotFoundError(p)
        res = {}

        def go():
            with mock.patch.object(m.os, "lstat", fake_lstat):
                check = m._dest_dir_guard(m.LOCAL, root)
                check(root + r"\Equipo\copia.img")
                check(root + r"\copia.img")
                res["ok"] = True
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(5)
        self.assertTrue(res.get("ok"), "se ha quedado en un bucle")
        self.assertEqual(len(seen), 1)               # solo \Equipo
        self.assertTrue(seen[0].lower().endswith("copias\\equipo"))

    @unittest.skipIf(os.name != "nt", "rutas UNC solo en Windows")
    def test_unc_split(self):
        self.assertEqual(m._unc_split(r"\\nas\copias\a\b.img"), ("nas", "copias", r"a\b.img"))
        self.assertEqual(m._unc_split(r"\\?\UNC\nas\copias\x"), ("nas", "copias", "x"))
        self.assertEqual(m._unc_split(r"\\nas\copias"), ("nas", "copias", ""))
        self.assertIsNone(m._unc_split(r"C:\datos"))
        self.assertIsNone(m._unc_split(r"\\nas"))

    def _ep(self, raw, *opts):
        ap = m.build_parser()
        args = ap.parse_args([self.src, raw] + list(opts))
        return m._endpoint(ap, args, raw, "dst")

    @unittest.skipIf(os.name != "nt", "cliente SMB de Windows solo en Windows")
    def test_smb_client_windows_turns_url_into_unc(self):
        fs, path, info = self._ep("smb://nas/copias/equipo", "--dst-smb-client", "windows")
        self.assertIs(fs, m.LOCAL)
        self.assertIsNone(info)
        self.assertEqual(path.lower(), r"\\nas\copias\equipo")
        with self.assertRaises(SystemExit):           # usuario: no vale con Windows
            self._ep("smb://ana@nas/copias", "--smb-client", "windows")

    @unittest.skipIf(os.name == "nt", "en Windows --smb-client windows es valido")
    def test_smb_client_windows_only_on_windows(self):
        r = run([self.src, "smb://nas/copias", "--smb-client", "windows"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("solo existe en Windows", r.stderr)

    def _localhost_share(self):
        if os.name != "nt" or not m._smbprotocol_installed():
            self.skipTest("Windows con smbprotocol")
        unc = "\\\\localhost\\C$" + self.dst[2:]
        if not os.path.isdir(unc):
            self.skipTest("sin acceso a \\\\localhost\\C$")
        return unc

    def _ep_or_skip(self, raw, *opts):
        try:
            return self._ep(raw, *opts)
        except SystemExit:
            self.skipTest("smb:// no puede entrar con el usuario de la sesion aqui")

    def test_smb_client_python_for_unc_path(self):
        unc = self._localhost_share()
        fs, path, info = self._ep_or_skip(unc, "--dst-smb-client", "python")
        try:
            self.assertTrue(getattr(fs, "remote", False))
            self.assertIsNone(info.get("user"))           # usuario de la sesion
            self.assertTrue(fs.isdir(path))
        finally:
            fs.close()

    def test_smb_client_auto_uses_the_faster_client(self):
        """auto: se prueban los dos clientes y se usa el que mas corre."""
        unc = self._localhost_share()
        keep = mock.patch.object(m, "SMB_RACE_KEEP_SEC", 0)     # medir cada vez
        keep.start()
        self.addCleanup(keep.stop)
        with mock.patch.object(m, "_smb_race", lambda *a: ("windows", 18e6, 6e6)):
            fs, _p, _i = self._ep_or_skip(unc)
        self.assertIs(fs, m.LOCAL)
        with mock.patch.object(m, "_smb_race", lambda *a: ("python", 6e6, 18e6)):
            fs, path, info = self._ep_or_skip(unc)       # como en la VPN
        try:
            self.assertTrue(getattr(fs, "remote", False))
        finally:
            if fs is not m.LOCAL:
                fs.close()

    def _unc_auto(self, race, user=None, rtt=0.0005):
        """_unc_as_smb en modo auto sin servidor: smb:// es un objeto falso;
        devuelve (resultado, cuantas pruebas de velocidad, cuantas conexiones)."""
        n = {"race": 0, "vfs": 0}

        class FakeVFS:
            base = "/copias"

            def close(self):
                pass

        def fake_race(*a):
            n["race"] += 1
            return race

        def fake_vfs(*a):
            n["vfs"] += 1
            return FakeVFS()
        opts = ["--dst-user", user] if user else []
        args = m.build_parser().parse_args([self.src, r"\\nas\copias"] + opts)
        with mock.patch.object(m, "_smbprotocol_installed", lambda: True), \
                mock.patch.object(m, "tcp_rtt", lambda h, p, timeout=None: rtt), \
                mock.patch.object(m, "resolve_credentials", lambda i, a, s: i), \
                mock.patch.object(m, "make_vfs", fake_vfs), \
                mock.patch.object(m, "_smb_race", fake_race):
            got = m._unc_as_smb(m.build_parser(), args, "dst", r"\\nas\copias",
                                ("nas", "copias", ""), "auto")
        return got, n["race"], n["vfs"]

    def test_smb_client_winner_is_remembered_for_a_few_minutes(self):
        """Repetir el mismo comando seguido no repite la prueba de los dos
        clientes (~8 s); si gano Windows, ni se conecta por smb://."""
        self.assertEqual(m.SMB_RACE_KEEP_SEC, 15 * 60)
        got, races, conns = self._unc_auto(("python", 6e6, 18e6))
        self.assertEqual((races, conns), (1, 1))
        self.assertEqual(got[1], "/copias")
        got, races, conns = self._unc_auto(("windows", 18e6, 6e6))
        self.assertEqual((races, conns), (0, 1))          # recordado: smb://
        self.assertEqual(got[1], "/copias")
        os.remove(m._race_memo_path())
        got, races, conns = self._unc_auto(("windows", 18e6, 6e6))
        self.assertIsNone(got)
        self.assertEqual((races, conns), (1, 1))
        got, races, conns = self._unc_auto(("python", 6e6, 18e6))
        self.assertIsNone(got)                            # recordado: Windows
        self.assertEqual((races, conns), (0, 0))

    def test_smb_client_winner_is_per_distance_and_user_and_expires(self):
        self._unc_auto(("windows", 18e6, 6e6), rtt=0.0005)       # red local
        _got, races, _c = self._unc_auto(("python", 6e6, 18e6), rtt=0.030)
        self.assertEqual(races, 1)                         # por la VPN: se mide
        _got, races, _c = self._unc_auto(("python", 6e6, 18e6), user="ana")
        self.assertEqual(races, 1)                         # otro usuario
        _got, races, _c = self._unc_auto(("python", 6e6, 18e6), rtt=0.0005)
        self.assertEqual(races, 0)
        with open(m._race_memo_path(), encoding="utf-8") as f:
            d = json.load(f)
        for v in d.values():
            v["t"] -= m.SMB_RACE_KEEP_SEC + 1               # hace mas de 15 min
        with open(m._race_memo_path(), "w", encoding="utf-8") as f:
            json.dump(d, f)
        _got, races, _c = self._unc_auto(("python", 6e6, 18e6), rtt=0.0005)
        self.assertEqual(races, 1)
        with open(m._race_memo_path(), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)), 1)         # los caducados se van

    def test_smb_client_memo_damaged_or_not_measured(self):
        """Un archivo roto se ignora (y se rehace); una prueba que no midio
        los dos clientes no se recuerda."""
        p = m._race_memo_path()
        for junk in ("{roto", "[1, 2]", '{"dst|nas|copias||cerca": 5}',
                     '{"dst|nas|copias||cerca": {"choice": "x", "t": 1e18}}'):
            with self.subTest(junk=junk):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(junk)
                _got, races, _c = self._unc_auto(("python", 6e6, 18e6))
                self.assertEqual(races, 1)
                os.remove(p)
        for race in (("windows", None, None), ("windows", 6e6, 0.0)):
            with self.subTest(race=race):
                self._unc_auto(race)
                self.assertFalse(os.path.exists(p))
        with mock.patch.object(m, "SMB_RACE_KEEP_SEC", 0):      # medir siempre
            self._unc_auto(("python", 6e6, 18e6))
            _got, races, _c = self._unc_auto(("python", 6e6, 18e6))
        self.assertEqual(races, 1)

    def _fake_smb(self, base):
        class FakeFS:                      # 'smb://' sobre el disco local
            def join(self, *a):
                return os.path.join(*a)

            def open(self, p, mode="rb"):
                return open(p, mode)
        fs = FakeFS()
        fs.base = base
        return fs

    def test_smb_race_measures_both_and_cleans_up(self):
        """La prueba de velocidad escribe en .copyresume, mide los dos
        clientes, elige con margen y no deja temporales."""
        args = m.build_parser().parse_args([self.src, self.dst, "--threads", "2"])
        with mock.patch.object(m, "SMB_RACE_SEC", 0.5):
            choice, win, py = m._smb_race(args, "dst", self.dst, self._fake_smb(self.dst))
        self.assertIn(choice, ("windows", "python"))
        self.assertGreater(win, 0)
        self.assertGreater(py, 0)
        # ni el temporal ni la carpeta .copyresume que hizo falta para el
        self.assertFalse(os.path.exists(os.path.join(self.dst, ".copyresume")))
        speeds = iter([6e6, 18e6])         # Windows 6 MB/s, smb:// 18 MB/s
        with mock.patch.object(m, "_measure_speed", lambda *a: next(speeds)):
            self.assertEqual(m._smb_race(args, "dst", self.dst,
                                         self._fake_smb(self.dst))[0], "python")
        speeds = iter([10e6, 11e6])        # empate: el de Windows (menos CPU)
        with mock.patch.object(m, "_measure_speed", lambda *a: next(speeds)):
            self.assertEqual(m._smb_race(args, "dst", self.dst,
                                         self._fake_smb(self.dst))[0], "windows")

    @unittest.skipUnless(os.name == "nt", "sin la cache de Windows: solo Windows")
    def test_smb_race_measures_windows_like_a_copy(self):
        """El cliente de Windows se mide como copia: sin la cache, un bloque
        detras de otro con varias peticiones en camino a la vez (con trozos
        de uno en uno salia hasta 3 veces mas lento y ganaba smb://, que
        gasta mas CPU). Al escribir y al leer."""
        args = m.build_parser().parse_args([self.src, self.dst])
        big = wr(os.path.join(self.src, "grande.bin"), os.urandom(40 * MB))
        made, runs = [], []
        real_w, real_r, real_ms = m._DirectWriter, m._DirectReader, m._measure_speed

        def writer(path, chunk=None, depth=1):
            made.append(("w", chunk, depth))
            return real_w(path, chunk, depth)

        def reader(path, chunk, depth=1):
            made.append(("r", chunk, depth))
            return real_r(path, chunk, depth)

        def measure(n, secs, make, chunk=m._RACE_CHUNK):
            runs.append((n, chunk))
            return real_ms(n, secs, make, chunk)
        with mock.patch.object(m, "DIRECT_IO", "force"), \
                mock.patch.object(m, "SMB_RACE_SEC", 0.3), \
                mock.patch.object(m, "_DirectWriter", writer), \
                mock.patch.object(m, "_DirectReader", reader), \
                mock.patch.object(m, "_measure_speed", measure), \
                mock.patch.object(m, "_find_big_file", lambda root: (big, 40 * MB)):
            _c, win_w, py_w = m._smb_race(args, "dst", self.dst, self._fake_smb(self.dst))
            _c, win_r, py_r = m._smb_race(args, "src", self.src, self._fake_smb(self.src))
        self.assertEqual(made, [("w", m.DIRECT_CHUNK, m.DIRECT_DEPTH_NET),
                                ("r", m.DIRECT_CHUNK_LOCAL, m.DIRECT_DEPTH)])
        self.assertEqual([runs[0], runs[2]], [(1, m._RACE_WBLOCK), (1, m._RACE_RBLOCK)])
        self.assertTrue(win_w > 0 and py_w > 0 and win_r > 0 and py_r > 0)
        self.assertFalse(os.path.exists(os.path.join(self.dst, ".copyresume")))

    def test_response_time_is_a_real_round_trip(self):
        """La medida que decide 'red lenta' es abrir una conexion TCP (ninguna
        cache la puede contestar); un puerto cerrado da None."""
        import socket as so
        srv = so.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        try:
            rtt = m.tcp_rtt("127.0.0.1", srv.getsockname()[1])
            self.assertIsNotNone(rtt)
            self.assertLess(rtt, 0.5)
        finally:
            srv.close()
        closed = so.socket()
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
        closed.close()
        self.assertIsNone(m.tcp_rtt("127.0.0.1", port, timeout=1.0))

    def test_response_time_resolves_the_name_once_and_does_not_count_it(self):
        """El nombre se resuelve una vez para las tres conexiones y ese tiempo
        no cuenta como ida y vuelta (no es un viaje al servidor)."""
        import _socket
        import socket as so
        srv = so.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        real, calls = _socket.getaddrinfo, []

        def slow(*a, **k):
            calls.append(a[0])
            time.sleep(0.4)
            return real(*a, **k)
        try:
            with mock.patch("_socket.getaddrinfo", slow):
                rtt = m.tcp_rtt("localhost", srv.getsockname()[1])
        finally:
            srv.close()
        self.assertEqual(calls, [b"localhost"])
        self.assertIsNotNone(rtt)
        self.assertLess(rtt, 0.3)
        self.assertIsNone(m.tcp_rtt("nombre-que-no-existe.invalid", 445, timeout=1.0))

    @unittest.skipIf(os.name != "nt", "rutas UNC solo en Windows")
    def test_response_time_of_a_unc_path_is_measured_while_walking(self):
        """La medida por TCP de una ruta UNC empieza antes de recorrer el
        origen y se usa al llegar a ella (una sola vez); la de un disco local
        no se adelanta."""
        calls = []

        def slow(fs, root):
            calls.append(root)
            time.sleep(0.3)
            return 0.025
        unc = r"\\servidor\recurso\carpeta"
        with mock.patch.dict(m._RTT_SEEN, clear=True), \
                mock.patch.object(m, "_response_time", slow):
            t0 = time.perf_counter()
            m.response_time_ahead(m.LOCAL, unc)
            m.response_time_ahead(m.LOCAL, self.src)
            self.assertLess(time.perf_counter() - t0, 0.2)
            self.assertEqual(m.response_time(m.LOCAL, unc), 0.025)
            self.assertEqual(m.response_time(m.LOCAL, unc), 0.025)
            self.assertEqual(calls, [unc])

    def test_early_response_time_without_a_thread_is_measured_when_needed(self):
        unc = r"\\servidor\recurso\carpeta"

        def no_thread(*a):
            raise RuntimeError("can't start new thread")
        with mock.patch.dict(m._RTT_SEEN, clear=True), \
                mock.patch.object(m, "_response_time", return_value=0.04) as rt, \
                mock.patch.object(m._thread, "start_new_thread", no_thread):
            m.response_time_ahead(m.LOCAL, unc)
            self.assertEqual(rt.call_count, 0)
            self.assertEqual(m.response_time(m.LOCAL, unc), 0.04)
            self.assertEqual(rt.call_count, 1)

    def test_startup_loads_only_what_it_uses(self):
        """Arrancar no carga shutil (argparse lo importaba solo para saber el
        ancho de la consola: se le da hecho, el mismo, COLUMNS o 80), socket
        (medir la respuesta usa _socket), hashlib (OpenSSL: solo si hay
        huellas), uuid, fnmatch (solo con filtros) ni unicodedata: medido,
        de 82 a 65 ms para cargar el script, mas ~25 ms de shutil y socket."""
        code = ("import sys; sys.argv = ['CopyResume.py']; import CopyResume as c; "
                "ap = c.build_parser(); c.tcp_rtt('127.0.0.1', 9, timeout=0.2); "
                "print(*[x for x in ('shutil', 'socket', 'hashlib', 'uuid', 'fnmatch', "
                "'unicodedata') if x in sys.modules], ap._get_formatter()._width)")
        for cols, width in (("70", "68"), ("", "78")):
            env = dict(os.environ, COLUMNS=cols)
            r = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True)
            self.assertEqual(r.stdout.split(), [width], r.stderr)

    @unittest.skipIf(os.name != "nt", "rutas UNC solo en Windows")
    def test_slow_unc_without_smbprotocol_says_why(self):
        """Servidor lento pero sin smbprotocol: sigue con Windows Y lo dice."""
        said = []
        with mock.patch.object(m, "_smbprotocol_installed", lambda: False), \
                mock.patch.object(m, "tcp_rtt", lambda h, p, timeout=None: 0.064), \
                mock.patch.object(m, "log", lambda msg, console=True: said.append(msg)):
            fs, path, info = self._ep(r"\\nas-lejano\copias")
        self.assertIs(fs, m.LOCAL)
        self.assertTrue(any("64 ms" in x and "smbprotocol" in x for x in said), said)

    def test_manifest_key_backslash_only_on_windows(self):
        """ML-1: en Linux 'a\\b' y 'a/b' son archivos distintos."""
        a = m.manifest_path(m.LOCAL, self.dst, "a\\b.txt")
        b = m.manifest_path(m.LOCAL, self.dst, "a/b.txt")
        if os.name == "nt":
            self.assertEqual(a, b)
        else:
            self.assertNotEqual(a, b)

    def test_mirror_removes_the_block_fingerprints_of_what_it_removes(self):
        """--mirror retira un archivo grande que ya no esta en el origen: su
        huella de bloques no se queda huerfana en .copyresume (con y sin
        cuarentena)."""
        for delay in ("0", "7"):
            with self.subTest(delay=delay):
                p = wr(os.path.join(self.src, "viejo.img"), os.urandom(3 * MB))
                self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
                mpath = m.manifest_path(m.LOCAL, self.dst, "viejo.img")
                self.assertTrue(os.path.exists(mpath))
                os.remove(p)
                self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync", "--mirror",
                             "--mirror-delete-delay", delay]))
                self.assertFalse(os.path.exists(os.path.join(self.dst, "viejo.img")))
                self.assertFalse(os.path.exists(mpath))

    def test_orphan_block_fingerprints_are_deleted(self):
        """Una huella cuyo archivo ya no esta en el destino (borrado a mano)
        y el .tmp de una ejecucion que murio se borran; la de un archivo de
        una carpeta excluida (que sigue en el destino) se conserva."""
        wr(os.path.join(self.src, "fuera", "grande.img"), os.urandom(3 * MB))
        wr(os.path.join(self.src, "dentro", "otro.img"), os.urandom(3 * MB))
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
        m_fuera = m.manifest_path(m.LOCAL, self.dst, "fuera/grande.img")
        m_otro = m.manifest_path(m.LOCAL, self.dst, "dentro/otro.img")
        self.assertTrue(os.path.exists(m_fuera) and os.path.exists(m_otro))
        wr(m_otro + ".tmp", b"{a medias")
        # la carpeta 'fuera' se excluye: su huella se queda (su archivo esta)
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync", "--exclude", "fuera/"]))
        self.assertTrue(os.path.exists(m_fuera))
        self.assertFalse(os.path.exists(m_otro + ".tmp"))
        # borrado a mano en origen y destino: su huella ya no sirve
        for root in (self.src, self.dst):
            shutil.rmtree(os.path.join(root, "dentro"))
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
        self.assertFalse(os.path.exists(m_otro))
        self.assertTrue(os.path.exists(m_fuera))
        self.assertIn("1 huellas de bloques", r.stdout)
        # y si ya no queda ninguna, tampoco la carpeta
        for root in (self.src, self.dst):
            shutil.rmtree(os.path.join(root, "fuera"))
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"]))
        self.assertFalse(os.path.exists(os.path.join(self.dst, ".copyresume")))

    def test_expired_smb_memo_file_is_deleted(self):
        """El ganador SMB recordado no sirve pasados 15 min: si no queda nada
        vigente, el archivo se borra (no se queda para siempre)."""
        p = m._race_memo_path()
        m._race_memo_put("dst|nas|copias||cerca", "python", 6e6, 18e6)
        self.assertEqual(m._race_memo_get("dst|nas|copias||cerca")["choice"], "python")
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        for v in d.values():
            v["t"] -= m.SMB_RACE_KEEP_SEC + 1
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.assertIsNone(m._race_memo_get("dst|nas|copias||cerca"))
        self.assertFalse(os.path.exists(p))

    def test_any_copy_deletes_an_expired_smb_memo(self):
        """Tambien una copia sin rutas UNC borra lo recordado ya caducado: si
        no, se quedaria hasta la proxima copia que mida el cliente SMB."""
        p = m._race_memo_path()
        m._race_memo_put("dst|nas|copias||cerca", "python", 6e6, 18e6)
        self.ok(run([self.src, self.dst]))
        self.assertTrue(os.path.exists(p))                  # aun vale
        old = time.time() - m.SMB_RACE_KEEP_SEC - 1
        os.utime(p, (old, old))
        self.ok(run([self.src, self.dst]))
        self.assertFalse(os.path.exists(p))

    def test_empty_vss_list_file_is_deleted(self):
        """La lista de instantaneas VSS pendientes de borrar: sin ninguna, no
        se deja el archivo en la carpeta temporal."""
        p = os.path.join(self.dir, "copyresume-vss.json")
        with mock.patch.object(m, "_vss_registry_path", lambda: p):
            m._vss_registry(lambda items: items + [{"id": "x", "host": "h"}])
            self.assertTrue(os.path.exists(p))
            m._vss_registry(lambda items: [])
            self.assertFalse(os.path.exists(p))


# ================================================== copias de seguridad
class TestBackupSafety(Base):
    def repo(self):
        return os.path.join(self.dir, "repo")

    def backup(self, *extra):
        wr(os.path.join(self.src, "a.txt"), b"contenido")
        return self.ok(run([self.src, self.repo(), "--backup"] + list(extra)))

    def test_restore_into_the_repository_is_refused(self):
        """M-2: extraer dentro del propio repositorio lo estropearia."""
        self.backup()
        before = sorted(os.listdir(self.repo()))
        for target in (self.repo(), os.path.join(self.repo(), "dentro")):
            r = self.no_tb(run([self.repo(), target, "--restore"]))
            self.assertEqual(r.returncode, 2, r.stdout[-1500:])
        self.assertEqual(sorted(os.listdir(self.repo())), before)

    def test_restore_respects_destination_lock(self):
        """M-1: otra ejecucion trabajando en DESTINO lo bloquea."""
        self.backup()
        out = os.path.join(self.dir, "out")
        os.makedirs(out)
        wr(os.path.join(out, m.LOCK_FILE), json.dumps(
            {"host": "otro-equipo-de-prueba", "pid": 4242,
             "start": "2026-01-01 00:00:00", "token": "x"}).encode())
        r = self.no_tb(run([self.repo(), out, "--restore"]))
        self.assertEqual(r.returncode, 2, r.stdout[-1500:])
        self.assertFalse(os.path.exists(os.path.join(out, "a.txt")))

    def test_parity_change_is_saved(self):
        """M-3: --parity en un repositorio existente se guarda."""
        self.backup()
        wr(os.path.join(self.src, "b.txt"), b"mas")
        self.ok(run([self.src, self.repo(), "--backup", "--parity", "8"]))
        for name in (m.REPO_FILE, m.REPO_FILE + ".copia"):
            with open(os.path.join(self.repo(), name), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["parity"], 8, name)

    def test_previous_backup_found_when_source_path_has_links(self):
        """El origen escrito a traves de un enlace (como /var -> /private/var
        en macOS o RUNNER~1 en Windows) sigue reconociendo su copia anterior:
        la segunda copia no vuelve a leer nada."""
        real = os.path.join(self.dir, "real")
        wr(os.path.join(real, "a.txt"), b"uno")
        wr(os.path.join(real, "sub", "b.bin"), os.urandom(300_000))
        link = os.path.join(self.dir, "enlace")
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", link, real],
                           check=True, capture_output=True)
        else:
            os.symlink(real, link)
        self.ok(run([link, self.repo(), "--backup"]))
        r = self.ok(run([link, self.repo(), "--backup"]))
        self.assertIn("copia anterior", r.stdout)
        self.assertIn("Cambios: 0 archivos", r.stdout)
        r = self.ok(run([real, self.repo(), "--backup", "--keep", "1"]))
        self.assertIn("Cambios: 0 archivos", r.stdout)   # mismo origen, otra ruta
        if os.name == "nt":
            os.rmdir(link)

    def test_snapshot_number_is_always_the_list_position(self):
        """L-4: '--at 99' nunca elige una copia cuyo id empiece por 99."""
        snaps = [{"id": "99ab12cd", "time_ns": 1}, {"id": "12ab34cd", "time_ns": 2}]
        with self.assertRaises(m.RepoError):
            m.select_snapshot(snaps, "99")
        self.assertIs(m.select_snapshot(snaps, "-1"), snaps[1])
        self.assertIs(m.select_snapshot(snaps, "1"), snaps[0])
        self.assertIs(m.select_snapshot(snaps, "99ab"), snaps[0])


# ============================== copias que se solapan y viajes por archivo
def _foreign_lock(folder, host="otro-equipo", pid=4321):
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, m.LOCK_FILE)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"host": host, "pid": pid, "start": "2026-01-01 10:00:00",
                   "token": "ajeno"}, f)
    return p


class TestOverlappingCopies(Base):
    """Sin bloqueo por archivo al copiar carpetas: dos copias que se solapan
    (una en una carpeta de la otra) se detectan al empezar."""

    def test_copy_into_folder_of_running_copy_is_refused(self):
        wr(os.path.join(self.src, "a.txt"), b"a")
        _foreign_lock(self.dst)                       # otra copia en DESTINO
        inner = os.path.join(self.dst, "sub", "mas")
        os.makedirs(inner)
        r = self.no_tb(run([self.src, inner]))
        self.assertEqual(r.returncode, m.EXIT_USAGE, r.stdout)
        self.assertIn("que contiene este destino", r.stdout)
        self.assertIn("otro-equipo", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(inner, "a.txt")))
        self.assertFalse(os.path.exists(os.path.join(inner, m.LOCK_FILE)))
        r = self.ok(run([self.src, inner, "--force-unlock"]))
        self.assertIn("se ignora (--force-unlock)", r.stdout)
        self.assertEqual(rd(os.path.join(inner, "a.txt")), b"a")

    def test_copy_over_folder_with_running_copy_inside_is_refused(self):
        wr(os.path.join(self.src, "sub", "a.txt"), b"a")
        wr(os.path.join(self.src, "b.txt"), b"b")
        lock = _foreign_lock(os.path.join(self.dst, "sub"))
        before = rd(lock)
        r = self.no_tb(run([self.src, self.dst, "--mirror"]))
        self.assertEqual(r.returncode, m.EXIT_USAGE, r.stdout)
        self.assertIn("dentro de este destino", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "b.txt")))
        # con --force-unlock se copia; el bloqueo ajeno ni se copia, ni se
        # compara, ni va a la cuarentena del espejo
        self.ok(run([self.src, self.dst, "--mirror", "--force-unlock"]))
        self.assertEqual(rd(os.path.join(self.dst, "sub", "a.txt")), b"a")
        self.assertEqual(rd(lock), before)
        self.assertFalse(os.path.exists(os.path.join(self.dst, m.TRASH_DIR)))

    def test_lock_of_finished_copy_in_subfolder_is_ignored(self):
        wr(os.path.join(self.src, "sub", "a.txt"), b"a")
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait(timeout=10)
        lock = _foreign_lock(os.path.join(self.dst, "sub"),
                             host=m.socket.gethostname(), pid=proc.pid)
        self.ok(run([self.src, self.dst, "--mirror"]))
        self.assertEqual(rd(os.path.join(self.dst, "sub", "a.txt")), b"a")
        self.assertTrue(os.path.exists(lock))

    def test_folder_copy_takes_no_per_file_lock_single_file_does(self):
        for i in range(5):
            wr(os.path.join(self.src, f"f{i}.txt"), b"x" * (100 + i))
        runner = os.path.join(self.dir, "runner.py")
        with open(runner, "w", encoding="utf-8") as f:
            f.write("import importlib.util, sys\n"
                    f"spec = importlib.util.spec_from_file_location('cr', {SCRIPT!r})\n"
                    "m = importlib.util.module_from_spec(spec)\n"
                    "spec.loader.exec_module(m)\n"
                    "def boom(*a, **k):\n"
                    "    raise RuntimeError('BLOQUEO POR ARCHIVO')\n"
                    "m.acquire_file_lock = boom\n"
                    f"sys.argv = [{SCRIPT!r}] + sys.argv[1:]\n"
                    "m.main()\n")
        r = subprocess.run([sys.executable, runner, self.src, self.dst, "--lines"],
                           capture_output=True, text=True, timeout=120)
        self.ok(r)
        self.assertNotIn("BLOQUEO POR ARCHIVO", r.stdout + r.stderr)
        self.assertEqual(len([n for n in os.listdir(self.dst) if n.endswith(".txt")]), 5)
        # un solo archivo: no se escanea el destino, se usa el bloqueo por archivo
        one = os.path.join(self.dir, "uno")
        r = subprocess.run([sys.executable, runner, os.path.join(self.src, "f0.txt"), one,
                            "--sync", "--lines"], capture_output=True, text=True, timeout=120)
        self.assertIn("BLOQUEO POR ARCHIVO", r.stdout + r.stderr)

    def test_other_copy_helper(self):
        p = os.path.join(self.dst, m.LOCK_FILE)
        self.assertIsNone(m._other_copy(m.LOCAL, p))              # no existe
        with open(p, "wb") as f:
            f.write(m._lock_payload({"token": "x"}))
        self.assertIsNone(m._other_copy(m.LOCAL, p))              # es nuestro
        _foreign_lock(self.dst)
        self.assertIn("otro-equipo", m._other_copy(m.LOCAL, p))
        open(p, "wb").close()                                     # vacio y reciente
        self.assertEqual(m._other_copy(m.LOCAL, p), "desconocido")
        old = time.time() - 60
        os.utime(p, (old, old))                                   # vacio y viejo
        self.assertIsNone(m._other_copy(m.LOCAL, p))
        # carpetas superiores: hasta la raiz, sin bucles
        deep = os.path.join(self.dst, "a", "b")
        os.makedirs(deep)
        _foreign_lock(self.dst)
        where, who = m._ancestor_copy(m.LOCAL, deep)
        self.assertEqual(os.path.normcase(where), os.path.normcase(self.dst))
        self.assertIn("otro-equipo", who)
        self.assertIsNone(m._ancestor_copy(m.LOCAL, self.src))


class TestFewerTripsPerFile(Base):
    """FTP/WebDAV: un archivo nuevo no pregunta por su parcial (el escaneo
    ya dice que no hay) ni consulta el parcial antes de publicarlo."""

    def setUp(self):
        super().setUp()
        import test_CopyResume_remote as tr
        self.tr = tr
        self.server_root = os.path.join(self.dir, "srv")
        os.makedirs(self.server_root)

    def test_ftp_new_files_do_not_ask_for_their_partial(self):
        tr = self.tr
        for i in range(4):
            wr(os.path.join(self.src, "c", f"f{i}.txt"), os.urandom(3000 + i))
        wr(os.path.join(self.src, "big.bin"), os.urandom(2 * MB + 5))
        seen = []
        orig = tr._FTPHandler._dispatch

        def spy(h, verb, arg):
            seen.append((verb, arg))
            return orig(h, verb, arg)
        with mock.patch.object(tr._FTPHandler, "_dispatch", spy), \
                tr.MiniFTP(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync", "--block-mb", "1"],
                            env=dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)))
            self.assertIn("5 copiados", r.stdout)
        asked = [(v, a) for v, a in seen if a.endswith(".cpypart")
                 and v in ("SIZE", "CWD", "MLST", "MDTM")]
        self.assertEqual(asked, [])
        for i in range(4):
            self.assertEqual(rd(os.path.join(self.server_root, "d", "c", f"f{i}.txt")),
                             rd(os.path.join(self.src, "c", f"f{i}.txt")))
        self.assertEqual(rd(os.path.join(self.server_root, "d", "big.bin")),
                         rd(os.path.join(self.src, "big.bin")))

    def test_dav_truncated_upload_of_new_file_is_redone(self):
        """Si el servidor guarda menos de lo enviado, se ve en la consulta
        tras publicar: se borra y se repite (no habia nada que perder)."""
        tr = self.tr
        data = os.urandom(50_000)
        wr(os.path.join(self.src, "a.bin"), data)
        orig = tr._DAVHandler.do_PUT
        cut = {"n": 0}

        def short_put(h):
            # (un archivo pequeno nuevo se sube con su nombre, sin parcial)
            if cut["n"] == 0 and h.path.endswith("/a.bin"):
                cut["n"] += 1
                full = h._path()
                body = h._body()
                with open(full, "wb") as f:
                    f.write(body[:1000])
                h._send(201)
                return
            return orig(h)
        with mock.patch.object(tr._DAVHandler, "do_PUT", short_put), \
                tr.MiniDAV(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync"],
                            env=dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)))
        self.assertEqual(cut["n"], 1)
        self.assertIn("quedo con 1000 bytes", r.stdout)
        self.assertEqual(rd(os.path.join(self.server_root, "d", "a.bin")), data)

    def test_ftp_new_small_files_uploaded_with_their_name(self):
        """Sin parcial ni renombrado (RNFR/RNTO); si la subida se corta, no
        queda nada a medias y se repite."""
        tr = self.tr
        for i in range(5):
            wr(os.path.join(self.src, f"f{i}.txt"), os.urandom(4000 + i))
        seen = []
        orig = tr._FTPHandler._dispatch
        cut = {"n": 0}

        def spy(h, verb, arg):
            seen.append((verb, arg))
            if verb == "STOR" and arg.endswith("f3.txt") and cut["n"] == 0:
                cut["n"] += 1
                raise ConnectionResetError("corte simulado")
            return orig(h, verb, arg)
        with mock.patch.object(tr._FTPHandler, "_dispatch", spy), \
                tr.MiniFTP(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync"],
                            env=dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)))
        self.assertIn("5 copiados", r.stdout)
        self.assertEqual(cut["n"], 1)
        # solo el que se corto se repite por el camino seguro (parcial y
        # renombrado); los demas, con su nombre y sin renombrar
        ren = [a for v, a in seen if v in ("RNFR", "RNTO")]
        self.assertTrue(all("f3.txt" in a for a in ren), ren)
        parts = [a for v, a in seen if v == "STOR" and a.endswith(m.PART)]
        self.assertTrue(all("f3.txt" in a for a in parts), parts)
        self.assertFalse(os.path.exists(os.path.join(self.server_root, "d",
                                                     "f3.txt" + m.PART)))
        for i in range(5):
            self.assertEqual(rd(os.path.join(self.server_root, "d", f"f{i}.txt")),
                             rd(os.path.join(self.src, f"f{i}.txt")))

    def test_dav_new_small_files_put_with_their_name(self):
        """PUT con su nombre y sin MOVE; si la subida falla, lo que quedo con
        su nombre se borra (DELETE) y el reintento va por parcial y MOVE."""
        tr = self.tr
        data, good = os.urandom(50_000), os.urandom(3000)
        wr(os.path.join(self.src, "a.bin"), data)
        wr(os.path.join(self.src, "b.bin"), good)
        calls = []
        cut = {"n": 0}
        o_put, o_move, o_del = (tr._DAVHandler.do_PUT, tr._DAVHandler.do_MOVE,
                                tr._DAVHandler.do_DELETE)

        def put(h):
            calls.append(("PUT", h.path))
            if cut["n"] == 0 and h.path.endswith("/a.bin"):
                cut["n"] += 1
                body = h._body()
                with open(h._path(), "wb") as f:
                    f.write(body[:1000])        # a medias, con su nombre
                h._send(500, b"fallo simulado")
                return
            return o_put(h)

        def move(h):
            calls.append(("MOVE", h.path))
            return o_move(h)

        def delete(h):
            calls.append(("DELETE", h.path))
            return o_del(h)
        with mock.patch.object(tr._DAVHandler, "do_PUT", put), \
                mock.patch.object(tr._DAVHandler, "do_MOVE", move), \
                mock.patch.object(tr._DAVHandler, "do_DELETE", delete), \
                tr.MiniDAV(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync"],
                            env=dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)))
        self.assertIn("2 copiados", r.stdout)
        self.assertEqual(cut["n"], 1)
        first = calls.index(("PUT", "/d/a.bin"))
        self.assertIn(("DELETE", "/d/a.bin"), calls[first:], calls)
        self.assertIn(("PUT", "/d/b.bin"), calls)
        self.assertFalse([p for v, p in calls if "b.bin" in p and v == "MOVE"], calls)
        self.assertFalse([p for v, p in calls if p.endswith("b.bin" + m.PART)], calls)
        self.assertEqual(rd(os.path.join(self.server_root, "d", "a.bin")), data)
        self.assertEqual(rd(os.path.join(self.server_root, "d", "b.bin")), good)
        self.assertEqual(sorted(os.listdir(os.path.join(self.server_root, "d"))),
                         [".copyresume", "a.bin", "b.bin"])

    def test_ftp_update_mode_keeps_the_partial_and_rename(self):
        """Con --update no se sube con su nombre: uno a medias con la fecha
        de ahora pareceria mas nuevo que el origen."""
        tr = self.tr
        data = os.urandom(5000)
        wr(os.path.join(self.src, "n.txt"), data)
        seen = []
        orig = tr._FTPHandler._dispatch

        def spy(h, verb, arg):
            seen.append((verb, arg))
            return orig(h, verb, arg)
        with mock.patch.object(tr._FTPHandler, "_dispatch", spy), \
                tr.MiniFTP(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync", "--update"],
                            env=dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)))
        self.assertIn("1 copiados", r.stdout)
        self.assertTrue([a for v, a in seen if v == "STOR" and a.endswith("n.txt" + m.PART)],
                        seen)
        self.assertTrue([a for v, a in seen if v == "RNTO" and a.endswith("n.txt")], seen)
        self.assertEqual(rd(os.path.join(self.server_root, "d", "n.txt")), data)

    def _many(self, n=24):
        for i in range(n):
            wr(os.path.join(self.src, f"c{i % 3}", f"f{i:02d}.txt"), os.urandom(2000 + i))
        wr(os.path.join(self.src, "big.bin"), os.urandom(3 * MB + 7))
        return n + 1

    def _same_tree(self, there):
        for dp, _ds, fs in os.walk(self.src):
            for name in fs:
                rel = os.path.relpath(os.path.join(dp, name), self.src)
                self.assertEqual(rd(os.path.join(there, rel)), rd(os.path.join(dp, name)), rel)

    def test_ftp_several_files_at_once_and_index_complete(self):
        tr = self.tr
        n = self._many()
        busy, peak = {"n": 0}, {"n": 0}
        lk = threading.Lock()
        orig = tr._FTPHandler._dispatch

        def spy(h, verb, arg):
            if verb != "STOR":
                return orig(h, verb, arg)
            with lk:
                busy["n"] += 1
                peak["n"] = max(peak["n"], busy["n"])
            try:
                time.sleep(0.05)
                return orig(h, verb, arg)
            finally:
                with lk:
                    busy["n"] -= 1
        env = dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)
        with mock.patch.object(tr._FTPHandler, "_dispatch", spy), \
                tr.MiniFTP(self.server_root) as s:
            url = s.url("/d")
            r = self.ok(run([self.src, url, "--sync", "--block-mb", "1",
                             "--file-threads", "4"], env=env))
            self.assertIn(f"{n} copiados", r.stdout)
            self.assertIn("4 a la vez", r.stdout)
            # el indice de fechas tiene todos (lo escriben varios hilos)
            r = self.ok(run([self.src, url, "--block-mb", "1"], env=env))
            self.assertIn(f"0 copiados, {n} ya estaban al dia", r.stdout)
        self.assertGreater(peak["n"], 1)
        self._same_tree(os.path.join(self.server_root, "d"))

    def test_ftp_server_connection_limit_uses_what_it_accepts(self):
        tr = self.tr
        n = self._many(12)
        live = {"n": 0}
        lk = threading.Lock()
        orig = tr._FTPHandler.handle

        def limited(h):
            with lk:
                live["n"] += 1
                over = live["n"] > 2
            try:
                if over:
                    h._say("421 Demasiadas conexiones desde tu equipo")
                    return
                return orig(h)
            finally:
                with lk:
                    live["n"] -= 1
        env = dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)
        with mock.patch.object(tr._FTPHandler, "handle", limited), \
                tr.MiniFTP(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync", "--file-threads", "6"],
                            env=env))
        self.assertIn("no admite mas conexiones", r.stdout)
        self.assertIn("se usan 2", r.stdout)
        self.assertIn(f"{n} copiados", r.stdout)
        self._same_tree(os.path.join(self.server_root, "d"))

    def test_dav_upload_and_download_several_at_once(self):
        tr = self.tr
        n = self._many(15)
        env = dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)
        back = os.path.join(self.dir, "back")
        with tr.MiniDAV(self.server_root) as s:
            r = self.ok(run([self.src, s.url("/d"), "--sync", "--file-threads", "3"],
                            env=env))
            self.assertIn("3 a la vez", r.stdout)
            self.assertIn(f"{n} copiados", r.stdout)
            r = self.ok(run([s.url("/d"), back, "--sync", "--file-threads", "5"], env=env))
            self.assertIn("5 a la vez", r.stdout)
        self._same_tree(os.path.join(self.server_root, "d"))
        self._same_tree(back)


# ================================================== huellas de bloque (BLAKE3)
class TestBlockHashes(Base):
    """BLAKE3 si esta instalada; cada diario y manifiesto anota su algoritmo
    y nunca se comparan huellas de algoritmos distintos."""

    def env(self, name=None):
        e = dict(os.environ, HOME=self.dir, USERPROFILE=self.dir)
        e.pop("COPYRESUME_HASH", None)
        if name:
            e["COPYRESUME_HASH"] = name
        return e

    def other(self):
        """Un algoritmo disponible distinto del de por defecto (o None)."""
        rest = [n for n in m.BLOCK_HASHES if n != m.BLOCK_HASH_NAME]
        return rest[0] if rest else None

    def test_default_is_blake3_when_installed(self):
        have = importlib.util.find_spec("blake3") is not None
        self.assertEqual("blake3" in m.BLOCK_HASHES, have)
        if not os.environ.get("COPYRESUME_HASH"):
            self.assertEqual(m.BLOCK_HASH_NAME, "blake3" if have else "blake2b")
        wr(os.path.join(self.src, "a.txt"), b"hola")
        r = self.ok(run([self.src, self.dst], env=self.env()))
        self.assertIn(f"Huellas: {m.BLOCK_HASH_NAME.upper()}", r.stdout)

    def _half_copied(self, name, hname):
        """Parcial con el bloque 0 copiado y su diario hecho con 'hname'."""
        data = os.urandom(3 * MB + 11)
        src = wr(os.path.join(self.src, name), data, mtime=1_700_000_000)
        st = os.stat(src)
        dst = os.path.join(self.dst, name)
        with open(dst + m.PART, "wb") as f:
            f.write(data[:MB])
        fp = m.file_fingerprints(src, len(data))
        m.state_create(dst, st.st_size, st.st_mtime_ns, MB, fp[0], fp[1],
                       extra={"hash": hname})
        h = (m.BLOCK_HASHES[hname](data[:MB]) if hname in m.BLOCK_HASHES
             else m.NO_HASH if hname == m.NO_HASH else "0" * 16)
        m.state_append(dst, m.journal_line(0, h))
        return data, dst

    def test_resume_journal_made_with_the_other_hash(self):
        """El diario se hizo con el otro algoritmo: se reanuda con el (el
        bloque ya copiado se relee y cuadra; no se recopia)."""
        names = list(m.BLOCK_HASHES)
        for hname in names:
            for default in names:
                with self.subTest(diario=hname, ahora=default):
                    shutil.rmtree(self.dst)
                    os.makedirs(self.dst)
                    data, dst = self._half_copied("v.bin", hname)
                    r = self.ok(run([self.src, self.dst, "--block-mb", "1"],
                                    env=self.env(default)))
                    self.assertIn("reanudando: 1 de 4 bloques", r.stdout)
                    self.assertNotIn("no coincidian", r.stdout)
                    self.assertNotIn("desde cero", r.stdout)
                    self.assertEqual(rd(dst), data)

    def test_resume_without_block_hashes_compares_with_the_source(self):
        """Diario de una copia normal (sin huellas de bloque): al reanudar, el
        ultimo bloque anotado se compara con los mismos bytes del origen; si
        no coincide, se recopia."""
        for broken in (False, True):
            with self.subTest(danado=broken):
                shutil.rmtree(self.dst)
                os.makedirs(self.dst)
                data, dst = self._half_copied("v.bin", m.NO_HASH)
                if broken:
                    with open(dst + m.PART, "r+b") as f:
                        f.seek(100)
                        f.write(bytes([data[100] ^ 1]))
                r = self.ok(run([self.src, self.dst, "--block-mb", "1"], env=self.env()))
                self.assertIn("reanudando: 1 de 4 bloques", r.stdout)
                self.assertEqual("1 bloques no coincidian" in r.stdout, broken)
                self.assertNotIn("desde cero", r.stdout)
                self.assertEqual(rd(dst), data)

    def test_block_hashes_only_where_they_are_used(self):
        """Las huellas de bloque solo sirven a --sync/--delta (y a
        --verify-final): una copia normal no las calcula ni las guarda, y
        borra las que describian la version anterior; --sync las guarda.
        Igual por FTP."""
        big = wr(os.path.join(self.src, "vm.img"), os.urandom(3 * MB), mtime=1_700_000_000)
        self.ok(run([self.src, self.dst, "--block-mb", "1"], env=self.env()))
        self.assertFalse(os.path.exists(os.path.join(self.dst, m.MANIFEST_DIR)))
        os.utime(big, (1_700_000_100, 1_700_000_100))
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"], env=self.env()))
        mp = self._manifest()
        os.utime(big, (1_700_000_200, 1_700_000_200))
        self.ok(run([self.src, self.dst, "--block-mb", "1"], env=self.env()))
        self.assertFalse(os.path.exists(mp))
        self.assertEqual(rd(os.path.join(self.dst, "vm.img")), rd(big))
        import test_CopyResume_remote as tr
        root = os.path.join(self.dir, "srv")
        os.makedirs(root)
        blocks = os.path.join(root, "d", m.MANIFEST_DIR, "blocks")
        with tr.MiniFTP(root) as s:
            self.ok(run([self.src, s.url("/d"), "--block-mb", "1"], env=self.env()))
            self.assertFalse(os.path.exists(blocks))
            os.utime(big, (1_700_000_300, 1_700_000_300))
            self.ok(run([self.src, s.url("/d"), "--block-mb", "1", "--sync"],
                        env=self.env()))
            self.assertEqual(len(os.listdir(blocks)), 1)

    def test_journal_with_unavailable_hash_resumes(self):
        data, dst = self._half_copied("v.bin", "otra-huella")
        r = self.ok(run([self.src, self.dst, "--block-mb", "1"], env=self.env()))
        self.assertIn("reanudando: 1 de 4 bloques", r.stdout)
        self.assertEqual(rd(dst), data)

    def _manifest(self):
        d = os.path.join(self.dst, m.MANIFEST_DIR, "blocks")
        files = [f for f in os.listdir(d) if f.endswith(".json")]
        self.assertEqual(len(files), 1, files)
        return os.path.join(d, files[0])

    def test_delta_with_manifest_of_the_other_hash(self):
        other = self.other()
        if other is None:
            self.skipTest("solo hay un algoritmo de huella (falta 'blake3')")
        big = wr(os.path.join(self.src, "vm.img"), os.urandom(6 * MB))
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"], env=self.env(other)))
        with open(self._manifest(), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["hash"], other)
        with open(big, "r+b") as f:
            f.seek(2 * MB + 10)
            f.write(b"X" * 100)
        r = self.ok(run([self.src, self.dst, "--sync", "--block-mb", "1"], env=self.env()))
        self.assertIn("huellas de bloques del destino validas", r.stdout)
        self.assertIn("reutilizados", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "vm.img")), rd(big))
        with open(self._manifest(), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["hash"], other)   # sigue con el suyo

    def test_manifest_with_unavailable_hash_is_ignored(self):
        big = wr(os.path.join(self.src, "vm.img"), os.urandom(6 * MB))
        self.ok(run([self.src, self.dst, "--block-mb", "1", "--sync"], env=self.env()))
        mp = self._manifest()
        with open(mp, encoding="utf-8") as f:
            man = json.load(f)
        man["hash"] = "otra-huella"
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(man, f)
        with open(big, "r+b") as f:
            f.seek(4 * MB + 3)
            f.write(b"Y" * 50)
        r = self.ok(run([self.src, self.dst, "--sync", "--block-mb", "1"], env=self.env()))
        self.assertNotIn("huellas de bloques del destino validas", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "vm.img")), rd(big))

    def test_ftp_delta_uses_saved_hashes_of_either_algorithm(self):
        import test_CopyResume_remote as tr
        root = os.path.join(self.dir, "srv")
        os.makedirs(root)
        names = list(m.BLOCK_HASHES)
        for k, first in enumerate(names):
            for then in names:
                with self.subTest(subida=first, delta=then):
                    big = wr(os.path.join(self.src, "vm.img"), os.urandom(4 * MB + 9),
                             mtime=1_700_000_000 + k)
                    with tr.MiniFTP(root) as s:
                        url = s.url("/d")
                        self.ok(run([self.src, url, "--sync", "--block-mb", "1"],
                                    env=self.env(first)))
                        with open(big, "r+b") as f:
                            f.seek(MB + 5)
                            f.write(os.urandom(64))
                        os.utime(big, (1_800_000_000, 1_800_000_000))
                        r = self.ok(run([self.src, url, "--sync", "--delta",
                                         "--block-mb", "1"], env=self.env(then)))
                    self.assertIn("se lee solo el origen", r.stdout)
                    self.assertEqual(rd(os.path.join(root, "d", "vm.img")), rd(big))


# ================================================== archivo pequeno nuevo: con su nombre
class TestNewSmallFileInPlace(Base):
    """Un archivo pequeno que el escaneo vio que NO existe se escribe con su
    nombre (sin .cpypart ni renombrado); si la copia falla, se borra. Uno que
    ya existe se sustituye siempre por .cpypart y renombrado atomico.
    (Prueba el motor propio: en Windows la copia del sistema se desactiva
    aqui; tiene sus propias pruebas en TestNativeSmallCopy.)"""

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(m._NATIVE, {"on": False})
        p.start()
        self.addCleanup(p.stop)

    def _args(self, *extra):
        return m.build_parser().parse_args([self.src, self.dst] + list(extra))

    def _spy(self):
        seen = {"open": [], "replace": []}
        real_open, real_replace = m.LOCAL.open, m.LOCAL.replace

        def op(path, mode="rb"):
            seen["open"].append((path, mode))
            return real_open(path, mode)

        def rp(a, b):
            seen["replace"].append((a, b))
            return real_replace(a, b)
        return seen, op, rp

    def _changing_stat(self, src):
        """El origen 'cambia' (otra fecha) a partir de la segunda consulta."""
        real = m.LOCAL.stat
        calls = {"n": 0}

        def st(p):
            r = real(p)
            if os.path.abspath(p) == os.path.abspath(src):
                calls["n"] += 1
                if calls["n"] >= 2:
                    return m.FStat(r.st_size, r.st_mtime_ns + 10**9)
            return r
        return st

    def test_new_small_file_written_with_its_name(self):
        data = os.urandom(5000)
        src = wr(os.path.join(self.src, "a.txt"), data, mtime=1_700_000_000)
        dst = os.path.join(self.dst, "a.txt")
        seen, op, rp = self._spy()
        with mock.patch.object(m.LOCAL, "open", op), mock.patch.object(m.LOCAL, "replace", rp):
            m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=True)
        self.assertEqual(rd(dst), data)
        self.assertEqual(os.stat(dst).st_mtime_ns, os.stat(src).st_mtime_ns)
        self.assertEqual(seen["replace"], [])
        self.assertFalse([p for p, _m in seen["open"] if p.endswith(m.PART)])
        self.assertEqual(os.listdir(self.dst), ["a.txt"])

    def test_failed_new_file_is_removed(self):
        src = wr(os.path.join(self.src, "a.txt"), os.urandom(5000))
        dst = os.path.join(self.dst, "a.txt")
        with mock.patch.object(m.LOCAL, "stat", self._changing_stat(src)):
            with self.assertRaises(m.SourceChanged):
                m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=True)
        self.assertEqual(os.listdir(self.dst), [])

    def test_existing_file_is_replaced_atomically(self):
        data = os.urandom(5000)
        src = wr(os.path.join(self.src, "a.txt"), data)
        dst = wr(os.path.join(self.dst, "a.txt"), b"version anterior")
        # si falla, el anterior sigue intacto
        with mock.patch.object(m.LOCAL, "stat", self._changing_stat(src)):
            with self.assertRaises(m.SourceChanged):
                m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=False)
        self.assertEqual(rd(dst), b"version anterior")
        m.remove_leftovers(dst, m.LOCAL)
        seen, op, rp = self._spy()
        with mock.patch.object(m.LOCAL, "open", op), mock.patch.object(m.LOCAL, "replace", rp):
            m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=False)
        self.assertEqual(seen["replace"], [(dst + m.PART, dst)])
        self.assertEqual(rd(dst), data)

    def test_scan_missed_an_existing_file_goes_the_safe_way(self):
        """El escaneo dijo que no existe, pero hay uno con ese nombre (p. ej.
        'Foto.jpg' para 'foto.jpg' en un sistema que no distingue mayusculas,
        u otra forma Unicode): nunca se escribe encima; parcial y renombrado,
        y si la copia falla el anterior sigue intacto."""
        data = os.urandom(5000)
        src = wr(os.path.join(self.src, "a.txt"), data)
        dst = wr(os.path.join(self.dst, "a.txt"), b"version anterior")
        with mock.patch.object(m.LOCAL, "stat", self._changing_stat(src)):
            with self.assertRaises(m.SourceChanged):
                m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=True)
        self.assertEqual(rd(dst), b"version anterior")
        m.remove_leftovers(dst, m.LOCAL)
        seen, op, rp = self._spy()
        with mock.patch.object(m.LOCAL, "open", op), mock.patch.object(m.LOCAL, "replace", rp):
            m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=True)
        self.assertEqual(seen["replace"], [(dst + m.PART, dst)])
        self.assertEqual(rd(dst), data)

    def test_update_mode_keeps_the_partial_and_rename(self):
        src = wr(os.path.join(self.src, "a.txt"), os.urandom(5000))
        dst = os.path.join(self.dst, "a.txt")
        seen, op, rp = self._spy()
        with mock.patch.object(m.LOCAL, "open", op), mock.patch.object(m.LOCAL, "replace", rp):
            m.copy_file(src, dst, "a.txt", self._args("--update"), fresh=True, new=True)
        self.assertEqual(seen["replace"], [(dst + m.PART, dst)])
        self.assertEqual(rd(dst), rd(src))

    def test_folder_copy_new_small_files_and_second_run(self):
        for i in range(30):
            wr(os.path.join(self.src, f"d{i % 3}", f"f{i}.txt"), os.urandom(100 + i))
        r = self.ok(run([self.src, self.dst]))
        self.assertIn("30 copiados", r.stdout)
        for dp, _ds, fs in os.walk(self.dst):
            self.assertFalse([f for f in fs if f.endswith(m.PART)], dp)
        r = self.ok(run([self.src, self.dst]))
        self.assertIn("30 ya estaban al dia", r.stdout)



class SmallBase(Base):
    """Comun a las pruebas del camino corto de los archivos pequenos."""

    def setUp(self):
        super().setUp()
        self.assertTrue(m._NATIVE["on"], "el camino corto deberia estar activo")
        m._NATIVE_NOBUF_BROKEN.clear()
        # (con COPYRESUME_DIRECT_IO=force todo va por el motor)
        direct = mock.patch.object(m, "DIRECT_IO", "auto")
        direct.start()
        self.addCleanup(direct.stop)

    def _args(self, *extra):
        # (--threads lo fija el plan en main; aqui se llama al motor directamente)
        return m.build_parser().parse_args([self.src, self.dst, "--threads", "2"]
                                           + list(extra))

    def _engine_spy(self):
        calls = []
        real = m.LOCAL.open

        def op(path, mode="rb"):
            calls.append((path, mode))
            return real(path, mode)
        return calls, op


class TestSmallCopy(SmallBase):
    """Un archivo pequeno entre carpetas del sistema va por el camino corto
    (en Windows, CopyFileExW) con las mismas garantias que el motor."""

    def test_new_file_content_date_and_no_partial(self):
        data = os.urandom(70_000)
        src = wr(os.path.join(self.src, "a.bin"), data, mtime=1_600_000_000)
        dst = os.path.join(self.dst, "a.bin")
        calls, op = self._engine_spy()
        with mock.patch.object(m.LOCAL, "open", op):
            r = m.copy_file(src, dst, "a.bin", self._args(), fresh=True, new=True)
        self.assertEqual(calls, [])                 # no paso por el motor
        self.assertEqual(r, {"written": 70_000, "reused": 0})
        self.assertEqual(rd(dst), data)
        self.assertEqual(os.stat(dst).st_mtime_ns, os.stat(src).st_mtime_ns)
        self.assertEqual(os.listdir(self.dst), ["a.bin"])

    def test_existing_file_goes_through_partial_and_rename(self):
        data = os.urandom(5000)
        src = wr(os.path.join(self.src, "a.txt"), data)
        dst = wr(os.path.join(self.dst, "a.txt"), b"anterior")
        seen = []
        real = m.LOCAL.replace

        def rp(a, b):
            seen.append((a, b))
            return real(a, b)
        with mock.patch.object(m.LOCAL, "replace", rp):
            m.copy_file(src, dst, "a.txt", self._args(), fresh=True, new=False)
        self.assertEqual(seen, [(dst + m.PART, dst)])
        self.assertEqual(rd(dst), data)
        self.assertEqual(os.listdir(self.dst), ["a.txt"])

    def test_scan_missed_existing_file_uses_the_engine_safely(self):
        """Exclusiva: si ya hay uno que el escaneo no vio, no se toca y el
        motor sigue por parcial y renombrado."""
        data = os.urandom(5000)
        src = wr(os.path.join(self.src, "a.txt"), data)
        dst = wr(os.path.join(self.dst, "A.TXT" if os.name == "nt" else "a.txt"), b"anterior")
        m.copy_file(src, os.path.join(self.dst, "a.txt"), "a.txt", self._args(),
                    fresh=True, new=True)
        self.assertEqual(rd(dst), data)
        self.assertEqual(len(os.listdir(self.dst)), 1)

    def _change_source_during_copy(self, src, change):
        """El camino corto copia y, justo despues, otro programa cambia el
        origen."""
        real = m._small_copy

        def copy(*a):
            done = real(*a)
            change(src)
            return done
        return mock.patch.object(m, "_small_copy", copy)

    def test_source_changed_removes_what_was_copied(self):
        def date(p):
            st = os.stat(p)
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))

        def grow(p):
            with open(p, "ab") as f:
                f.write(b"mas")
        for new in (True, False):
            for change, err in ((date, m.SourceChanged), (grow, m.SourceChanged),
                                (os.remove, m.SourceGone)):
                with self.subTest(new=new, change=change.__name__):
                    src = wr(os.path.join(self.src, "a.txt"), os.urandom(5000))
                    with self._change_source_during_copy(src, change):
                        with self.assertRaises(err):
                            m.copy_file(src, os.path.join(self.dst, "a.txt"), "a.txt",
                                        self._args(), fresh=True, new=new)
                    self.assertEqual(os.listdir(self.dst), [])

    def test_old_and_new_dates_are_not_taken_as_changes(self):
        """La segunda mirada al origen (sin abrirlo) da la misma fecha que el
        escaneo, tambien antes de 1970 y con fracciones de segundo."""
        for i, mt in enumerate((-631_152_000_123_456_700, 1_700_000_000_987_654_300,
                                4_102_444_800_000_000_100)):
            with self.subTest(mtime_ns=mt):
                src = wr(os.path.join(self.src, f"f{i}.txt"), b"x" * (i + 1))
                st = os.stat(src)
                os.utime(src, ns=(st.st_atime_ns, mt))
                st = os.stat(src)
                dst = os.path.join(self.dst, f"f{i}.txt")
                self.assertTrue(m._native_small(src, dst, True, st.st_size,
                                                st.st_mtime_ns, m.LOCAL, m.LOCAL))
                self.assertEqual(os.stat(dst).st_mtime_ns, st.st_mtime_ns)

    def test_linked_source_file_is_followed(self):
        """Un origen que es un enlace a un archivo: se copia su contenido y la
        segunda mirada sigue el enlace (no confunde el enlace con un cambio)."""
        real = wr(os.path.join(self.src, "real.txt"), b"contenido real")
        link = os.path.join(self.src, "enlace.txt")
        try:
            os.symlink(real, link)
        except OSError as e:
            self.skipTest(f"sin permiso para crear enlaces: {e}")
        st = os.stat(link)
        dst = os.path.join(self.dst, "enlace.txt")
        self.assertTrue(m._native_small(link, dst, True, st.st_size, st.st_mtime_ns,
                                        m.LOCAL, m.LOCAL))
        self.assertEqual(rd(dst), b"contenido real")
        self.assertFalse(os.path.islink(dst))

    def test_not_used_with_verification_or_bandwidth_limit(self):
        src = wr(os.path.join(self.src, "a.txt"), os.urandom(3000))
        for extra in (("--verify-sha256",), ("--verify-final",)):
            with self.subTest(extra=extra):
                shutil.rmtree(self.dst)
                os.makedirs(self.dst)
                calls, op = self._engine_spy()
                with mock.patch.object(m.LOCAL, "open", op):
                    m.copy_file(src, os.path.join(self.dst, "a.txt"), "a.txt",
                                self._args(*extra), fresh=True, new=True)
                self.assertTrue(calls)              # paso por el motor
                self.assertEqual(rd(os.path.join(self.dst, "a.txt")), rd(src))
        with mock.patch.object(m, "RATE", object()):
            self.assertFalse(m._native_small_ok(m.LOCAL, m.LOCAL, self._args()))

    def test_folder_copy_and_second_run(self):
        for i in range(40):
            wr(os.path.join(self.src, f"d{i % 4}", f"f{i}.txt"), os.urandom(200 + i),
               mtime=1_650_000_000 + i)
        r = self.ok(run([self.src, self.dst]))
        self.assertIn("40 copiados", r.stdout)
        for i in range(40):
            a = os.path.join(self.src, f"d{i % 4}", f"f{i}.txt")
            b = os.path.join(self.dst, f"d{i % 4}", f"f{i}.txt")
            self.assertEqual(rd(a), rd(b))
            self.assertEqual(os.stat(a).st_mtime_ns, os.stat(b).st_mtime_ns)
        r = self.ok(run([self.src, self.dst]))
        self.assertIn("40 ya estaban al dia", r.stdout)

    @unittest.skipIf(os.name == "nt", "en Windows copia el sistema")
    def test_shorter_source_or_write_error_leaves_nothing(self):
        src = wr(os.path.join(self.src, "a.txt"), os.urandom(5000))
        dst = os.path.join(self.dst, "a.txt")
        with self.assertRaises(m.SourceChanged):    # ahora mide menos
            m._small_copy(src, dst, True, 5001, m.LOCAL, m.LOCAL)
        self.assertEqual(os.listdir(self.dst), [])
        with mock.patch.object(m.os, "write", side_effect=OSError(28, "lleno")):
            with self.assertRaises(OSError):
                m._small_copy(src, dst, True, 5000, m.LOCAL, m.LOCAL)
        self.assertEqual(os.listdir(self.dst), [])
        wr(dst, b"anterior")                        # en exclusiva: no se toca
        self.assertFalse(m._small_copy(src, dst, True, 5000, m.LOCAL, m.LOCAL))
        self.assertEqual(rd(dst), b"anterior")

    @unittest.skipIf(os.name == "nt", "en Windows copia el sistema")
    def test_short_writes_and_several_chunks(self):
        data = os.urandom(10_000)
        src = wr(os.path.join(self.src, "a.bin"), data)
        dst = os.path.join(self.dst, "a.bin")
        real = os.write
        with mock.patch.object(m, "SMALL_CHUNK", 3000), \
                mock.patch.object(m.os, "write", lambda fd, b: real(fd, b[:700])):
            self.assertTrue(m._small_copy(src, dst, True, 10_000, m.LOCAL, m.LOCAL))
        self.assertEqual(rd(dst), data)


@unittest.skipUnless(os.name == "nt", "CopyFileExW solo existe en Windows")
class TestNativeSmallCopy(SmallBase):
    """Lo propio de CopyFileExW: cache, atributos, bloqueos y red."""

    def test_readonly_hidden_attributes_are_not_copied(self):
        import stat as st
        src = wr(os.path.join(self.src, "ro.txt"), b"solo lectura")
        subprocess.run(["attrib", "+R", "+H", src], check=True, capture_output=True)
        try:
            dst = os.path.join(self.dst, "ro.txt")
            m.copy_file(src, dst, "ro.txt", self._args(), fresh=True, new=True)
            a = os.stat(dst).st_file_attributes
            self.assertFalse(a & (st.FILE_ATTRIBUTE_READONLY | st.FILE_ATTRIBUTE_HIDDEN), a)
            self.assertEqual(rd(dst), b"solo lectura")
        finally:
            subprocess.run(["attrib", "-R", "-H", src], capture_output=True)

    def _flags_spy(self, fail_nobuf=None):
        """Anota las opciones de cada CopyFileExW; con fail_nobuf, la copia sin
        cache falla con ese error del sistema (volumen que no la admite)."""
        ct, wt, k, fad = m._native_api()
        seen = []

        class K:
            def __getattr__(self, name):
                return getattr(k, name)

            def CopyFileExW(self, s, d, a, b, c, flags):
                seen.append(flags)
                if fail_nobuf and flags & m._COPY_NO_BUFFERING:
                    ct.set_last_error(fail_nobuf)
                    return 0
                return k.CopyFileExW(s, d, a, b, c, flags)
        return seen, mock.patch.dict(m._NATIVE, {"api": (ct, wt, K(), fad)})

    def _copy_sizes(self, *sizes):
        out = []
        for i, n in enumerate(sizes):
            data = os.urandom(n)
            src = wr(os.path.join(self.src, f"s{i}.bin"), data, mtime=1_600_000_000 + i)
            dst = os.path.join(self.dst, f"s{i}.bin")
            r = m.copy_file(src, dst, f"s{i}.bin", self._args(), fresh=True, new=True)
            self.assertEqual(r, {"written": n, "reused": 0})
            self.assertEqual(rd(dst), data)
            self.assertEqual(os.stat(dst).st_mtime_ns, os.stat(src).st_mtime_ns)
            out.append(dst)
        return out

    def test_bigger_files_are_copied_without_the_cache(self):
        """Desde NATIVE_NOBUF_MIN, sin la cache; los muy
        pequenos, con ella. Tambien tamanos que no son multiplo del sector."""
        lim = m.NATIVE_NOBUF_MIN
        seen, patch = self._flags_spy()
        with patch, mock.patch.object(m, "_CACHE_RACE", m._CacheRace()):
            self._copy_sizes(lim - 1, lim, lim + 4097, 1)
        nob = [bool(f & m._COPY_NO_BUFFERING) for f in seen]
        self.assertEqual(nob, [False, True, True, False])

    def test_medium_local_files_go_with_or_without_the_cache_as_is_faster(self):
        """De NATIVE_RACE_MIN a NATIVE_NOBUF_MIN se prueban las dos formas y
        cada copia anota lo que tardo; los de fuera de ese tramo, no."""
        low = m.NATIVE_RACE_MIN
        race = m._CacheRace()
        seen, patch = self._flags_spy()
        with patch, mock.patch.object(m, "_CACHE_RACE", race):
            self._copy_sizes(1000, low - 1, low, low + 10, m.NATIVE_NOBUF_MIN)
        nob = [bool(f & m._COPY_NO_BUFFERING) for f in seen]
        self.assertEqual(nob, [False, False, False, True, True])
        self.assertNotIn(None, race.rate)

    def test_cache_race_uses_the_faster_and_now_and_then_the_other(self):
        r, mb = m._CacheRace(), 1 << 20
        self.assertFalse(r.pick())                  # primero con la cache
        r.note(False, 0.010, mb)
        self.assertTrue(r.pick())                   # despues sin ella
        r.note(True, 0.005, mb)
        picks = [r.pick() for _ in range(8 + 16 + 32 + 64 + 64)]
        self.assertEqual([i + 1 for i, nobuf in enumerate(picks) if not nobuf],
                         [8, 24, 56, 120, 184])     # la otra, cada vez menos
        for _ in range(8):                          # sin ella se atasca
            r.note(True, 0.050, mb)
        self.assertEqual([r.pick() for _ in range(8)], [False] * 7 + [True])

    def test_buffered_io_option_keeps_the_cache(self):
        seen, patch = self._flags_spy()
        with patch, mock.patch.object(m, "DIRECT_IO", "off"):
            self._copy_sizes(m.NATIVE_NOBUF_MIN + 10)
        self.assertFalse(seen[0] & m._COPY_NO_BUFFERING)

    def test_volume_without_unbuffered_copy_uses_the_cache_from_then_on(self):
        lim = m.NATIVE_NOBUF_MIN
        seen, patch = self._flags_spy(fail_nobuf=87)
        try:
            with patch:
                self._copy_sizes(lim + 10, lim + 20)
            self.assertTrue(m._NATIVE_NOBUF_BROKEN.is_set())
            nob = [bool(f & m._COPY_NO_BUFFERING) for f in seen]
            self.assertEqual(nob, [True, False, False])   # reintento y ya siempre
            self.assertEqual(sorted(os.listdir(self.dst)), ["s0.bin", "s1.bin"])
        finally:
            m._NATIVE_NOBUF_BROKEN.clear()

    def test_other_errors_of_the_unbuffered_copy_are_not_hidden(self):
        """Un error que no es 'no se admite' (disco lleno, acceso...) sigue
        siendo un error: no se repite con la cache ni se apaga la opcion."""
        seen, patch = self._flags_spy(fail_nobuf=112)
        src = wr(os.path.join(self.src, "a.bin"), os.urandom(m.NATIVE_NOBUF_MIN))
        with patch, self.assertRaises(OSError) as cm:
            m._native_small(src, os.path.join(self.dst, "a.bin"), True,
                            os.path.getsize(src), os.stat(src).st_mtime_ns,
                            m.LOCAL, m.LOCAL)
        self.assertEqual(cm.exception.winerror, 112)
        self.assertEqual(len(seen), 1)
        self.assertFalse(m._NATIVE_NOBUF_BROKEN.is_set())
        self.assertEqual(os.listdir(self.dst), [])

    def test_locked_source_reports_in_use(self):
        import ctypes
        from ctypes import wintypes as wt
        src = wr(os.path.join(self.src, "a.txt"), b"bloqueado")
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = wt.HANDLE
        k.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                                  wt.DWORD, wt.DWORD, wt.HANDLE]
        h = k.CreateFileW(src, 0x80000000, 0, None, 3, 0x80, None)   # sin compartir
        self.assertNotEqual(h, wt.HANDLE(-1).value)
        try:
            with self.assertRaises(OSError) as cm:
                m.copy_file(src, os.path.join(self.dst, "a.txt"), "a.txt",
                            self._args(), fresh=True, new=True)
            self.assertTrue(m.is_locked_error(cm.exception, src), cm.exception)
        finally:
            k.CloseHandle(h)
        self.assertEqual(os.listdir(self.dst), [])

    def test_towards_network_always_without_the_cache(self):
        """Hacia una ruta de red de Windows tambien va por la copia del
        sistema (una sola apertura del destino) y siempre sin la cache,
        tambien los muy pequenos."""
        seen, patch = self._flags_spy()
        calls, op = self._engine_spy()
        with patch, mock.patch.object(m.LOCAL, "open", op), \
                mock.patch.object(m.LOCAL, "is_network", lambda p: True):
            self.assertTrue(m._native_small_ok(m.LOCAL, m.LOCAL, self._args()))
            self._copy_sizes(1, 3000)
        self.assertEqual(calls, [])                 # no paso por el motor
        self.assertEqual([bool(f & m._COPY_NO_BUFFERING) for f in seen], [True, True])

    def test_from_network_with_the_cache(self):
        """Desde una ruta de red, con la cache (lee por delante; sin ella iba
        mas lento), salvo si el destino tambien es de red."""
        lim = m.NATIVE_NOBUF_MIN
        src_dir = os.path.normcase(self.src)

        def is_net(p, want_dst):
            return os.path.normcase(p).startswith(src_dir) or want_dst
        for dst_net, want in ((False, [False, False]), (True, [True, True])):
            with self.subTest(dst_net=dst_net):
                shutil.rmtree(self.dst)
                os.makedirs(self.dst)
                seen, patch = self._flags_spy()
                with patch, mock.patch.object(m.LOCAL, "is_network",
                                              lambda p, d=dst_net: is_net(p, d)):
                    self._copy_sizes(lim + 10, 5)
                self.assertEqual([bool(f & m._COPY_NO_BUFFERING) for f in seen], want)

    def test_copy_to_a_real_network_share(self):
        r"""\\localhost\C$: nuevos, sustituir uno que ya existe y la segunda
        pasada, con contenido y fecha exactos y sin parciales."""
        unc = r"\\localhost\C$" + self.dst[2:]
        if not os.path.isdir(unc):
            self.skipTest(r"sin acceso a \\localhost\C$")
        self.assertTrue(m.LOCAL.is_network(unc))
        for i in range(30):
            wr(os.path.join(self.src, f"d{i % 3}", f"f{i}.bin"), os.urandom(100 + i * 997),
               mtime=1_650_000_000 + i)
        wr(os.path.join(self.dst, "d0", "f0.bin"), b"anterior")
        r = self.ok(run([self.src, unc, "--dst-smb-client", "windows"]))
        self.assertIn("30 copiados", r.stdout)
        for i in range(30):
            a = os.path.join(self.src, f"d{i % 3}", f"f{i}.bin")
            b = os.path.join(self.dst, f"d{i % 3}", f"f{i}.bin")
            self.assertEqual(rd(a), rd(b))
            self.assertEqual(os.stat(a).st_mtime_ns, os.stat(b).st_mtime_ns)
        self.assertEqual([n for _r, _d, ns in os.walk(self.dst) for n in ns
                          if n.endswith(m.PART)], [])
        r = self.ok(run([self.src, unc, "--dst-smb-client", "windows"]))
        self.assertIn("30 ya estaban al dia", r.stdout)


class TestDatesChangedByTheServer(Base):
    """Tras un corte de red, un NAS puede cambiar la fecha de un archivo ya
    terminado: se reconoce, se comprueba y se corrige sin copiarlo otra vez."""

    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(m, "REDATE_MIN", 2 * MB),
 \
                 mock.patch.object(m.LOCAL, "is_network", lambda p: True)):
            p.start()
            self.addCleanup(p.stop)
        self.data = os.urandom(5 * MB + 99)
        self.f = wr(os.path.join(self.src, "g.img"), self.data, mtime=1_600_000_000)
        self.out = os.path.join(self.dst, "g.img")
        self._copy()

    def _copy(self, *extra):
        code, self.log = run_here(self.src, self.dst, "--sync", "--block-mb", "1", *extra)
        self.assertEqual(code, 0, self.log)

    def _touched(self, secs):
        """El servidor cambio la fecha 'secs' segundos despues de terminar."""
        t = os.stat(m.manifest_path(m.LOCAL, self.dst, "g.img")).st_mtime + secs
        os.utime(self.out, (t, t))

    def _check(self, copied):
        self._copy()
        self.assertIn(f"{copied} copiados", self.log)
        self.assertEqual("fecha corregida" in self.log, not copied, self.log)
        self.assertEqual(rd(self.out), self.data)
        self.assertEqual(os.stat(self.out).st_mtime, 1_600_000_000)

    def test_date_is_fixed_without_copying(self):
        self._touched(7200)
        self._copy("--dry-run")
        self.assertIn("0 archivos por copiar", self.log)
        self.assertGreater(os.stat(self.out).st_mtime, 1_700_000_000)   # solo informa
        self._check(copied=0)

    def test_changed_much_later_is_copied(self):
        self._touched(5 * 3600)
        self._check(copied=1)

    def test_different_content_is_copied(self):
        for off in (0, MB - 10, 3 * MB, len(self.data) - 1):
            with self.subTest(off=off):
                with open(self.out, "r+b") as f:
                    f.seek(off)
                    f.write(bytes([self.data[off] ^ 1]) * (MB if off == 3 * MB else 1))
                self._touched(60)
                self._check(copied=1)

    def test_new_source_version_is_copied(self):
        self.data = os.urandom(len(self.data))
        wr(self.f, self.data, mtime=1_600_000_000)
        os.utime(self.f, (1_600_005_000, 1_600_005_000))
        self._touched(60)
        self._copy()
        self.assertEqual(rd(self.out), self.data)


class TestTotalCountsPartials(Base):
    """Lo copiado de un archivo a medias cuenta en el TOTAL desde el principio
    (antes, cuando le llegaba el turno) y el plan dice que hay de cada uno."""

    def test_waiting_partial_is_counted_from_the_start(self):
        bs, jobs = MB, {}
        for name in ("a.bin", "b.bin", "c.bin"):
            jobs[name] = os.urandom(4 * MB)
            wr(os.path.join(self.src, name), jobs[name], mtime=1_600_000_000)
        dst = os.path.join(self.dst, "b.bin")
        wr(dst + m.PART, jobs["b.bin"][:3 * bs])
        st = os.stat(os.path.join(self.src, "b.bin"))
        m.state_create(dst, st.st_size, st.st_mtime_ns, bs)
        m.state_append(dst, "".join(m.journal_line(i, m.NO_HASH) for i in range(3)))
        wr(os.path.join(self.dst, "c.bin"), b"otro", mtime=1_500_000_000)
        seen, real = [], m.copy_file

        def spy(*a, **kw):
            seen.append(m.PROGRESS.done)
            return real(*a, **kw)
        with mock.patch.object(m, "copy_file", spy):
            code, out = run_here(self.src, self.dst, "--block-mb", "1")
        self.assertEqual(code, 0, out)
        self.assertEqual(seen[0], 3 * bs)           # a.bin empieza; b.bin ya cuenta
        self.assertEqual((m.PROGRESS.done, m.PROGRESS.moved), (12 * bs, 9 * bs))
        self.assertIn("b.bin: a medias, 3.0 MB de 4.0 MB ya copiados", out)
        self.assertIn("c.bin: ya hay uno distinto en el destino (4 B", out)
        for name, data in jobs.items():
            self.assertEqual(rd(os.path.join(self.dst, name)), data)


class TestOrderedBlocks(Base):
    """Disco local, en los tres sistemas: aunque haya muchos hilos, los bloques
    se leen y se escriben uno detras de otro (salvo hacia un montaje de red)."""

    def _offsets(self):
        data = os.urandom(12 * MB + 777)
        src = wr(os.path.join(self.src, "g.bin"), data)
        dst = os.path.join(self.dst, "g.bin")
        real, seen = m.LOCAL.open, []

        class Spy:
            def __init__(self, f, log):
                self.f, self.log = f, log

            def __getattr__(self, name):
                return getattr(self.f, name)

            def __enter__(self):
                return self.f

            def __exit__(self, *a):
                self.f.close()

            def seek(self, off, *a):
                self.log.append(off)
                return self.f.seek(off, *a)

        def op(path, mode="rb"):
            f = real(path, mode)
            return Spy(f, seen) if path == dst + m.PART and mode == "r+b" else f
        args = m.build_parser().parse_args([self.src, self.dst, "--threads", "8",
                                            "--block-mb", "1"])
        with mock.patch.object(m.LOCAL, "open", op), \
                mock.patch.object(m, "DIRECT_IO", "off"):
            m.copy_file(src, dst, "g.bin", args, fresh=True, new=True)
        self.assertEqual(rd(dst), data)
        return seen

    def test_local_disk_is_written_in_order(self):
        self.assertEqual(self._offsets(), [i * MB for i in range(13)])

    def test_network_folder_gets_every_block_once(self):
        with mock.patch.object(m.LOCAL, "is_network", lambda p: True):
            self.assertEqual(sorted(self._offsets()), [i * MB for i in range(13)])


@unittest.skipUnless(os.name == "nt", "lectura sin cache de Windows")
class TestDirectRead(Base):
    """Archivos grandes de disco local: el origen se lee sin la cache de
    Windows, con el mismo resultado."""

    def _args(self, *extra):
        return m.build_parser().parse_args([self.src, self.dst, "--threads", "2",
                                            "--block-mb", "1"] + list(extra))

    def test_reader_reads_exact_bytes_and_stops_at_the_end(self):
        import mmap
        data = os.urandom(3 * MB + 1234)
        src = wr(os.path.join(self.src, "a.bin"), data)
        r = m._DirectReader(src, 1 << 20)
        try:
            buf = mmap.mmap(-1, 2 * MB)
            for off, n in ((0, 2 * MB), (MB, MB + 5), (2 * MB, 2 * MB)):
                got = r.readinto_at(off, memoryview(buf), n)
                want = data[off:off + n]
                self.assertEqual(got, len(want))
                self.assertEqual(bytes(buf[:got]), want)
            with self.assertRaises(OSError):
                r.readinto_at(100, memoryview(buf), 10)          # sin alinear
        finally:
            r.close()

    def test_reader_with_several_requests_in_flight(self):
        """Varias lecturas en camino a la vez: los mismos bytes, el final del
        archivo a mitad de las peticiones y nada mas alla de el."""
        import mmap
        data = os.urandom(3 * MB + 1234)
        src = wr(os.path.join(self.src, "a.bin"), data)
        r = m._DirectReader(src, 256 * 1024, 8)
        try:
            buf = mmap.mmap(-1, 4 * MB)
            for off, n in ((0, 3 * MB + 1234), (MB, 2 * MB + 1234), (2 * MB, 2 * MB),
                           (4 * MB, MB)):
                got = r.readinto_at(off, memoryview(buf), n)
                want = data[off:off + n]
                self.assertEqual(got, len(want))
                self.assertEqual(bytes(buf[:got]), want)
        finally:
            r.close()

    def test_writer_with_several_requests_in_flight(self):
        import mmap
        path = wr(os.path.join(self.dst, "w.bin"), b"")
        data = os.urandom(2 * MB)
        buf = mmap.mmap(-1, 2 * MB)
        buf[:] = data
        seen = []
        w = m._DirectWriter(path, 256 * 1024, 8)
        try:
            w.write_at(0, memoryview(buf), 0, 2 * MB, None, seen.append)
            w.write_at(2 * MB, data, 0, MB)        # bytes: por su propio bufer
        finally:
            w.close()
        self.assertEqual(seen, [256 * 1024] * 8)
        self.assertEqual(rd(path), data + data[:MB])

    def test_writer_stopped_leaves_no_request_in_flight(self):
        """Al parar no se lanza nada mas y se espera a lo que ya iba en
        camino (su bufer sigue en uso hasta que termina)."""
        import mmap
        path = wr(os.path.join(self.dst, "w.bin"), b"")
        buf = mmap.mmap(-1, 2 * MB)
        stop = threading.Event()
        seen = []

        def done(n):
            seen.append(n)
            stop.set()                             # parar tras el primer trozo
        w = m._DirectWriter(path, 256 * 1024, 2)
        try:
            w.write_at(0, memoryview(buf), 0, 256 * 1024, stop, done)
            with self.assertRaises(m.Interrupted):
                w.write_at(256 * 1024, memoryview(buf), 0, 2 * MB, stop, done)
        finally:
            w.close()
        self.assertEqual(seen, [256 * 1024])
        self.assertEqual(os.path.getsize(path), 256 * 1024)

    def _spy_reader(self):
        made = []
        real = m._DirectReader

        class Spy(real):
            def __init__(self, *a, **k):
                made.append(a[0])
                super().__init__(*a, **k)
        return made, mock.patch.object(m, "_DirectReader", Spy)

    def test_big_file_copied_through_direct_reads(self):
        data = os.urandom(5 * MB + 777)
        src = wr(os.path.join(self.src, "g.bin"), data, mtime=1_600_000_000)
        dst = os.path.join(self.dst, "g.bin")
        made, spy = self._spy_reader()
        with spy:
            m.copy_file(src, dst, "g.bin", self._args(), fresh=True, new=True)
        self.assertTrue(made)
        self.assertEqual(rd(dst), data)
        self.assertEqual(os.stat(dst).st_mtime_ns, os.stat(src).st_mtime_ns)

    def test_buffered_io_option_reads_with_the_cache(self):
        src = wr(os.path.join(self.src, "g.bin"), os.urandom(3 * MB))
        made, spy = self._spy_reader()
        with spy, mock.patch.object(m, "DIRECT_IO", "off"):
            m.copy_file(src, os.path.join(self.dst, "g.bin"), "g.bin", self._args(),
                        fresh=True, new=True)
        self.assertEqual(made, [])
        self.assertEqual(rd(os.path.join(self.dst, "g.bin")), rd(src))

    def test_source_without_direct_reads_falls_back_to_the_cache(self):
        data = os.urandom(3 * MB + 5)
        src = wr(os.path.join(self.src, "g.bin"), data)

        def refuse(*a, **k):
            raise OSError(22, "no admitido", None, 87)
        try:
            with mock.patch.object(m._DirectReader, "__init__", refuse):
                m.copy_file(src, os.path.join(self.dst, "g.bin"), "g.bin", self._args(),
                            fresh=True, new=True)
            self.assertTrue(m._DIRECT_READ_BROKEN.is_set())
        finally:
            m._DIRECT_READ_BROKEN.clear()
        self.assertEqual(rd(os.path.join(self.dst, "g.bin")), data)

    def test_source_shrinking_during_copy_is_detected(self):
        src = wr(os.path.join(self.src, "g.bin"), os.urandom(3 * MB))
        real = m._DirectReader.readinto_at

        def short(self, off, buf, n, stop=None):
            got = real(self, off, buf, n, stop)
            return got - 1 if off >= 2 * MB else got
        with mock.patch.object(m._DirectReader, "readinto_at", short):
            with self.assertRaises(m.SourceChanged):
                m.copy_file(src, os.path.join(self.dst, "g.bin"), "g.bin",
                            self._args(), fresh=True, new=True)


class TestBlake3Hint(unittest.TestCase):
    """Sin BLAKE3 (y con archivos grandes que copiar) el comando recomienda
    instalarla, una sola vez; con ella, nada."""

    def test_hint_once_when_missing_and_never_when_installed(self):
        out = []
        self.addCleanup(m._BLAKE3_HINTED.clear)
        with mock.patch.object(m, "_blake3", None), \
                mock.patch.object(m, "log", out.append), \
                mock.patch.dict(os.environ, {"COPYRESUME_HASH": ""}):
            m._BLAKE3_HINTED.clear()
            m.blake3_hint()
            m.blake3_hint()
        self.assertEqual(len(out), 1)
        self.assertIn("pip install blake3", out[0])
        out.clear()
        m._BLAKE3_HINTED.clear()
        with mock.patch.object(m, "_blake3", object()), \
                mock.patch.object(m, "log", out.append):
            m.blake3_hint()
        self.assertEqual(out, [])

    def test_version_says_which_hash(self):
        r = subprocess.run([sys.executable, SCRIPT, "--version"], capture_output=True,
                           text=True, timeout=60)
        self.assertIn("huellas de bloque:", r.stdout)


class TestQuickThreads(unittest.TestCase):
    """_Pool: como ThreadPoolExecutor, pero sus hilos arrancan sin esperar a
    que el sistema los ponga en marcha."""

    def test_results_errors_and_order(self):
        with m._Pool(3) as p:
            futs = [p.submit(lambda i=i: i * i) for i in range(20)]
            bad = p.submit(lambda: 1 / 0)
            self.assertEqual(list(p.map(lambda a, b: a + b, range(5), range(5))),
                             [0, 2, 4, 6, 8])
        self.assertEqual([f.result() for f in futs], [i * i for i in range(20)])
        with self.assertRaises(ZeroDivisionError):
            bad.result()

    def test_never_more_threads_than_asked(self):
        lock, now, peak = threading.Lock(), [0], [0]

        def job():
            with lock:
                now[0] += 1
                peak[0] = max(peak[0], now[0])
            time.sleep(0.02)
            with lock:
                now[0] -= 1
        with m._Pool(3) as p:
            for _ in range(30):
                p.submit(job)
        self.assertEqual(now[0], 0)
        self.assertLessEqual(peak[0], 3)
        self.assertGreaterEqual(peak[0], 2)          # de verdad en paralelo

    def test_shutdown_waits_or_cancels_what_is_queued(self):
        gate, started = threading.Event(), threading.Event()
        p = m._Pool(1)
        first = p.submit(lambda: (started.set(), gate.wait(5))[1])
        self.assertTrue(started.wait(5))
        rest = [p.submit(lambda: "hecho") for _ in range(5)]
        p.shutdown(wait=False, cancel_futures=True)
        for f in rest:
            with self.assertRaises(m.CancelledError):
                f.result(timeout=0)
        with self.assertRaises(RuntimeError):
            p.submit(lambda: None)
        gate.set()
        self.assertTrue(first.result(timeout=5))
        p.shutdown(wait=True)
        self.assertEqual(p._workers, 0)
        p2 = m._Pool(2)
        futs = [p2.submit(time.sleep, 0.01) for _ in range(8)]
        p2.shutdown(wait=True)                         # espera a toda la cola
        self.assertEqual([f.result(timeout=0) for f in futs], [None] * 8)

    def test_idle_threads_leave_and_come_back(self):
        p = m._Pool(2)
        p.IDLE_EXIT = 0.05
        self.assertEqual(p.submit(lambda: 1).result(timeout=5), 1)
        deadline = time.monotonic() + 5
        while p._workers and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(p._workers, 0)
        self.assertEqual(p.submit(lambda: 2).result(timeout=5), 2)
        p.shutdown()

    def test_finished_thread_is_seen_as_gone(self):
        """Las conexiones SMB de un hilo que termino se reaprovechan: hay que
        saber que termino aunque no tenga objeto Thread."""
        refs, same, done = [], [], threading.Event()

        def body():
            refs.append(m._thread_alive_ref())
            same.append(refs[0]() is m._thread_alive_ref()() is not None)
            done.set()
        m._thread.start_new_thread(body, ())
        self.assertTrue(done.wait(5))
        self.assertEqual(same, [True])                  # el mismo en el mismo hilo
        deadline = time.monotonic() + 5
        while refs[0]() is not None and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertIsNone(refs[0]())
        mine = m._thread_alive_ref()
        self.assertIsNotNone(mine())                    # el hilo actual sigue


# ============================== listar carpetas por adelantado en la red
class TestWalkAhead(Base):
    """En un recurso de red cada listado es un viaje de ida y vuelta: las
    siguientes carpetas se listan a la vez, con el mismo resultado."""

    def _tree(self):
        for a in range(4):
            for b in range(5):
                wr(os.path.join(self.src, f"a{a}", f"b{b}", "f.txt"), b"x")
                os.makedirs(os.path.join(self.src, f"a{a}", f"b{b}", "c"))
        wr(os.path.join(self.src, "raiz.txt"), b"y")

    def _walk(self, net, prune=(), fail=(), stop_after=None):
        real, seen = m.LOCAL.scandir, []

        def spy(p):
            seen.append((os.path.relpath(p, self.src), threading.get_ident()))
            if os.path.basename(p) in fail:
                raise PermissionError(13, "sin permiso", p)
            time.sleep(0.01)                  # como un viaje de ida y vuelta
            return real(p)
        errs, out = [], []
        with mock.patch.object(m, "is_network_path", lambda p: net), \
                mock.patch.object(m.LOCAL, "scandir", spy):
            for k, (dp, dirs, files, _o, meta) in enumerate(
                    m.fs_walk(m.LOCAL, self.src, onerror=lambda p, e: errs.append(p))):
                dirs[:] = [d for d in dirs if d not in prune]
                out.append((os.path.relpath(dp, self.src), list(dirs), files,
                            sorted(meta)))
                if stop_after is not None and k == stop_after:
                    break
        return out, seen, errs

    def test_same_walk_listing_several_folders_at_once(self):
        self._tree()
        seq, seen_seq, _ = self._walk(False)
        par, seen_par, _ = self._walk(True)
        self.assertEqual(par, seq)
        self.assertEqual(len({t for _p, t in seen_seq}), 1)
        self.assertGreater(len({t for _p, t in seen_par}), 1)
        self.assertEqual(sorted(p for p, _t in seen_par), sorted(p for p, _t in seen_seq))

    def test_pruned_folders_are_never_listed_and_errors_go_on(self):
        self._tree()
        par, seen, errs = self._walk(True, prune={"a1"}, fail={"b2"})
        listed = {p for p, _t in seen}
        self.assertFalse(any(p.startswith("a1") for p in listed))
        self.assertEqual(sorted(os.path.relpath(p, self.src) for p in errs),
                         [os.path.join(f"a{a}", "b2") for a in (0, 2, 3)])
        self.assertNotIn(os.path.join("a0", "b2", "c"), listed)
        self.assertEqual(par, self._walk(False, prune={"a1"}, fail={"b2"})[0])

    def test_stopping_early_leaves_no_threads_running(self):
        self._tree()
        before = threading.active_count()
        self._walk(True, stop_after=2)
        deadline = time.monotonic() + 5
        while threading.active_count() > before and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertLessEqual(threading.active_count(), before)


class TestWaitsForTheServer(Base):
    """Sin --max-retries ni --max-retry-min: si el servidor no responde se
    espera lo que haga falta; si responde, lo que falla es el archivo."""

    def _retry(self, down, ok_at):
        """down: intentos durante los que el servidor no responde."""
        tries = []

        def op():
            tries.append(1)
            if len(tries) < ok_at:
                raise ConnectionResetError("corte")
            return "ok"
        clock = iter(range(10**6))                # cada consulta, 1 s: sin esperas
        stop = mock.Mock(**{"is_set.return_value": False, "wait.return_value": False})
        with mock.patch.multiple(m, MAX_RETRIES=2, NET_DOWN=[lambda: len(tries) <= down],
                                 log=mock.Mock()), \
                mock.patch.object(m.time, "monotonic", lambda: next(clock)):
            try:
                return m.retry_io(op, stop, "prueba"), len(tries)
            except ConnectionResetError:
                return "abandona", len(tries)

    def test_waits_while_the_server_is_down(self):
        self.assertEqual(self._retry(down=200, ok_at=200), ("ok", 200))

    def test_the_count_starts_again_when_the_server_is_back(self):
        """La red vuelve justo despues de un fallo: no se abandona por ese."""
        self.assertEqual(self._retry(down=50, ok_at=52), ("ok", 52))

    def test_gives_up_on_the_file_if_the_server_answers(self):
        self.assertEqual(self._retry(down=0, ok_at=5), ("abandona", 3))

    def _args(self, **kw):
        return argparse.Namespace(**{"max_retries": None, "max_retry_min": None, **kw})

    def test_only_without_explicit_limits_and_only_network(self):
        with mock.patch.object(m, "NET_DOWN", []):
            m.watch_net(self._args(), m.LOCAL, self.src)
            with mock.patch.object(m, "is_network_path", lambda p: True):
                m.watch_net(self._args(max_retries=5), m.LOCAL, self.src)
                m.watch_net(self._args(max_retry_min=5.0), m.LOCAL, self.src)
                self.assertEqual(m.NET_DOWN, [])
                m.watch_net(self._args(), m.LOCAL, self.src)
            self.assertFalse(m.net_down())
            os.rename(self.src, self.src + "_fuera")       # unidad de red caida
            self.assertTrue(m.net_down())

    def test_a_drop_while_listing_folders_does_not_lose_them(self):
        for k in range(3):
            wr(os.path.join(self.src, f"d{k}", "f.txt"), b"x")
        real, state = m.LOCAL.scandir, {"down": 0}

        def flaky(p):
            if os.path.basename(p) == "d1" and state["down"] < 3:
                state["down"] += 1
                raise FileNotFoundError(errno.ENOENT, "sin red", p)
            return real(p)
        errs = []
        with mock.patch.object(m.LOCAL, "scandir", flaky), \
                mock.patch.multiple(m, NET_DOWN=[lambda: state["down"] < 3],
                                    log=mock.Mock()):
            got = [f for _d, _ds, fs, _o, _m in
                   m.fs_walk(m.LOCAL, self.src, onerror=lambda p, e: errs.append(p))
                   for f in fs]
        self.assertEqual((len(got), errs), (3, []))

    def test_a_folder_that_is_gone_is_reported_soon(self):
        os.makedirs(os.path.join(self.src, "d1"))
        real, calls = m.LOCAL.scandir, []

        def gone(p):
            if os.path.basename(p) == "d1":
                calls.append(p)
                raise FileNotFoundError(errno.ENOENT, "ya no esta", p)
            return real(p)
        errs = []
        with mock.patch.object(m.LOCAL, "scandir", gone), \
                mock.patch.multiple(m, NET_DOWN=[lambda: False], log=mock.Mock()):
            list(m.fs_walk(m.LOCAL, self.src, onerror=lambda p, e: errs.append(p)))
        self.assertEqual((len(calls), len(errs)), (2, 1))


class TestCutsDoNotCopyAgain(Base):
    """Un corte (de red, del equipo o del servidor) nunca hace empezar de cero
    ni dar por bueno lo que no lo es."""

    def _half(self, blocks=5, bs=MB, **extra):
        """(datos, destino) de un archivo de 8 MB con 'blocks' ya copiados."""
        data = os.urandom(8 * MB)
        src, dst = os.path.join(self.src, "v.bin"), os.path.join(self.dst, "v.bin")
        wr(src, data)
        wr(dst + m.PART, data[:blocks * bs])
        st, fp = os.stat(src), m.file_fingerprints(src, len(data))
        m.state_create(dst, st.st_size, st.st_mtime_ns, bs, fp[0], fp[1],
                       extra={"hash": m.NO_HASH, **extra})
        m.state_append(dst, "".join(m.journal_line(i, extra.get("hash", m.NO_HASH))
                                    for i in range(blocks)))
        return data, dst

    def test_another_block_size_resumes(self):
        data, dst = self._half()
        r = self.ok(run([self.src, self.dst, "--block-mb", "2"]))
        self.assertIn("a medias, 5.0 MB de 8.0 MB", r.stdout)
        self.assertIn("reanudando: 5 de 8 bloques", r.stdout)
        self.assertEqual(rd(dst), data)

    def test_missing_hash_library_resumes(self):
        data, dst = self._half(hash="futura")
        r = self.ok(run([self.src, self.dst, "--block-mb", "1", "--verify-all"]))
        self.assertIn("reanudando: 5 de 8 bloques", r.stdout)
        self.assertNotIn("no coincidian", r.stdout)
        self.assertEqual(rd(dst), data)

    def test_unreadable_journal_is_not_a_missing_one(self):
        _data, dst = self._half()
        with mock.patch.object(m.LOCAL, "open", side_effect=ConnectionResetError("corte")):
            with self.assertRaises(ConnectionResetError):
                m.state_load(dst, 8 * MB, 0, MB, 8)
        with mock.patch.object(m.LOCAL, "open", side_effect=FileNotFoundError(2, "x")), \
                mock.patch.object(m.LOCAL, "isdir", return_value=False):      # sin red
            with self.assertRaises(FileNotFoundError):
                m.state_load(dst, 8 * MB, 0, MB, 8)

    def test_rename_done_but_the_answer_was_lost(self):
        a, b = wr(os.path.join(self.dst, "a"), b"xyz"), os.path.join(self.dst, "b")
        st, real = os.stat(a), m.LOCAL.replace

        def lost(x, y):
            real(x, y)
            raise ConnectionResetError("corte")
        with mock.patch.object(m.LOCAL, "replace", lambda x, y: (
                lost if os.path.exists(x) else real)(x, y)), mock.patch.object(m, "log"):
            m.rename_sure(m.LOCAL, a, b, st.st_size, st.st_mtime_ns, threading.Event(), "x")
        self.assertEqual(rd(b), b"xyz")

    def test_blocks_the_server_lost_are_copied_again(self):
        """El NAS se reinicia sin haber guardado en disco lo ultimo escrito."""
        data = os.urandom(20 * MB)
        src, dst = wr(os.path.join(self.src, "n.bin"), data), os.path.join(self.dst, "n.bin")
        cut = []

        class NAS(m.LocalFS):
            remote, drops = True, 0

            def sync(self, f):
                if f.name.endswith(m.PART) and not cut:
                    cut.append(1)
                    with open(dst + m.PART, "r+b") as g:
                        g.write(bytes(6 * MB))
                    NAS.drops += 1
                    raise ConnectionResetError("corte")
                super().sync(f)
        args = m.build_parser().parse_args([self.src, self.dst, "--block-mb", "1",
                                            "--buffered-io", "--threads", "4"])
        with mock.patch.object(m, "log"):
            m.copy_file(src, dst, "n.bin", args, dfs=NAS())
        self.assertEqual((cut, rd(dst) == data), ([1], True))

    def test_leftovers_free_their_name_before_being_deleted(self):
        p, seen = wr(os.path.join(self.dst, "x.bin" + m.PART), b"x"), []
        real = m.LOCAL.remove
        with mock.patch.object(m, "is_network_path", lambda p: True), \
                mock.patch.object(m.LOCAL, "remove", lambda q: (seen.append(q), real(q))):
            m.remove_free(p, m.LOCAL)
            m.remove_quiet(p, free=True)                    # ya no esta: nada
        self.assertEqual((len(seen), bool(m.is_gone(seen[0])), os.listdir(self.dst)),
                         (1, True, []))
        self.assertFalse(m.is_gone("lista.borrar"))

    def test_what_a_cut_left_behind_is_cleaned(self):
        """Un diario sin su parcial (el archivo ya se termino) y un resto a
        medio borrar se van en la siguiente copia."""
        _data, dst = self._half()
        self.ok(run([self.src, self.dst]))
        wr(dst + m.STATE, b'{"v": 2, "size": 1, "mtime_ns": 1, "block_size": 1048576}\n')
        wr(dst + m.PART + ".0123abcd" + m.GONE, b"x")
        wr(os.path.join(self.dst, "mio.borrar"), b"x")
        r = self.ok(run([self.src, self.dst]))
        self.assertIn("0 copiados", r.stdout)
        self.assertEqual(sorted(n for n in os.listdir(self.dst) if n != ".copyresume"),
                         ["mio.borrar", "v.bin"])

    def test_a_cut_at_the_source_is_not_a_missing_file(self):
        """Sin red Windows dice que el origen "no existe": lo copiado a medias
        se conserva y la copia lo reintenta."""
        data, dst = self._half()
        src, real, lost = os.path.join(self.src, "v.bin"), m.LOCAL.stat, []

        def stat(q):
            if q == src and len(lost) < 2:
                lost.append(q)
                e = FileNotFoundError(2, "corte")
                e.winerror = 53
                raise e
            return real(q)
        with mock.patch.object(m.LOCAL, "stat", stat):
            args = m.build_parser().parse_args([self.src, self.dst, "--block-mb", "1"])
            with self.assertRaises(FileNotFoundError):
                m.copy_file(src, dst, "v.bin", args)
        self.assertTrue(os.path.exists(dst + m.PART) and os.path.exists(dst + m.STATE))
        r = self.ok(run([self.src, self.dst, "--block-mb", "1"]))
        self.assertIn("reanudando: 5 de 8 bloques", r.stdout)
        self.assertEqual(rd(dst), data)

    def test_a_cut_does_not_hide_the_destination(self):
        """Un corte justo despues de bloquear el destino ("esa carpeta no
        existe") no se salta su repaso ni el espejo."""
        wr(os.path.join(self.src, "a.txt"), b"a")
        wr(os.path.join(self.dst, "sobra.txt"), b"x")
        lock, real = os.path.join(self.dst, m.LOCK_FILE), m.LOCAL.isdir
        with mock.patch.object(m.LOCAL, "isdir", lambda q: real(q) and not (
                q == self.dst and os.path.exists(lock))):
            code, text = run_here(self.src, self.dst, "--mirror", "--mirror-delete-delay", "0")
        self.assertEqual((code, os.listdir(self.dst)), (m.EXIT_OK, ["a.txt"]), text)

    def test_moved_partial_survives_an_error_and_another_block_size(self):
        data, dst = self._half()
        os.makedirs(os.path.join(self.src, "n"))
        os.replace(os.path.join(self.src, "v.bin"), os.path.join(self.src, "n", "v.bin"))
        with mock.patch.object(m, "rename_sure", side_effect=ConnectionResetError("corte")):
            jobs, _d, _p = m.walk_source(m.LOCAL, self.src, m.LOCAL, self.dst,
                                         m.Filters([], []))
            with mock.patch.object(m, "log"):
                keep = m.move_partials(m.LOCAL, m.LOCAL, self.dst, jobs,
                                       [(dst + m.STATE, "v.bin")], {})
        self.assertIn(m.LOCAL.key(dst + m.PART), keep)
        r = self.ok(run([self.src, self.dst, "--block-mb", "2"]))
        self.assertIn("copia a medias movida con su archivo", r.stdout)
        self.assertIn("reanudando: 5 de 8 bloques", r.stdout)
        self.assertEqual(rd(os.path.join(self.dst, "n", "v.bin")), data)

    def test_console_colours_wrap_and_waiting(self):
        """En una consola: color segun lo que dice la linea, partida sin
        romper rutas; sin red, la linea de estado lo dice."""
        out = io.StringIO()
        with mock.patch.multiple(m, COLOR=True, TTY=False, LOG_FH=None), \
                mock.patch.dict(os.environ, {"COLUMNS": "40"}), \
                contextlib.redirect_stdout(out):
            m.log("  ERROR x: no\n  copiado: a.bin (1 B)\nnormal\nse guarda en: /" + "r" * 60)
        self.assertEqual(out.getvalue().split("\n"), [
            "\x1b[1;31m  ERROR x: no\x1b[0m", "\x1b[32m  copiado:\x1b[0m a.bin (1 B)",
            "normal", "se guarda en:", "    /" + "r" * 60, ""])
        # la velocidad de un archivo solo sale si hay mas de uno a la vez
        a, b = m.Ticker("a", 2), m.Ticker("b", 1)
        try:
            m.PROGRESS.start(1000, 3)
            a("5%", ", 7.0 MB/s", ", quedan 3s")
            one = m.UI.lines(120)[1]
            b("9%")
            two = m.UI.lines(120)[1]
            b.end()
            m.PROGRESS.start(1000, 1)
            last = m.UI.lines(120)[1]
        finally:
            a.end()
            b.end()
            m.PROGRESS.active = False
        self.assertEqual((one, two, last), (
            "a: 5%, quedan 3s", "a: 5%, 7.0 MB/s, quedan 3s (y 1 mas a la vez)", "a: 5%"))
        with mock.patch.dict(m._WAITING, {1: time.monotonic() - 95}):
            self.assertIn("SIN CONEXION desde hace 1m 35s", m.UI.lines(120)[1])
        self.assertNotIn("SIN CONEXION", m.UI.lines(120)[1])

    def test_a_network_copy_repeats_itself_after_a_cut(self):
        codes = [m.EXIT_FAILED, ConnectionResetError("corte"), m.EXIT_OK]

        def one():
            c = codes.pop(0)
            m.NET_CUT.set()
            if isinstance(c, Exception):
                raise c
            return c
        with mock.patch.multiple(m, NET_DOWN=[], log=mock.Mock()), \
                mock.patch.object(m.STOP, "wait", return_value=False):
            self.assertEqual((m.run_passes(one), codes), (m.EXIT_OK, []))
            # sin corte, un fallo es un fallo
            self.assertEqual(m.run_passes(lambda: m.EXIT_FAILED), m.EXIT_FAILED)


if __name__ == "__main__":
    unittest.main()
