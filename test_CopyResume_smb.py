#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (pruebas SMB de integracion) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Pruebas de smb:// contra un servidor SMB REAL (Samba o Windows).

Solo se ejecutan si se definen estas variables (si no, se saltan):
    CR_SMB_URL       p. ej. smb://127.0.0.1:4445/datos
    CR_SMB_USER      usuario del recurso (p. ej. cruser o DOMINIO\\usuario)
    CR_SMB_PASSWORD  su clave (nunca va en la linea de ordenes: se pasa por
                     la variable de entorno COPYRESUME_PASSWORD)

Las credenciales se dan SIEMPRE de forma explicita: la sesion del sistema
que ejecuta las pruebas no tiene por que estar autenticada en el recurso
(en el CI de Windows se crea un usuario local distinto para comprobarlo).
Cada prueba trabaja en una carpeta nueva del recurso y la borra al final.

Ejecutar / run:  python -m pytest test_CopyResume_smb.py -q
Servidor de prueba en Linux: sudo bash tests/smb_server.sh start
"""
import filecmp
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
# Las pruebas de cortar y reanudar cortan la copia a los pocos segundos: el
# diario se anota cada pocos bloques (por defecto, cada 30 s)
os.environ.setdefault("COPYRESUME_COMMIT", "8,10")
SCRIPT = os.path.join(HERE, "CopyResume.py")
URL = os.environ.get("CR_SMB_URL", "").rstrip("/")
USER = os.environ.get("CR_SMB_USER", "")
PASSWORD = os.environ.get("CR_SMB_PASSWORD", "")
ENABLED = bool(URL and USER and importlib.util.find_spec("smbclient"))

_spec = importlib.util.spec_from_file_location("copyresume_smb", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


@unittest.skipUnless(ENABLED, "define CR_SMB_URL, CR_SMB_USER y CR_SMB_PASSWORD "
                              "(y instala smbprotocol) para probar contra un SMB real")
class TestSMBReal(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="tsmb_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.src = os.path.join(self.dir, "src")
        os.makedirs(os.path.join(self.src, "sub", "deep"))
        os.makedirs(os.path.join(self.src, "carpeta_vacia"))
        with open(os.path.join(self.src, "grande.bin"), "wb") as f:
            f.write(os.urandom(40 * 1024 * 1024 + 77))
        for i in range(25):
            with open(os.path.join(self.src, "sub", f"f{i:02d}.txt"), "wb") as f:
                f.write(os.urandom(2000 + i))
        open(os.path.join(self.src, "sub", "deep", "vacio.txt"), "wb").close()
        with open(os.path.join(self.src, "acentos ñ é.txt"), "wb") as f:
            f.write("unicode".encode())
        self.folder = "cr-" + uuid.uuid4().hex[:10]
        self.url = f"{URL}/{self.folder}"
        # diario cada pocos bloques (como en disco local): las pruebas de
        # cortar y reanudar cortan a los pocos segundos
        self.env = dict(os.environ, COPYRESUME_PASSWORD=PASSWORD, COPYRESUME_COMMIT="8,10")
        self.env.pop("COPYRESUME_SRC_PASSWORD", None)
        self.env.pop("COPYRESUME_DST_PASSWORD", None)

    def tearDown(self):
        try:
            fs = self.vfs()
            fs.rmtree(fs.base)
            fs.close()
        except Exception:
            pass

    def vfs(self):
        info = m.parse_remote(self.url)
        info["user"], info["pw"] = USER, PASSWORD
        return m.SMBVFS(info, 30, {})

    def run_cr(self, args, timeout=600, env=None):
        return subprocess.run([sys.executable, SCRIPT] + args
                              + ["--user", USER, "--lines"],
                              capture_output=True, text=True, timeout=timeout,
                              env=env or self.env)

    def assertOK(self, r):
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def download_and_compare(self, url=None):
        back = os.path.join(self.dir, "back-" + uuid.uuid4().hex[:6])
        r = self.run_cr([url or self.url, back, "--sync", "--verify-sha256"])
        self.assertOK(r)
        cmp = filecmp.dircmp(self.src, back, ignore=[".copyresume"])
        diffs = []

        def walk(c):
            diffs.extend(c.left_only + c.right_only + c.diff_files)
            for sub in c.subdirs.values():
                walk(sub)
        walk(cmp)
        self.assertEqual(diffs, [])
        self.assertEqual(sha(os.path.join(self.src, "grande.bin")),
                         sha(os.path.join(back, "grande.bin")))

    def test_leftover_held_by_a_dead_client_does_not_block_its_name(self):
        """El equipo se apago a mitad: el servidor sigue con el parcial
        abierto. Al relanzar se puede crear otro con el mismo nombre."""
        dead, fs = self.vfs(), self.vfs()
        self.addCleanup(fs.close)
        self.addCleanup(dead.close)
        fs.makedirs(fs.base)
        p = fs.join(fs.base, "a.bin" + m.PART)
        held = dead.open(p, "wb")
        held.write(b"viejo")
        held.flush()
        m.remove_free(p, fs)
        with fs.open(p, "wb") as f:
            f.write(b"nuevo")
        with fs.open(p, "rb") as f:
            self.assertEqual(f.read(), b"nuevo")
        held.close()

    def test_sync_asks_the_server_to_write_to_disk(self):
        """flush() solo vacia el bufer de Python: sync() manda SMB2 FLUSH."""
        from smbprotocol.open import SMB2FlushRequest
        fs = self.vfs()
        self.addCleanup(fs.close)
        fs.makedirs(fs.base)
        with fs.open(fs.join(fs.base, "a.bin"), "wb") as f:
            f.write(b"x" * 100_000)
            conn, sent = next(iter(fs._tls.cache.values())), []
            real = conn.send
            conn.send = lambda msg, *a, **kw: (sent.append(type(msg)), real(msg, *a, **kw))[1]
            fs.sync(f)
        self.assertEqual(sent.count(SMB2FlushRequest), 1)

    def test_lost_session_is_closed_before_setting_the_date(self):
        """Un corte del que el servidor no se entera: sigue con el archivo
        abierto. Antes de poner la fecha se cierra esa sesion en el servidor
        (si no, al cerrarla el despues, la cambiaba)."""
        fs = self.vfs()
        self.addCleanup(fs.close)
        fs.makedirs(fs.base)
        p = fs.join(fs.base, "a.bin")
        f = fs.open(p, "wb")
        f.write(b"x" * 100_000)
        f.flush()
        conns = list(fs._tls.cache.values())
        try:
            # (sin cerrar el socket: para el servidor la conexion sigue viva)
            with mock.patch.object(m, "_close_smb_cache", dict.clear):
                fs._reset(f._gen)
            self.assertEqual(len(fs._lost), 1)
            fs._connect()                        # la nueva se encarga de la perdida
            self.assertEqual(fs._lost, [])
            fs.utime(p, 10**18, 10**18)
            with self.assertRaises(Exception):   # el servidor ya la ha cerrado
                f._f.write(b"y" * 100_000)
                f._f.flush()
        finally:
            for c in conns:
                c.transport.close()
        time.sleep(2.5)
        self.assertEqual(fs.stat(p).st_mtime_ns, 10**18)

    def test_upload_uptodate_delta_download(self):
        r = self.run_cr([self.src, self.url, "--sync"])
        self.assertOK(r)
        self.assertIn("28 copiados", r.stdout)
        r = self.run_cr([self.src, self.url])
        self.assertOK(r)
        self.assertIn("0 copiados, 28 ya estaban al dia", r.stdout)
        with open(os.path.join(self.src, "grande.bin"), "r+b") as f:
            f.seek(20 * 1024 * 1024)
            f.write(b"CAMBIO" * 500)
        r = self.run_cr([self.src, self.url, "--sync"])
        self.assertOK(r)
        self.assertIn("huellas de bloques del destino validas", r.stdout)
        self.assertIn("reutilizados", r.stdout)
        self.download_and_compare()

    def test_resume_after_kill(self):
        p = subprocess.Popen([sys.executable, SCRIPT, self.src, self.url, "--sync",
                              "--user", USER, "--lines", "--block-mb", "1",
                              "--threads", "2", "--bwlimit", "6M"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             env=self.env)
        fs = self.vfs()
        state = fs.join(fs.base, "grande.bin.cpypart.state")
        t0 = time.time()
        while time.time() - t0 < 120 and p.poll() is None:
            try:
                with fs.open(state, "rb") as f:
                    if f.read().count(b"\n") > 5:
                        break
            except OSError:
                pass
            time.sleep(0.2)
        p.kill()
        p.wait(timeout=30)
        fs.close()
        r = self.run_cr([self.src, self.url, "--block-mb", "1", "--verify-sha256"])
        self.assertOK(r)
        self.assertIn("reanudando", r.stdout)
        self.assertIn("SHA-256 correcto", r.stdout)
        self.download_and_compare()

    def test_mirror_moves_and_quarantine(self):
        self.assertOK(self.run_cr([self.src, self.url, "--sync"]))
        os.remove(os.path.join(self.src, "sub", "f00.txt"))
        os.makedirs(os.path.join(self.src, "nueva"))
        os.replace(os.path.join(self.src, "grande.bin"),
                   os.path.join(self.src, "nueva", "movido.bin"))
        r = self.run_cr([self.src, self.url, "--mirror"])
        self.assertOK(r)
        self.assertIn("movido en el destino", r.stdout)
        self.assertIn("a cuarentena", r.stdout)
        fs = self.vfs()
        trash = fs.join(fs.base, ".mirror-trash")
        self.assertTrue(fs.isdir(trash))
        self.assertFalse(fs.exists(fs.join(fs.base, "sub", "f00.txt")))
        fs.close()

    def test_half_copy_of_moved_file_with_mirror(self):
        """Copia a medias en SMB de un archivo que se ha movido en el origen:
        al escanear se lee su diario (antes fallaba readline en SMB) y el
        parcial se va con el archivo a su sitio nuevo."""
        p = subprocess.Popen([sys.executable, SCRIPT, self.src, self.url, "--sync",
                              "--block-mb", "1", "--bwlimit", "4M", "--user", USER,
                              "--lines"], env=self.env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fs = self.vfs()
        state = fs.join(fs.base, "grande.bin.cpypart.state")
        t0 = time.time()
        while time.time() - t0 < 120:
            try:
                with fs.open(state, "rb") as f:
                    if len(f.read().splitlines()) > 4:
                        break
            except OSError:
                pass
            time.sleep(0.2)
        p.kill()
        p.wait(timeout=30)
        fs.close()
        os.makedirs(os.path.join(self.src, "nueva"))
        os.replace(os.path.join(self.src, "grande.bin"),
                   os.path.join(self.src, "nueva", "grande.bin"))
        r = self.run_cr([self.src, self.url, "--sync", "--mirror", "--block-mb", "1"])
        self.assertOK(r)
        self.assertIn("copia a medias movida con su archivo", r.stdout)
        self.assertIn("reanudando", r.stdout)
        back = os.path.join(self.dir, "back")
        self.assertOK(self.run_cr([self.url, back, "--sync"]))
        self.assertEqual(sha(os.path.join(self.src, "nueva", "grande.bin")),
                         sha(os.path.join(back, "nueva", "grande.bin")))

    def test_share_root_accepted_for_mirror(self):
        """smb://servidor/recurso (la raiz del recurso) vale con --mirror,
        como \\\\servidor\\recurso: es la carpeta que el usuario eligio."""
        info = m.parse_remote(URL)
        info["user"], info["pw"] = USER, PASSWORD
        fs = m.SMBVFS(info, 30, {})
        try:
            self.assertFalse(m._is_fs_root(fs, fs.base))
        finally:
            fs.close()

    def test_smb_to_smb_and_lock(self):
        self.assertOK(self.run_cr([self.src, self.url, "--sync"]))
        other = self.url + "-copia"
        try:
            r = self.run_cr([self.url, other, "--sync"])
            self.assertOK(r)
            self.download_and_compare(other)
            # bloqueo de OTRO equipo en el destino: no se pisa
            fs = self.vfs()
            lock = fs.join(fs.base, ".copyresume.lock")
            with fs.create_excl(lock) as f:
                f.write(b'{"host": "otro-equipo", "pid": 1, "start": "x"}')
            fs.close()
            r = self.run_cr([self.src, self.url])
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("otra copia en marcha", r.stdout)
        finally:
            try:
                info = m.parse_remote(other)
                info["user"], info["pw"] = USER, PASSWORD
                o = m.SMBVFS(info, 30, {})
                o.rmtree(o.base)
                o.close()
            except Exception:
                pass

    def test_bad_password_and_credentials_sources(self):
        env = dict(self.env, COPYRESUME_PASSWORD="clave-mala")
        r = self.run_cr([self.src, self.url], env=env, timeout=120)
        self.assertEqual(r.returncode, 1)
        self.assertIn("credenciales", r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        # clave desde archivo, sin variable de entorno
        pf = os.path.join(self.dir, "clave.txt")
        with open(pf, "w", encoding="utf-8") as f:
            f.write(PASSWORD + "\n")
        env = {k: v for k, v in self.env.items() if not k.startswith("COPYRESUME_")}
        r = self.run_cr([self.src, self.url, "--sync", "--password-file", pf], env=env)
        self.assertOK(r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
