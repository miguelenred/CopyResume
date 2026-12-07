#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume 1.0.0 (pruebas) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Pruebas de protocolos remotos, colisiones y snapshots de CopyResume.py
(Tests for CopyResume.py remote protocols, name collisions and snapshots).

Incluye mini-servidores FTP y WebDAV en el propio proceso para probar
transferencias reales de extremo a extremo.

Ejecutar / run:  python3 test_CopyResume_remote.py
(o pytest test_CopyResume_remote.py)
"""
import base64
import contextlib
import errno
import functools
import importlib.util
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")

_spec = importlib.util.spec_from_file_location("copyresume_remote", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def run(args, timeout=120, **kw):
    return subprocess.run([sys.executable, SCRIPT] + args,
                          capture_output=True, text=True, timeout=timeout, **kw)


# --------------------------------------------------------------- mini FTP
class _FTPHandler(socketserver.StreamRequestHandler):
    root = ""

    def _say(self, text):
        self.wfile.write((text + "\r\n").encode())
        self.wfile.flush()

    def _path(self, arg):
        arg = (arg or "").replace("\\", "/")
        if arg.startswith("/"):
            rel = arg[1:]
        else:
            # relativo al CWD del cliente (como un FTP de verdad)
            rel = os.path.relpath(self.cwd, self.root)
            rel = "" if rel == "." else rel
            rel = (rel + "/" + arg) if rel else arg
        full = os.path.normpath(os.path.join(self.root, rel))
        if full != self.root and not full.startswith(self.root + os.sep):
            raise OSError("fuera de la raiz")
        return full

    def _pasv(self):
        if getattr(self, "_psk", None):
            try:
                self._psk.close()
            except OSError:
                pass
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        s.settimeout(30)
        self._psk = s
        port = s.getsockname()[1]
        self._say("227 Entering Passive Mode "
                  f"(127,0,0,1,{port >> 8},{port & 255})")

    def _data(self):
        conn, _ = self._psk.accept()
        conn.settimeout(30)
        return conn

    def handle(self):
        self.rest = 0
        self.rnfr = None
        self._psk = None
        self.cwd = self.root
        self._say("220 CopyResume mini FTP listo")
        while True:
            try:
                raw = self.rfile.readline()
            except OSError:
                break
            if not raw:
                break
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if not line:
                continue
            parts = line.split(" ", 1)
            verb = parts[0].upper()
            arg = parts[1] if len(parts) > 1 else ""
            try:
                if not self._dispatch(verb, arg):
                    break
            except OSError as e:
                self._say(f"451 {e}")
        if self._psk:
            try:
                self._psk.close()
            except OSError:
                pass

    def _dispatch(self, verb, arg):
        say, rest = self._say, self.rest
        if verb == "USER":
            say("331 password?")
        elif verb == "PASS":
            if getattr(self, "reject_login", False):
                say("530 usuario o contrasena incorrectos")
            else:
                say("230 bienvenido")
        elif verb in ("TYPE", "MODE", "STRU"):
            say("200 ok")
        elif verb == "SYST":
            say("215 UNIX Type: L8")
        elif verb == "FEAT":
            say("211-Features: SIZE, REST STREAM, UTF8")
            say("211 End")
        elif verb in ("PWD", "XPWD"):
            say('257 "/"')
        elif verb == "CWD":
            p = self._path(arg)
            if os.path.isdir(p):
                self.cwd = p
                say("250 ok")
            else:
                say("550 no existe")
        elif verb == "PASV":
            self._pasv()
        elif verb == "EPSV":
            port = self._psk.getsockname()[1] if self._psk else 0
            say(f"229 Entering Extended Passive Mode (|||{port}|)")
        elif verb == "SIZE":
            if getattr(self, "no_size", False):
                say("500 SIZE no soportado")
                return True
            p = self._path(arg)
            if os.path.isfile(p):
                say(f"213 {os.path.getsize(p)}")
            else:
                say("550 no es un archivo")
        elif verb == "REST":
            try:
                self.rest = int(arg)
                say("350 ok")
            except ValueError:
                say("501 mal numero")
        elif verb == "NLST":
            target = self._path(arg) if arg else self.cwd
            if not os.path.isdir(target):
                say("550 no es un directorio")
                return True
            say("150 abriendo")
            conn = self._data()
            with conn:
                for name in sorted(os.listdir(target)):
                    conn.sendall((name + "\r\n").encode())
            say("260 listo")
        elif verb == "RETR":
            p = self._path(arg)
            if not os.path.isfile(p):
                say("550 no existe")
                return True
            say("150 abriendo")
            conn = self._data()
            with conn, open(p, "rb") as f:
                if rest:
                    f.seek(rest)
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    conn.sendall(chunk)
            self.rest = 0
            say("260 listo")
        elif verb == "STOR":
            p = self._path(arg)
            say("150 abriendo")
            conn = self._data()
            with conn:
                if rest and os.path.exists(p):
                    f = open(p, "r+b")
                    f.seek(rest)
                else:
                    f = open(p, "wb")
                with f:
                    while True:
                        chunk = conn.recv(65536)
                        if not chunk:
                            break
                        f.write(chunk)
            self.rest = 0
            say("226 listo")
        elif verb == "MKD":
            p = self._path(arg)
            if os.path.isdir(p):
                say("550 Directory already exists")
            elif not os.path.isdir(os.path.dirname(p)):
                say("550 Failed to create directory")
            else:
                os.mkdir(p)
                say(f'257 "{arg}" creado')
        elif verb == "RMD":
            p = self._path(arg)
            try:
                os.rmdir(p)
                say("250 ok")
            except OSError:
                say("550 no se pudo borrar")
        elif verb == "DELE":
            p = self._path(arg)
            try:
                os.remove(p)
                say("250 ok")
            except OSError:
                say("550 no se pudo borrar")
        elif verb == "RNFR":
            p = self._path(arg)
            if os.path.exists(p):
                self.rnfr = p
                say("350 ok")
            else:
                say("550 no existe")
        elif verb == "RNTO":
            if not self.rnfr:
                say("503 falta RNFR")
            else:
                try:
                    os.replace(self.rnfr, self._path(arg))
                    self.rnfr = None
                    say("250 ok")
                except OSError:
                    say("550 no se pudo renombrar")
        elif verb == "QUIT":
            say("221 adios")
            return False
        elif verb == "NOOP":
            say("200 ok")
        else:
            say(f"500 {verb} no soportado")
        return True


class MiniFTP:
    """Servidor FTP de prueba en127.0.0.1 (hilo aparte)."""

    def __init__(self, root, no_size=False, reject_login=False):
        handler = type("H", (_FTPHandler,),
                       {"root": root, "no_size": no_size,
                        "reject_login": reject_login})
        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        self.srv.daemon_threads = True
        self.srv.allow_reuse_address = True

    @property
    def port(self):
        return self.srv.server_address[1]

    def url(self, path="/", user=None, pw=None):
        auth = ""
        if user is not None:
            auth = f"{user}:{pw or ''}@"
        return f"ftp://{auth}127.0.0.1:{self.port}{path}"

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


# --------------------------------------------------------------- mini DAV
class _DAVHandler(BaseHTTPRequestHandler):
    root = ""
    require_auth = None      # (usuario, contrasena) o None
    disable_move = False
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _path(self):
        import urllib.parse
        path = urllib.parse.unquote(
            urllib.parse.urlsplit(self.path).path)
        rel = path.lstrip("/")
        full = os.path.normpath(os.path.join(self.root, rel))
        if full != self.root and not full.startswith(self.root + os.sep):
            return None
        return full

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        chunks = []
        left = n
        while left > 0:
            chunk = self.rfile.read(min(65536, left))
            if not chunk:
                break
            chunks.append(chunk)
            left -= len(chunk)
        return b"".join(chunks)

    def _send(self, code, data=b"", ctype="text/plain", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _auth_ok(self):
        if not self.require_auth:
            return True
        want = "Basic " + base64.b64encode(
            f"{self.require_auth[0]}:{self.require_auth[1]}".encode()
        ).decode()
        return self.headers.get("Authorization") == want

    def _guard(self):
        if self._auth_ok():
            return True
        self._send(401, b"auth requerida",
                   extra={"WWW-Authenticate": 'Basic realm="dav"'})
        return False

    # ---- PROPFIND (estadisticas) ----
    def do_PROPFIND(self):
        import urllib.parse
        if not self._guard():
            return
        self._body()
        full = self._path()
        if full is None or not os.path.exists(full):
            self._send(404, b"no existe")
            return
        href_base = urllib.parse.urlsplit(self.path).path
        if os.path.isdir(full) and not href_base.endswith("/"):
            # redireccion canonica (el cliente la debe seguir)
            self._send(301, b"", extra={"Location": href_base + "/"})
            return

        def entry(f, href):
            isdir = os.path.isdir(f)
            rt = ("<D:resourcetype><D:collection/></D:resourcetype>"
                  if isdir else "<D:resourcetype/>")
            cl = ""
            if not isdir:
                cl = (f"<D:getcontentlength>{os.path.getsize(f)}"
                      "</D:getcontentlength>")
            return ("<D:response>"
                    f"<D:href>{href}</D:href><D:propstat><D:prop>"
                    f"{rt}{cl}</D:prop>"
                    "<D:status>HTTP/1.1 200 OK</D:status>"
                    "</D:propstat></D:response>")

        depth = self.headers.get("Depth", "0")
        parts = [entry(full, href_base)]
        if depth == "1" and os.path.isdir(full):
            for name in sorted(os.listdir(full)):
                child = os.path.join(full, name)
                q = urllib.parse.quote(name)
                h = (href_base.rstrip("/") + "/" + q
                     + ("/" if os.path.isdir(child) else ""))
                parts.append(entry(child, h))
        xml = ('<?xml version="1.0" encoding="utf-8"?>'
               '<D:multistatus xmlns:D="DAV:">'
               + "".join(parts) + "</D:multistatus>").encode()
        self._send(207, xml, ctype="application/xml; charset=utf-8")

    def do_MKCOL(self):
        if not self._guard():
            return
        self._body()
        full = self._path()
        if full is None or os.path.exists(full):
            self._send(405, b"ya existe")
        elif not os.path.isdir(os.path.dirname(full)):
            self._send(409, b"falta el padre")
        else:
            os.mkdir(full)
            self._send(201)

    def do_GET(self):
        if not self._guard():
            return
        full = self._path()
        if full is None or not os.path.isfile(full):
            self._send(404, b"no existe")
            return
        size = os.path.getsize(full)
        rng = None if getattr(self, "ignore_range", False) \
            else self.headers.get("Range")
        start, end = 0, size - 1
        code = 200
        extra = {}
        if rng and rng.startswith("bytes="):
            spec = rng[6:].split("-")
            try:
                start = int(spec[0]) if spec[0] else 0
                end = int(spec[1]) if spec[1] else size - 1
            except ValueError:
                start, end = 0, size - 1
            code = 206
            extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        length = max(0, end - start + 1)
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(length))
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        with open(full, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(65536, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_PUT(self):
        if not self._guard():
            return
        full = self._path()
        if full is None or not os.path.isdir(os.path.dirname(full)):
            self._send(409, b"falta el padre")
            return
        existed = os.path.exists(full)
        data = self._body()
        with open(full, "wb") as f:
            f.write(data)
        self._send(204 if existed else 201)

    def do_MOVE(self):
        if not self._guard():
            return
        self._body()
        if self.disable_move:
            self._send(405, b"MOVE deshabilitado")
            return
        import urllib.parse
        full = self._path()
        dest = self.headers.get("Destination", "")
        dpath = urllib.parse.unquote(urllib.parse.urlsplit(dest).path)
        dfull = os.path.normpath(os.path.join(self.root,
                                              dpath.lstrip("/")))
        if full is None or not os.path.exists(full):
            self._send(404, b"no existe")
            return
        if (os.path.exists(dfull)
                and self.headers.get("Overwrite", "T") != "T"):
            self._send(412, b"existe")
            return
        os.replace(full, dfull)
        self._send(201)

    def do_DELETE(self):
        if not self._guard():
            return
        self._body()
        full = self._path()
        if full is None or not os.path.exists(full):
            self._send(404, b"no existe")
            return
        if os.path.isdir(full):
            shutil.rmtree(full)
        else:
            os.remove(full)
        self._send(204)


class MiniDAV:
    """Servidor WebDAV de prueba en127.0.0.1 (hilo aparte)."""

    def __init__(self, root, require_auth=None, disable_move=False,
                 ignore_range=False):
        self.root = root
        handler = type("H", (_DAVHandler,), {
            "root": root,
            "require_auth": require_auth,
            "disable_move": disable_move,
            "ignore_range": ignore_range,
        })
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.srv.daemon_threads = True

    @property
    def port(self):
        return self.srv.server_address[1]

    def url(self, path="/", user=None, pw=None, scheme="webdav"):
        auth = ""
        if user is not None:
            auth = f"{user}:{pw or ''}@"
        return f"{scheme}://{auth}127.0.0.1:{self.port}{path}"

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


# --------------------------------------------------------------- base
class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="tr_")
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

    def tree(self):
        self.w("a.txt", b"contenido de a\n")
        self.w("sub/b.bin", os.urandom(100_000))
        os.makedirs(os.path.join(self.src, "vacia"), exist_ok=True)

    def read_dst(self, rel):
        with open(os.path.join(self.dst, rel), "rb") as f:
            return f.read()


# --------------------------------------------------------------- URLs
class TestParseRemote(unittest.TestCase):
    def test_ftp_defaults(self):
        info = m.parse_remote("ftp://pedro:secreto@nas.example/pub")
        self.assertEqual(info["scheme"], "ftp")
        self.assertEqual(info["user"], "pedro")
        self.assertEqual(info["pw"], "secreto")
        self.assertEqual(info["host"], "nas.example")
        self.assertIsNone(info["port"])
        self.assertEqual(info["path"], "/pub")

    def test_ports_and_schemes(self):
        self.assertEqual(
            m.parse_remote("ftps://h:990/x")["scheme"], "ftps")
        self.assertEqual(
            m.parse_remote("ftpes://h/x")["scheme"], "ftpes")
        self.assertEqual(
            m.parse_remote("webdav://h/x")["scheme"], "webdav")
        self.assertEqual(
            m.parse_remote("davs://h/x")["scheme"], "davs")
        self.assertEqual(
            m.parse_remote("https://h/x")["scheme"], "webdavs")
        self.assertEqual(
            m.parse_remote("ftp://h:2121/x")["port"], 2121)

    def test_password_decoding(self):
        info = m.parse_remote("ftp://u:p%40ss%201@h/x")
        self.assertEqual(info["pw"], "p@ss 1")

    def test_sftp_scp_smb_accepted(self):
        self.assertEqual(m.parse_remote("sftp://u:p@h/x")["scheme"], "sftp")
        self.assertEqual(m.parse_remote("scp://u:p@h/x")["scheme"], "scp")
        self.assertEqual(m.parse_remote("smb://u:p@h/sh/x")["scheme"], "smb")
        self.assertEqual(m.parse_remote("smb3://u:p@h/sh/x")["scheme"], "smb")

    def test_missing_paramiko_message(self):
        # sin paramiko en el Python: NO copia, avisa y da el pip install
        old = sys.modules.get("paramiko")
        sys.modules["paramiko"] = None
        try:
            with self.assertRaises(m.RemoteError) as cm:
                m.make_vfs(m.parse_remote("sftp://u:p@h/share/x"), 30, {})
            self.assertIn("pip install paramiko", str(cm.exception))
        finally:
            if old is None:
                sys.modules.pop("paramiko", None)
            else:
                sys.modules["paramiko"] = old

    def test_missing_smbprotocol_message(self):
        old = sys.modules.get("smbclient")
        sys.modules["smbclient"] = None
        try:
            with self.assertRaises(m.RemoteError) as cm:
                m.make_vfs(m.parse_remote("smb://u:p@h/share/x"), 30, {})
            self.assertIn("pip install smbprotocol", str(cm.exception))
        finally:
            if old is None:
                sys.modules.pop("smbclient", None)
            else:
                sys.modules["smbclient"] = old

    def test_bad_port(self):
        with self.assertRaises(m.RemoteError):
            m.parse_remote("ftp://h:99999/x")
        with self.assertRaises(m.RemoteError):
            m.parse_remote("ftp://h:puerto/x")

    def test_unknown_scheme_and_no_host(self):
        with self.assertRaises(m.RemoteError):
            m.parse_remote("nota://h/x")
        with self.assertRaises(m.RemoteError):
            m.parse_remote("ftp:///sin-host")

    def test_special_chars_never_leak_password(self):
        # '#', '?' o '/' sin codificar en la clave: error claro y la clave
        # (ni trozos de ella) nunca aparece en el mensaje.
        for raw in ("ftp://bob:s3cr#et@h/x", "ftp://bob:s3cr?et@h/x",
                    "ftp://bob:1234/Secret@127.0.0.1/x",
                    "ftp://bob:s3cr/et@h/x"):
            with self.assertRaises(m.RemoteError) as cm:
                m.parse_remote(raw)
            msg = str(cm.exception)
            for frag in ("s3cr", "Secret", "1234"):
                self.assertNotIn(frag, msg, raw)

    def test_password_none_when_absent(self):
        self.assertIsNone(m.parse_remote("smb://nas/R")["pw"])
        self.assertEqual(m.parse_remote("smb://u:@nas/R")["pw"], "")

    def test_smb_domain_forms(self):
        self.assertEqual(m.smb_user("DOMINIO;miguel"), "DOMINIO\\miguel")
        self.assertEqual(m.smb_user("DOMINIO\\miguel"), "DOMINIO\\miguel")
        self.assertEqual(m.smb_user("miguel@dominio.local"), "miguel@dominio.local")
        info = m.parse_remote("smb://DOMINIO;miguel:x@nas/R")
        self.assertEqual(m.smb_user(info["user"]), "DOMINIO\\miguel")

    def test_safe_names_from_servers(self):
        for bad in ("", ".", "..", "a/b", "..\\x", "x\\y", "a\0b"):
            self.assertFalse(m._safe_name(bad), bad)
        self.assertTrue(m._safe_name("informe 2026.pdf"))
        self.assertEqual(m._safe_name("a:b"), os.name != "nt")


class TestCredentials(unittest.TestCase):
    """Usuario y clave: URL > --src-/--dst- > --user/--password* > entorno."""

    def _args(self, **kw):
        import argparse
        base = dict(user=None, password=None, password_file=None,
                    src_user=None, src_password=None, src_password_file=None,
                    dst_user=None, dst_password=None, dst_password_file=None,
                    ask_password=False, smb_auth="negotiate")
        base.update(kw)
        return argparse.Namespace(**base)

    def test_priority_and_sources(self):
        info = m.parse_remote("smb://nas/R/x")
        env = {k: v for k, v in os.environ.items() if not k.startswith("COPYRESUME_")}
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            r = m.resolve_credentials(info, self._args(user="u1", password="p1"), "dst")
            self.assertEqual((r["user"], r["pw"]), ("u1", "p1"))
            r = m.resolve_credentials(info, self._args(user="u1", password="p1",
                                                      dst_user="DOM\\u2",
                                                      dst_password="p2"), "dst")
            self.assertEqual((r["user"], r["pw"]), ("DOM\\u2", "p2"))
            os.environ["COPYRESUME_DST_PASSWORD"] = "pdst"
            os.environ["COPYRESUME_PASSWORD"] = "pall"
            r = m.resolve_credentials(info, self._args(user="u1"), "dst")
            self.assertEqual(r["pw"], "pdst")
            r = m.resolve_credentials(info, self._args(user="u1"), "src")
            self.assertEqual(r["pw"], "pall")
            # la URL manda sobre todo lo demas
            u = m.parse_remote("smb://uu:pp@nas/R")
            r = m.resolve_credentials(u, self._args(user="u1", password="p1"), "dst")
            self.assertEqual((r["user"], r["pw"]), ("uu", "pp"))

    def test_password_file(self):
        d = tempfile.mkdtemp()
        try:
            pf = os.path.join(d, "clave.txt")
            with open(pf, "w", encoding="utf-8") as f:
                f.write("cl@ve con espacios \r\n")
            info = m.parse_remote("smb://nas/R")
            env = {k: v for k, v in os.environ.items() if not k.startswith("COPYRESUME_")}
            with unittest.mock.patch.dict(os.environ, env, clear=True):
                r = m.resolve_credentials(info, self._args(user="u", password_file=pf),
                                          "dst")
            self.assertEqual(r["pw"], "cl@ve con espacios ")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestUrlCLI(Base):
    def test_sftp_without_paramiko_does_not_copy(self):
        # modulo trampa en PYTHONPATH que impide importar paramiko:
        # el programa debe avisar con el pip install y NO copiar nada.
        stub = os.path.join(self.dir, "stub")
        os.makedirs(stub, exist_ok=True)
        with open(os.path.join(stub, "paramiko.py"), "w") as f:
            f.write("raise ImportError('paramiko bloqueado en la prueba')\n")
        env = dict(os.environ)
        env["PYTHONPATH"] = stub + os.pathsep + env.get("PYTHONPATH", "")
        r = run([self.src, "sftp://u:p@127.0.0.1:1/x"], env=env, timeout=30)
        self.assertEqual(r.returncode, 1)
        out = r.stdout + r.stderr
        self.assertIn("pip install paramiko", out)
        self.assertEqual(os.listdir(self.dst), [])

    def test_sftp_connection_error_when_installed(self):
        if importlib.util.find_spec("paramiko") is None:
            self.skipTest("paramiko no esta instalado")
        r = run([self.src, "sftp://u:p@127.0.0.1:1/x"], timeout=30)
        self.assertEqual(r.returncode, 1)
        self.assertIn("SFTP", r.stdout + r.stderr)

    def test_smb_without_smbprotocol_does_not_copy(self):
        stub = os.path.join(self.dir, "stub")
        os.makedirs(stub, exist_ok=True)
        with open(os.path.join(stub, "smbclient.py"), "w") as f:
            f.write("raise ImportError('smbclient bloqueado en la prueba')\n")
        env = dict(os.environ)
        env["PYTHONPATH"] = stub + os.pathsep + env.get("PYTHONPATH", "")
        r = run([self.src, "smb://u:p@127.0.0.1/COMPARTIDO/x"],
                env=env, timeout=30)
        self.assertEqual(r.returncode, 1)
        out = r.stdout + r.stderr
        self.assertIn("pip install smbprotocol", out)
        self.assertEqual(os.listdir(self.dst), [])

    def test_ftp_timeout_validation(self):
        # --ftp-timeout sigue valiendo como alias de --timeout
        r = run([self.src, "ftp://127.0.0.1:1/x", "--ftp-timeout", "0"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("--timeout", r.stderr)

    def test_unknown_scheme(self):
        r = run([self.src, "nota://h/x"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("esquema desconocido", r.stderr)

    def test_password_never_logged(self):
        r = run([self.src, "ftp://usuario:SECRETO123@127.0.0.1:1/x",
                 "--dry-run"], timeout=30)
        out = r.stdout + r.stderr
        self.assertNotIn("SECRETO123", out)
        self.assertNotIn("usuario:SECRETO", out)

    def test_update_accepted_with_remote(self):
        # --update ya vale con remotos (SMB/SFTP conservan fechas; FTP/WebDAV
        # usan el indice): no se rechaza, falla solo por no poder conectar.
        r = run([self.src, "ftp://127.0.0.1:1/x", "--update"], timeout=30)
        self.assertEqual(r.returncode, 1)
        out = r.stdout + r.stderr
        self.assertNotIn("no esta disponible", out)
        self.assertIn("no se pudo conectar", out)


# --------------------------------------------------------------- colisiones
def _case_sensitive(path):
    """True si la carpeta distingue mayusculas (Linux; no NTFS ni APFS)."""
    probe = os.path.join(path, "CaseProbe.tmp")
    with open(probe, "w") as f:
        f.write("x")
    try:
        return not os.path.exists(os.path.join(path, "caseprobe.tmp"))
    finally:
        os.remove(probe)


class TestNameCollisions(Base):
    def setUp(self):
        super().setUp()
        if not _case_sensitive(self.src):
            self.skipTest("el sistema de archivos no distingue mayusculas: "
                          "no pueden convivir Foto.jpg y foto.jpg")

    def test_case_collision_aborts(self):
        # En Linux si conviven "Foto.jpg" y "foto.jpg"; en SMB/Windows serian
        # el mismo archivo: CopyResume debe avisar y no tocar nada.
        self.w("Foto.jpg", b"uno")
        self.w("foto.jpg", b"dos")
        r = run([self.src, self.dst])
        self.assertEqual(r.returncode, 1)
        self.assertIn("colisionan", r.stdout)
        self.assertIn("Foto.jpg", r.stdout)
        self.assertIn("foto.jpg", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "Foto.jpg")))

    def test_ignore_flag_proceeds(self):
        self.w("Foto.jpg", b"uno")
        self.w("foto.jpg", b"dos")
        r = run([self.src, self.dst, "--ignore-name-collisions"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.read_dst("Foto.jpg"), b"uno")
        self.assertEqual(self.read_dst("foto.jpg"), b"dos")

    def test_collision_in_dirs(self):
        os.makedirs(os.path.join(self.src, "Datos"))
        os.makedirs(os.path.join(self.src, "datos"))
        r = run([self.src, self.dst])
        self.assertEqual(r.returncode, 1)
        self.assertIn("Datos", r.stdout)


class TestCollisionHelp(unittest.TestCase):
    def test_flag_in_help(self):
        r = run(["--help"])
        self.assertIn("--ignore-name-collisions", r.stdout)

    def test_sharp_s_is_not_a_collision(self):
        # NTFS/SMB comparan letra a letra: Masse y Maße pueden convivir.
        args = unittest.mock.Mock(ignore_name_collisions=False)
        with unittest.mock.patch.object(m, "log") as lg:
            self.assertFalse(m.name_collisions(["Masse.txt", "Maße.txt"], args))
            self.assertTrue(m.name_collisions(["A.txt", "a.txt"], args))
        self.assertIn("A.txt  <->  a.txt", "".join(str(c) for c in lg.call_args_list))


# --------------------------------------------------------- snapshot / freeze
class TestSnapshotAndFreeze(Base):
    def test_permission_error_is_clear(self):
        # Sin permiso de lectura: error claro (una instantanea no lo arregla)
        # y el resto sigue; antes se sugeria --snapshot, que ahora es automatico.
        if os.name == "nt":
            self.skipTest("chmod 0 no bloquea lecturas en Windows")
        if os.geteuid() == 0:
            self.skipTest("como root los permisos no bloquean")
        p = self.w("bloqueado.txt", b"datos")
        self.w("libre.txt", b"ok")
        os.chmod(p, 0)
        try:
            r = run([self.src, self.dst])
        finally:
            os.chmod(p, 0o644)
        self.assertEqual(r.returncode, 1)
        self.assertIn("permisos", r.stdout)
        self.assertEqual(self.read_dst("libre.txt"), b"ok")

    def test_fs_freeze_needs_root(self):
        if not sys.platform.startswith("linux") or os.geteuid() == 0:
            self.skipTest("--fs-freeze solo aplica en Linux sin root")
        r = run([self.src, self.dst, "--fs-freeze"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("root", r.stderr)

    def test_fs_freeze_help(self):
        r = run(["--help"])
        self.assertIn("--fs-freeze", r.stdout)
        self.assertIn("--snapshot", r.stdout)


# --------------------------------------------------------------- FTP en vivo
class TestFTPTransfer(Base):
    def setUp(self):
        super().setUp()
        self.tree()
        self.server_root = os.path.join(self.dir, "ftp_root")
        os.makedirs(self.server_root)
        self.ftp = MiniFTP(self.server_root)
        self.ftp.__enter__()

    def tearDown(self):
        self.ftp.__exit__()
        super().tearDown()

    def server_read(self, rel):
        with open(os.path.join(self.server_root, rel), "rb") as f:
            return f.read()

    def test_upload_rerun_download(self):
        url = self.ftp.url("/data", user="u", pw="p")
        r = run([self.src, url])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.server_read("data/a.txt"),
                         b"contenido de a\n")
        self.assertEqual(self.server_read("data/sub/b.bin"),
                         self.read_src("sub/b.bin"))
        self.assertTrue(os.path.isdir(
            os.path.join(self.server_root, "data", "vacia")))
        self.assertIn("2 copiados", r.stdout)

        # segunda pasada: todo al dia
        r2 = run([self.src, url])
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertIn("2 ya estaban al dia", r2.stdout)
        self.assertIn("0 copiados", r2.stdout)

        # descargar al revés
        r3 = run([url, self.dst])
        self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)
        self.assertEqual(self.read_dst("a.txt"), b"contenido de a\n")
        self.assertEqual(self.read_dst("sub/b.bin"),
                         self.read_src("sub/b.bin"))

    def read_src(self, rel):
        with open(os.path.join(self.src, rel), "rb") as f:
            return f.read()

    def test_compare_only_and_dry_run(self):
        url = self.ftp.url("/data")
        run([self.src, url])
        r = run([self.src, url, "--compare-only"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 iguales", r.stdout)

        # dry-run sobre servidor vacio: no sube nada
        server2_root = os.path.join(self.dir, "ftp2")
        os.makedirs(server2_root)
        with MiniFTP(server2_root) as ftp2:
            r2 = run([self.src, ftp2.url("/x"), "--dry-run"])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertIn("se subiria", r2.stdout)
            self.assertEqual(os.listdir(server2_root), [])

    def test_single_file_upload(self):
        url = self.ftp.url("/solos/")
        r = run([os.path.join(self.src, "a.txt"), url])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.server_read("solos/a.txt"),
                         b"contenido de a\n")

    def test_login_rejected_clear_error(self):
        with MiniFTP(self.server_root, reject_login=True) as ftp:
            r = run([self.src, ftp.url("/data", user="u", pw="mala")])
            self.assertEqual(r.returncode, 1)
            out = r.stdout + r.stderr
            self.assertIn("530", out)
            self.assertNotIn("Traceback", out)

    def test_dest_url_pointing_to_file_rejected(self):
        # el destino remoto debe ser una carpeta, no un archivo
        with open(os.path.join(self.server_root, "archivo.zip"), "wb") as f:
            f.write(b"x")
        r = run([self.src, self.ftp.url("/archivo.zip")])
        self.assertEqual(r.returncode, 1)
        self.assertIn("carpeta", r.stdout + r.stderr)

    def test_origin_missing(self):
        r = run([self.ftp.url("/noexiste"), self.dst])
        self.assertEqual(r.returncode, 1)
        self.assertIn("no existe", r.stdout + r.stderr)

    def test_size_unsupported_is_clear(self):
        with MiniFTP(self.server_root, no_size=True) as ftp:
            r = run([self.src, ftp.url("/data")])
            self.assertEqual(r.returncode, 1)
            out = r.stdout + r.stderr
            self.assertIn("SIZE", out)
            # pista de solucion: no es una libreria, es el servidor
            self.assertIn("servidor", out)

    def test_upload_resume_partial(self):
        # parcial de un archivo grande ya en el servidor: FTP reanuda con
        # REST (comprobando su final); el de uno pequeno se sube entero
        url = self.ftp.url("/data")
        full = os.urandom(2_500_000)
        self.w("big.bin", full)
        os.makedirs(os.path.join(self.server_root, "data"), exist_ok=True)
        with open(os.path.join(self.server_root, "data", "big.bin.cpypart"), "wb") as f:
            f.write(full[:1_100_000])
        with open(os.path.join(self.server_root, "data", "a.txt.cpypart"), "wb") as f:
            f.write(b"basura")
        r = run([self.src, url, "--block-mb", "1"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.server_root, "data", "big.bin"), "rb") as f:
            self.assertEqual(f.read(), full)
        with open(os.path.join(self.server_root, "data", "a.txt"), "rb") as f:
            self.assertEqual(f.read(), b"contenido de a\n")
        self.assertIn("reanudando FTP", r.stdout)

    def test_download_resume_partial(self):
        # parcial a medias de un archivo GRANDE: se reanuda con REST (se
        # comprueba su final); el de un archivo pequeno se copia entero
        self.w("sub/big.bin", os.urandom(2_500_000))
        url = self.ftp.url("/data")
        run([self.src, url])
        dst2 = os.path.join(self.dir, "dst2")
        os.makedirs(os.path.join(dst2, "sub"))
        full = self.read_src("sub/big.bin")
        with open(os.path.join(dst2, "sub", "big.bin.cpypart"), "wb") as f:
            f.write(full[:1_200_000])
        small = self.read_src("sub/b.bin")
        with open(os.path.join(dst2, "sub", "b.bin.cpypart"), "wb") as f:
            f.write(small[:40_000])
        r = run([url, dst2, "--block-mb", "1"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(dst2, "sub", "big.bin"), "rb") as f:
            self.assertEqual(f.read(), full)
        with open(os.path.join(dst2, "sub", "b.bin"), "rb") as f:
            self.assertEqual(f.read(), small)
        self.assertIn("reanudando", r.stdout)
        self.assertIn("archivo pequeno", r.stdout)


# --------------------------------------------------------------- DAV en vivo
class TestDAVTransfer(Base):
    def setUp(self):
        super().setUp()
        self.tree()
        self.server_root = os.path.join(self.dir, "dav_root")
        os.makedirs(self.server_root)

    def read_src(self, rel):
        with open(os.path.join(self.src, rel), "rb") as f:
            return f.read()

    def test_upload_rerun_download(self):
        with MiniDAV(self.server_root) as dav:
            url = dav.url("/data")
            r = run([self.src, url])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(self.server_root, "data", "a.txt"),
                      "rb") as f:
                self.assertEqual(f.read(), b"contenido de a\n")
            self.assertTrue(os.path.isdir(
                os.path.join(self.server_root, "data", "vacia")))

            r2 = run([self.src, url])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertIn("2 ya estaban al dia", r2.stdout)

            r3 = run([url, self.dst])
            self.assertEqual(r3.returncode, 0, r3.stdout + r.stderr)
            with open(os.path.join(self.dst, "sub", "b.bin"), "rb") as f:
                self.assertEqual(f.read(), self.read_src("sub/b.bin"))

    def test_new_files_are_checked_with_one_listing(self):
        """Los archivos nuevos se comprueban (tamano y etiqueta para el
        indice) con un listado por carpeta, no con una consulta por archivo
        (un viaje de ida y vuelta mas por archivo); uno que el servidor
        guarda incompleto cuenta como error y se borra."""
        for i in range(20):
            self.w(f"muchos/p{i:02d}.bin", os.urandom(3000 + i))
        with MiniDAV(self.server_root) as dav:
            H = dav.srv.RequestHandlerClass
            seen = []
            put, propfind = H.do_PUT, H.do_PROPFIND

            def count_propfind(h):
                seen.append(h.path)
                return propfind(h)

            def short_put(h):
                if h.path.endswith("p07.bin"):       # el servidor pierde un byte
                    data = h._body()
                    with open(h._path(), "wb") as f:
                        f.write(data[:-1])
                    h._send(201)
                    return None
                return put(h)
            H.do_PROPFIND, H.do_PUT = count_propfind, short_put
            url = dav.url("/data")
            r = run([self.src, url])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("p07.bin: quedo con 3006 bytes y el origen tiene 3007", r.stdout)
            self.assertFalse(os.path.exists(
                os.path.join(self.server_root, "data", "muchos", "p07.bin")))
            per_file = [p for p in seen if p.endswith(".bin")]
            self.assertEqual(per_file, [], seen)
            H.do_PUT = put
            r = run([self.src, url])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("1 copiados, 21 ya estaban al dia", r.stdout)

    def test_auth_required(self):
        with MiniDAV(self.server_root,
                     require_auth=("ana", "cl4ve")) as dav:
            url = dav.url("/data", user="ana", pw="cl4ve")
            r = run([self.src, url])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            # sin credenciales:401 y error claro
            r2 = run([self.src, dav.url("/data")])
            self.assertEqual(r2.returncode, 1)
            self.assertIn("401", r2.stdout + r2.stderr)

    def test_move_fallback_get_put(self):
        # servidor sin MOVE: el cliente debe publicar con GET+PUT. Un archivo
        # NUEVO pequeno se sube con su nombre (no necesita MOVE); sustituir
        # uno que ya existe va por parcial y publicacion
        old = os.path.join(self.server_root, "data", "a.txt")
        os.makedirs(os.path.dirname(old), exist_ok=True)
        with open(old, "wb") as f:
            f.write(b"version anterior, mas larga\n")
        os.utime(old, (1_500_000_000, 1_500_000_000))
        with MiniDAV(self.server_root, disable_move=True) as dav:
            url = dav.url("/data")
            r = run([self.src, url])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(old, "rb") as f:
                self.assertEqual(f.read(), b"contenido de a\n")
            self.assertIn("GET+PUT", r.stdout)
            self.assertEqual([n for _r, _d, ns in os.walk(self.server_root)
                              for n in ns if n.endswith(".cpypart")], [])

    def test_dest_url_pointing_to_file_rejected(self):
        with MiniDAV(self.server_root) as dav:
            with open(os.path.join(self.server_root, "archivo.zip"),
                      "wb") as f:
                f.write(b"x")
            r = run([self.src, dav.url("/archivo.zip")])
            self.assertEqual(r.returncode, 1)
            self.assertIn("carpeta", r.stdout + r.stderr)

    def test_origin_missing(self):
        with MiniDAV(self.server_root) as dav:
            r = run([dav.url("/noexiste"), self.dst])
            self.assertEqual(r.returncode, 1)
            self.assertIn("no existe", r.stdout + r.stderr)

    def test_range_ignored_still_correct(self):
        # servidor que ignora Range: el cliente debe re-descargar entero
        with MiniDAV(self.server_root, ignore_range=True) as dav:
            url = dav.url("/data")
            run([self.src, url])
            dst2 = os.path.join(self.dir, "dst2")
            os.makedirs(dst2)
            part = os.path.join(dst2, "sub", "b.bin.cpypart")
            os.makedirs(os.path.dirname(part), exist_ok=True)
            full = self.read_src("sub/b.bin")
            with open(part, "wb") as f:
                f.write(full[:40_000])
            r = run([url, dst2])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(dst2, "sub", "b.bin"), "rb") as f:
                self.assertEqual(f.read(), full)

    def test_upload_partial_replaced_whole(self):
        # WebDAV no admite PUT por partes: un parcial viejo se reemplaza
        # entero y el resultado debe ser correcto (nunca la "cola").
        with MiniDAV(self.server_root) as dav:
            url = dav.url("/data")
            os.makedirs(os.path.join(self.server_root, "data"),
                        exist_ok=True)
            with open(os.path.join(self.server_root, "data",
                                   "a.txt.cpypart"), "wb") as f:
                f.write(b"PARCIAL-VIEJO")
            r = run([self.src, url])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(self.server_root, "data", "a.txt"),
                      "rb") as f:
                self.assertEqual(f.read(), b"contenido de a\n")
            self.assertIn("entero", r.stdout)

    def test_compare_only(self):
        with MiniDAV(self.server_root) as dav:
            url = dav.url("/data")
            run([self.src, url])
            r = run([self.src, url, "--compare-only"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("2 iguales", r.stdout)

    def test_download_with_range_partial(self):
        self.w("sub/big.bin", os.urandom(2_600_000))
        with MiniDAV(self.server_root) as dav:
            url = dav.url("/data")
            run([self.src, url])
            dst2 = os.path.join(self.dir, "dst2")
            os.makedirs(dst2)
            part = os.path.join(dst2, "sub", "big.bin.cpypart")
            os.makedirs(os.path.dirname(part), exist_ok=True)
            full = self.read_src("sub/big.bin")
            with open(part, "wb") as f:
                f.write(full[:1_300_000])
            r = run([url, dst2, "--block-mb", "1"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(dst2, "sub", "big.bin"), "rb") as f:
                self.assertEqual(f.read(), full)
            self.assertIn("reanudando", r.stdout)


@unittest.skipIf(importlib.util.find_spec("smbclient") is None,
                 "smbprotocol no esta instalado")
class TestSMBExplicitCredentials(unittest.TestCase):
    """Las credenciales llegan a smbprotocol en CADA llamada, con una cache de
    conexiones propia de cada extremo: no dependen de la sesion de Windows,
    ni de unidades mapeadas, ni de una configuracion global compartida."""

    def _fake(self, calls):
        import stat as statmod

        def register_session(server, **kw):
            calls.setdefault("register", []).append((server, kw))

        def stat(path, **kw):
            calls.setdefault("stat", []).append((path, kw))
            st = type("st", (), {})()
            st.st_mode = statmod.S_IFDIR | 0o755
            st.st_size = 0
            st.st_mtime_ns = st.st_atime_ns = 0
            return st
        return register_session, stat

    def test_credentials_port_and_private_cache(self):
        import smbclient
        calls = {}
        reg, st = self._fake(calls)
        with unittest.mock.patch.object(smbclient, "register_session", reg), \
                unittest.mock.patch.object(smbclient, "stat", st):
            info = m.parse_remote("smb://DOMINIO;miguel:clave-secreta@nas:4455/RECURSO/datos")
            fs = m.SMBVFS(info, 30, {"auth": "ntlm"})
        server, kw = calls["register"][0]
        self.assertEqual(server, "nas")
        self.assertEqual(kw["username"], "DOMINIO\\miguel")
        self.assertEqual(kw["password"], "clave-secreta")
        self.assertEqual(kw["port"], 4455)
        self.assertEqual(kw["auth_protocol"], "ntlm")
        self.assertIs(kw["connection_cache"], fs._tls.cache)
        path, skw = calls["stat"][0]
        self.assertEqual(path, "//nas/RECURSO")
        self.assertEqual(skw["username"], "DOMINIO\\miguel")
        self.assertIs(skw["connection_cache"], fs._tls.cache)
        self.assertEqual(fs.base, "//nas/RECURSO/datos")

    def test_two_endpoints_do_not_share_credentials(self):
        import smbclient
        calls = {}
        reg, st = self._fake(calls)
        with unittest.mock.patch.object(smbclient, "register_session", reg), \
                unittest.mock.patch.object(smbclient, "stat", st):
            a = m.SMBVFS(m.parse_remote("smb://ana:1@nas/A"), 30, {})
            b = m.SMBVFS(m.parse_remote("smb://beto:2@nas/B"), 30, {})
        self.assertIsNot(a._tls.cache, b._tls.cache)
        users = [kw["username"] for _s, kw in calls["register"]]
        self.assertEqual(users, ["ana", "beto"])

    def test_no_credentials_means_integrated_login(self):
        import smbclient
        calls = {}
        reg, st = self._fake(calls)
        with unittest.mock.patch.object(smbclient, "register_session", reg), \
                unittest.mock.patch.object(smbclient, "stat", st):
            m.SMBVFS(m.parse_remote("smb://nas/RECURSO"), 30, {})
        _server, kw = calls["register"][0]
        self.assertIsNone(kw["username"])
        self.assertIsNone(kw["password"])

    def test_missing_share(self):
        with self.assertRaises(m.RemoteError):
            m.SMBVFS(m.parse_remote("smb://nas/"), 30, {})


@unittest.skipIf(importlib.util.find_spec("smbclient") is None,
                 "smbprotocol no esta instalado")
class TestSMBErrors(unittest.TestCase):
    """Los errores de smbprotocol se traducen a errores del motor: no
    encontrado, permisos, credenciales y cortes (que se reintentan)."""

    def _fs(self):
        import smbprotocol.exceptions as X
        from smbprotocol.header import NtStatus
        import smbclient
        import smbclient.shutil as smbshutil
        fs = object.__new__(m.SMBVFS)
        fs.smb, fs.smbshutil, fs.X = smbclient, smbshutil, X
        fs._status_names = {v: k for k, v in vars(NtStatus).items()
                            if k.startswith("STATUS_")}
        fs.host, fs.root = "nas", "//nas/R"
        fs._lock, fs._tls, fs._conns = threading.Lock(), threading.local(), []
        fs.drops, fs.io_timeout, fs._busy, fs._wd = 0, 120, {}, "sin vigilante"
        fs._lost, fs._tls.cache = [], m._SMBCache(fs)
        fs._tls.cache.ready = True
        return fs, X, NtStatus

    def test_translation(self):
        fs, X, NT = self._fs()
        e = fs._translate(X.SMBOSError(NT.STATUS_OBJECT_NAME_NOT_FOUND, "x"), "//nas/R/x", 0)
        self.assertIsInstance(e, FileNotFoundError)
        e = fs._translate(X.SMBOSError(NT.STATUS_ACCESS_DENIED, "x"), "//nas/R/x", 0)
        self.assertIsInstance(e, PermissionError)
        e = fs._translate(X.SMBOSError(NT.STATUS_LOGON_FAILURE, "x"), "//nas/R/x", 0)
        self.assertIsInstance(e, PermissionError)
        self.assertIn("credenciales", str(e))
        e = fs._translate(X.SMBOSError(NT.STATUS_OBJECT_NAME_COLLISION, "x"), "//nas/R/x", 0)
        self.assertIsInstance(e, FileExistsError)
        e = fs._translate(X.SMBOSError(NT.STATUS_DISK_FULL, "x"), "//nas/R/x", 0)
        self.assertEqual(e.errno, errno.ENOSPC)
        self.assertFalse(m.is_transient_io_error(e))

    def test_connection_drop_is_transient_and_resets(self):
        fs, X, _NT = self._fs()
        cache = fs._tls.cache
        conn = unittest.mock.Mock(session_table={77: None})
        dict.__setitem__(cache, "nas:445", conn)
        for _ in range(2):                   # (el segundo aviso es del mismo corte)
            e = fs._translate(X.SMBConnectionClosed("cerrada"), "//nas/R/x", (cache, 0))
            self.assertTrue(m.is_transient_io_error(e))
        self.assertFalse(cache.ready)        # la siguiente operacion reconecta
        self.assertEqual((cache.gen, dict(cache), fs._lost), (1, {}, [77]))
        conn.transport.close.assert_called_once()

    def test_reconnecting_names_the_lost_session(self):
        """Al iniciar sesion tras un corte se dice al servidor cual se perdio
        (si la conexion falla, se sigue recordando)."""
        fs, _X, _NT = self._fs()
        fs.kw, fs._lost = {}, [77]
        sent = []

        class Message(dict):
            def __init__(self, *fields):
                self.fields = dict.fromkeys(fields)

        def register(_host, connection_cache, fail=False, **_kw):
            conn = unittest.mock.Mock(session_table={})
            conn.send = sent.append
            connection_cache["nas:445"] = conn
            conn.send(Message("previous_session_id"))
            conn.send(Message("otra"))
            if fail:
                raise ConnectionResetError("cortada")
        for fail, lost in ((True, [77]), (False, [])):
            fs.smb = unittest.mock.Mock(
                register_session=functools.partial(register, fail=fail))
            cache = m._SMBCache(fs)
            with (self.assertRaises(OSError) if fail else contextlib.nullcontext()):
                fs._connect(cache)
            self.assertEqual((fs._lost, cache.ready), (lost, not fail))
            self.assertEqual([dict(x) for x in sent], [{"previous_session_id": 77}, {}])
            sent.clear()

    def test_failed_reconnection_is_retried(self):
        """El servidor no responde al reconectar (VPN caida): smbprotocol da
        un ValueError con el error de red dentro. Es un corte, no un error
        permanente: antes el archivo fallaba a la primera."""
        fs, _X, _NT = self._fs()
        with socket.socket() as s:            # un puerto en el que no escucha nadie
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        fs.host, fs._tls.cache.ready = "127.0.0.1", False
        fs.kw = {"username": "u", "password": "p", "port": port, "connection_timeout": 5}
        with self.assertRaises(OSError) as cm:
            fs._connect()
        self.assertIn("Failed to connect", str(cm.exception))
        self.assertTrue(m.is_transient_io_error(cm.exception))

    def test_paths(self):
        fs, _X, _NT = self._fs()
        self.assertEqual(fs.join("//nas/R", "a\\b", "c.txt"), "//nas/R/a/b/c.txt")
        self.assertEqual(fs.dirname("//nas/R/a/b.txt"), "//nas/R/a")
        self.assertEqual(fs.dirname("//nas/R"), "//nas/R")
        self.assertEqual(fs.display("//nas/R/a"), "smb://nas/R/a")
        self.assertEqual(fs.key("//nas/R/A.TXT"), "//nas/r/a.txt")


@unittest.skipIf(importlib.util.find_spec("paramiko") is None,
                 "paramiko no esta instalado")
class TestSFTPLoginErrors(unittest.TestCase):
    """Que fallos al conectar por SFTP se reintentan: los cortes; una clave
    rechazada, nunca."""

    def _transient(self, exc):
        import paramiko
        fs = object.__new__(m.SFTPVFS)
        fs.paramiko, fs.info, fs.opts = paramiko, {"user": "u", "pw": "p"}, {}
        fs.host, fs.port, fs.timeout = "nas", 22, 5
        client = unittest.mock.Mock()
        client.connect.side_effect = exc
        with self.assertRaises(m.RemoteError) as cm:
            fs._login(client)
        return cm.exception.transient

    def test_what_is_retried(self):
        from paramiko import AuthenticationException as Auth
        for exc, again in (
                (TimeoutError("timed out"), True),
                (Auth("Authentication timeout."), True),
                (Auth("Authentication failed: transport shut down or saw EOF"), True),
                (Auth("Authentication failed."), False)):
            with self.subTest(exc=str(exc)):
                self.assertEqual(self._transient(exc), again)


class TestRetryWakesTheRest(unittest.TestCase):
    def test_when_one_thread_is_back_the_others_try_at_once(self):
        """Un hilo espera su reintento (4 s tras dos fallos); a otro le vuelve
        la conexion haciendo lo mismo y el primero lo intenta ya."""
        tries, up = [], threading.Event()

        def op():
            tries.append(time.monotonic())
            if not up.is_set():
                raise ConnectionResetError("corte")
        with unittest.mock.patch.object(m, "log"):
            t = threading.Thread(target=m.retry_io, daemon=True,
                                 args=(op, threading.Event(), "prueba"))
            t.start()
            while len(tries) < 3:                  # esperas de 1 y 2 s
                time.sleep(0.02)
            up.set()
            m._IO_BACK["otra cosa"] = 1            # esto no le afecta
            t.join(0.6)
            self.assertTrue(t.is_alive())
            m._IO_BACK["prueba"] = 1
            t.join(10)
        self.assertEqual(len(tries), 4)
        self.assertLess(tries[3] - tries[2], 3.5)  # sin eso, 4 s


class TestRemoteBlockEngineHonesty(unittest.TestCase):
    """Los remotos por URL NO usan el motor de bloques (.state): reanudan a
    nivel de archivo con .cpypart. Este test lo garantiza."""

    def test_ftp_upload_leaves_no_state_journal_on_server(self):
        with tempfile.TemporaryDirectory() as td:
            srv = os.path.join(td, "srv")
            os.makedirs(os.path.join(srv, "datos"))
            os.makedirs(os.path.join(td, "dst"))
            with open(os.path.join(srv, "datos", "g.bin"), "wb") as f:
                f.write(os.urandom(1 << 20))
            with MiniFTP(srv) as ftp:
                r = run([ftp.url("/datos", "u", "p"),
                         os.path.join(td, "dst"), "--block-mb", "1"])
            self.assertEqual(r.returncode, 0, r.stdout[-800:])
            leftovers = []
            for _root, _dirs, files in os.walk(srv):
                for fn in files:
                    if fn.endswith((".state", ".cpypart", ".copyresume.lock")):
                        leftovers.append(fn)
            self.assertEqual(leftovers, [],
                             "el servidor no debe recibir diarios de bloques")
            # y el archivo quedo completo
            dst = os.path.join(td, "dst", "g.bin")
            self.assertEqual(os.path.getsize(dst), 1 << 20)


class TestMirrorSafety(unittest.TestCase):
    """--mirror no toca nada en el destino si la copia tuvo errores."""

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.src = os.path.join(self.td, "src")
        self.dst = os.path.join(self.td, "dst")
        os.makedirs(self.src); os.makedirs(self.dst)
        with open(os.path.join(self.src, "ok.txt"), "wb") as f:
            f.write(b"ok")
        with open(os.path.join(self.src, "malo.txt"), "wb") as f:
            f.write(b"x")
        self.extra = os.path.join(self.dst, "extra-no-tocar.txt")
        with open(self.extra, "wb") as f:
            f.write(b"respetar")

    def tearDown(self):
        try:
            os.chmod(os.path.join(self.src, "malo.txt"), 0o644)
        except OSError:
            pass
        shutil.rmtree(self.td, ignore_errors=True)

    @unittest.skipIf(os.name == "nt", "chmod 0 no bloquea en Windows")
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "como root no bloquea")
    def test_mirror_not_applied_when_copy_fails(self):
        os.chmod(os.path.join(self.src, "malo.txt"), 0)
        r = run([self.src, self.dst, "--mirror"])
        self.assertEqual(r.returncode, 1, r.stdout[-500:])
        self.assertIn("No se aplica la limpieza mirror", r.stdout)
        self.assertTrue(os.path.exists(self.extra),
                        "con errores el espejo NO debe mover el extra del destino")


class TestExternalFSLogic(unittest.TestCase):
    """Logica de rutas y nombres de los extremos remotos (sin red)."""

    def test_sftp_paths(self):
        fs = object.__new__(m.SFTPVFS)
        fs.host, fs.port = "srv", 22
        self.assertEqual(fs.join("/pub", "a\\b.txt"), "/pub/a/b.txt")
        self.assertEqual(fs.dirname("/pub/a.txt"), "/pub")
        self.assertEqual(fs.dirname("/a"), "/")
        self.assertEqual(fs.display("/pub/x"), "sftp://srv/pub/x")

    def test_fsend_paths(self):
        d = tempfile.mkdtemp()
        try:
            e = m.FSEnd(m.LOCAL, d)
            e.write_small("sub/x.bin", b"hola")
            self.assertEqual(e.stat("sub/x.bin").size, 4)
            self.assertEqual(e.read_range("sub/x.bin", 1, 2), b"ol")
            self.assertTrue(e.stat("sub").is_dir)
            self.assertIsNone(e.stat("nada"))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
