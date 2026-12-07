#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (pruebas SFTP) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Pruebas de sftp:// con un servidor SFTP real (paramiko) dentro del propio
proceso de pruebas: subida, al dia, delta, reanudar tras matar, descarga,
clave incorrecta y huella del servidor cambiada (posible suplantacion).

Ejecutar / run:  python -m pytest test_CopyResume_sftp.py -q
Se salta entero si paramiko no esta instalado.
"""
import filecmp
import hashlib
import importlib.util
import io
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import CopyResume as m

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")
HAVE_PARAMIKO = importlib.util.find_spec("paramiko") is not None
USER, PASSWORD = "probador", "Clave.de.prueba"

if HAVE_PARAMIKO:
    import paramiko
    from paramiko import (SFTPAttributes, SFTPHandle, SFTPServer,
                          SFTPServerInterface)
    from paramiko.sftp import SFTP_OK, SFTP_FAILURE

    class _Handle(SFTPHandle):
        def stat(self):
            f = getattr(self, "readfile", None) or self.writefile
            return SFTPAttributes.from_stat(os.fstat(f.fileno()))

        def chattr(self, attr):
            return SFTPServer.set_file_attr(self.filename, attr) or SFTP_OK

    def _make_iface(root):
        class Iface(SFTPServerInterface):
            def _real(self, path):
                path = self.canonicalize(path)
                return os.path.join(root, path.lstrip("/").replace("/", os.sep))

            def canonicalize(self, path):
                if not path.startswith("/"):
                    path = "/" + path
                out = os.path.normpath(path).replace("\\", "/")
                return out if out.startswith("/") else "/" + out

            def _err(self, e):
                return SFTPServer.convert_errno(e.errno)

            def list_folder(self, path):
                rp = self._real(path)
                try:
                    out = []
                    for n in os.listdir(rp):
                        a = SFTPAttributes.from_stat(os.lstat(os.path.join(rp, n)))
                        a.filename = n
                        out.append(a)
                    return out
                except OSError as e:
                    return self._err(e)

            def stat(self, path):
                try:
                    return SFTPAttributes.from_stat(os.stat(self._real(path)))
                except OSError as e:
                    return self._err(e)

            lstat = stat

            def open(self, path, flags, attr):
                rp = self._real(path)
                try:
                    fd = os.open(rp, flags | getattr(os, "O_BINARY", 0), 0o644)
                except OSError as e:
                    return self._err(e)
                if flags & os.O_RDWR:
                    mode = "a+b" if flags & os.O_APPEND else "r+b"
                elif flags & os.O_WRONLY:
                    mode = "ab" if flags & os.O_APPEND else "wb"
                else:
                    mode = "rb"
                f = os.fdopen(fd, mode)
                h = _Handle(flags)
                h.filename = rp
                if mode == "rb":
                    h.readfile = f
                elif "+" in mode:
                    h.readfile = h.writefile = f
                else:
                    h.writefile = f
                return h

            def remove(self, path):
                try:
                    os.remove(self._real(path))
                    return SFTP_OK
                except OSError as e:
                    return self._err(e)

            def rename(self, old, new):
                if os.path.exists(self._real(new)):
                    return SFTP_FAILURE          # como un servidor sin posix-rename
                try:
                    os.rename(self._real(old), self._real(new))
                    return SFTP_OK
                except OSError as e:
                    return self._err(e)

            def posix_rename(self, old, new):
                try:
                    os.replace(self._real(old), self._real(new))
                    return SFTP_OK
                except OSError as e:
                    return self._err(e)

            def mkdir(self, path, attr):
                try:
                    os.mkdir(self._real(path))
                    return SFTP_OK
                except OSError as e:
                    return self._err(e)

            def rmdir(self, path):
                try:
                    os.rmdir(self._real(path))
                    return SFTP_OK
                except OSError as e:
                    return self._err(e)

            def chattr(self, path, attr):
                try:
                    SFTPServer.set_file_attr(self._real(path), attr)
                    return SFTP_OK
                except OSError as e:
                    return self._err(e)
        return Iface

    class _Auth(paramiko.ServerInterface):
        def check_channel_request(self, kind, chanid):
            return paramiko.OPEN_SUCCEEDED

        def check_auth_password(self, username, password):
            if username == USER and password == PASSWORD:
                return paramiko.AUTH_SUCCESSFUL
            return paramiko.AUTH_FAILED

        def get_allowed_auths(self, username):
            return "password"

    _HOSTKEY = None

    class MiniSFTP:
        def __init__(self, root, port=0, key=None):
            global _HOSTKEY
            if key is None:
                if _HOSTKEY is None:
                    _HOSTKEY = paramiko.RSAKey.generate(2048)
                key = _HOSTKEY
            self.root, self.key = root, key
            self.sock = socket.socket()
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(("127.0.0.1", port))
            self.sock.listen(16)
            self.port = self.sock.getsockname()[1]
            self.stopped = False
            self.transports = []
            self.dropped = 0      # conexiones que se fueron sin identificarse

        def _serve(self):
            while not self.stopped:
                try:
                    c, _ = self.sock.accept()
                except OSError:
                    return
                t = paramiko.Transport(c)
                t.add_server_key(self.key)
                t.set_subsystem_handler("sftp", SFTPServer, _make_iface(self.root))
                try:
                    t.start_server(server=_Auth())
                except (paramiko.SSHException, EOFError, OSError):
                    self.dropped += 1
                    continue
                self.transports.append(t)

        def url(self, path="/", password=PASSWORD):
            return f"sftp://{USER}:{password}@127.0.0.1:{self.port}{path}"

        def __enter__(self):
            threading.Thread(target=self._serve, daemon=True).start()
            return self

        def __exit__(self, *a):
            self.stopped = True
            self.sock.close()
            for t in self.transports:
                try:
                    t.close()
                except Exception:
                    pass


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


@unittest.skipUnless(HAVE_PARAMIKO, "paramiko no esta instalado")
class TestSFTP(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="tsftp_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        self.srv = os.path.join(self.dir, "servidor")
        self.home = os.path.join(self.dir, "home")   # known_hosts de la prueba
        for d in (self.src, self.srv, self.home, os.path.join(self.src, "sub")):
            os.makedirs(d, exist_ok=True)
        with open(os.path.join(self.src, "grande.bin"), "wb") as f:
            f.write(os.urandom(6 * 1024 * 1024 + 123))
        for i in range(5):
            with open(os.path.join(self.src, "sub", f"p{i}.txt"), "wb") as f:
                f.write(os.urandom(1000 + i))
        self.env = dict(os.environ, HOME=self.home, USERPROFILE=self.home,
                        COPYRESUME_COMMIT="8,10")

    def run_cr(self, args, timeout=180):
        return subprocess.run([sys.executable, SCRIPT] + args + ["--lines"],
                              capture_output=True, text=True, timeout=timeout,
                              env=self.env)

    def test_roundtrip_uptodate_delta_download(self):
        with MiniSFTP(self.srv) as s:
            url = s.url("/datos")
            r = self.run_cr([self.src, url, "--sync", "--block-mb", "1"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(sha(os.path.join(self.src, "grande.bin")),
                             sha(os.path.join(self.srv, "datos", "grande.bin")))
            self.assertIn("primera conexion", r.stdout)       # huella anotada
            # ninguna conexion TCP suelta (sshd la anota como cliente que no
            # se identifico; el servidor acaba bloqueando la IP)
            self.assertEqual(s.dropped, 0)
            # segunda pasada: todo al dia (la fecha se conserva por SFTP)
            r = self.run_cr([self.src, url, "--block-mb", "1"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("0 copiados, 6 ya estaban al dia", r.stdout)
            self.assertNotIn("primera conexion", r.stdout)
            # delta: cambia un bloque del grande (SFTP guarda la fecha en
            # segundos: se fija una fecha claramente posterior)
            g = os.path.join(self.src, "grande.bin")
            t = os.stat(g).st_mtime_ns + 10 * 1_000_000_000
            with open(g, "r+b") as f:
                f.seek(3 * 1024 * 1024)
                f.write(b"Z" * 5000)
            os.utime(g, ns=(t, t))
            r = self.run_cr([self.src, url, "--sync", "--block-mb", "1"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("reutilizados", r.stdout)
            self.assertEqual(sha(os.path.join(self.src, "grande.bin")),
                             sha(os.path.join(self.srv, "datos", "grande.bin")))
            # descarga sftp -> local
            back = os.path.join(self.dir, "back")
            r = self.run_cr([url, back, "--sync", "--verify-sha256"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            cmp = filecmp.dircmp(self.src, back, ignore=[".copyresume"])
            self.assertEqual(cmp.left_only + cmp.right_only + cmp.diff_files, [])

    def test_resume_after_kill(self):
        big = os.path.join(self.src, "grande.bin")
        with open(big, "wb") as f:
            f.write(os.urandom(24 * 1024 * 1024))
        with MiniSFTP(self.srv) as s:
            url = s.url("/datos")
            os.makedirs(os.path.join(self.srv, "datos"))
            p = subprocess.Popen([sys.executable, SCRIPT, self.src, url, "--lines",
                                  "--block-mb", "1", "--threads", "2",
                                  "--bwlimit", "4M"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 env=self.env)
            state = os.path.join(self.srv, "datos", "grande.bin.cpypart.state")
            t0 = time.time()
            while time.time() - t0 < 60 and p.poll() is None:
                try:
                    with open(state, "rb") as f:
                        if f.read().count(b"\n") > 4:
                            break
                except OSError:
                    pass
                time.sleep(0.1)
            p.kill()
            p.wait(timeout=20)
            r = self.run_cr([self.src, url, "--block-mb", "1", "--verify-sha256"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("reanudando", r.stdout)
            self.assertIn("SHA-256 correcto", r.stdout)
            self.assertEqual(sha(big), sha(os.path.join(self.srv, "datos", "grande.bin")))

    def test_wrong_password_is_clear(self):
        with MiniSFTP(self.srv) as s:
            r = self.run_cr([self.src, s.url("/datos", password="mala")], timeout=60)
            self.assertEqual(r.returncode, 1)
            self.assertIn("autenticacion rechazada", r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stdout + r.stderr)
            self.assertNotIn("mala", r.stdout + r.stderr)

    def test_changed_host_key_is_refused(self):
        with MiniSFTP(self.srv) as s:
            other = paramiko.RSAKey.generate(2048)
            os.makedirs(os.path.join(self.home, ".ssh"), exist_ok=True)
            with open(os.path.join(self.home, ".ssh", "known_hosts"), "w") as f:
                f.write(f"[127.0.0.1]:{s.port} ssh-rsa {other.get_base64()}\n")
            r = self.run_cr([self.src, s.url("/datos")], timeout=60)
            self.assertEqual(r.returncode, 1)
            self.assertIn("NO coincide", r.stdout + r.stderr)
            self.assertFalse(os.path.exists(os.path.join(self.srv, "datos")))


@unittest.skipUnless(HAVE_PARAMIKO, "necesita paramiko")
class TestReader(unittest.TestCase):
    """Cada trozo se pide una sola vez, aunque el servidor de menos de lo
    pedido o se lea mas alla del final."""

    def test_each_piece_is_asked_once(self):
        from paramiko import sftp as proto
        data = os.urandom(150_001)

        class Server:
            """Un servidor que da como mucho 'cap' bytes por peticion."""
            cap, asked = 32768, 0

            def _async_request(self, answers, _cmd, _handle, off, n):
                self.asked += 1
                got = data[off:off + min(n, self.cap)]
                msg = mock.Mock(get_string=lambda: got)
                answers._async_response(proto.CMD_DATA if got else proto.CMD_STATUS,
                                        msg, self.asked)
                return self.asked

            def _read_response(self):
                raise AssertionError("ya habian llegado todas")

            def _convert_status(self, _msg):
                raise EOFError()

        for cap, n, pos in ((32768, 100_000, 7), (32768, 1 << 20, 0), (10_000, 100_000, 3)):
            f = io.BytesIO(data)
            f.seek(pos)
            srv = Server()
            srv.cap = cap
            fake = mock.Mock(sftp=srv, tell=f.tell, seek=f.seek, read=f.read)
            r = m._SFTPReader(mock.Mock(_watch_begin=None), fake, "x", [0])
            self.assertEqual(r.read(n), data[pos:pos + n])
            self.assertEqual((f.tell(), srv.asked),
                             (min(pos + n, len(data)), (n + 32767) // 32768))


if __name__ == "__main__":
    unittest.main(verbosity=2)
