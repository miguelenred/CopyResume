#!/usr/bin/env python3
# CopyResume (paquetes portables) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
r"""Crea los paquetes portables: CopyResume con su propio Python y con
paramiko, smbprotocol y blake3 dentro, para usarlo sin instalar nada.
Desde cualquier sistema salen los de todos: nada se ejecuta, solo se juntan
los archivos. Necesita la misma version de Python que va dentro (3.13).

Creates the portable packages: CopyResume with its own Python plus paramiko,
smbprotocol and blake3. Any system can build all of them. Run with Python 3.13.

Uso / usage:
    python tests/portable.py CARPETA [windows-x64 linux-x64 ...]
"""
import hashlib
import importlib.util
import io
import marshal
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYTHON, BUILD = "3.13.18", "20261201"
REPO = "astral-sh/python-build-standalone"
# sistema: (nombre de la compilacion, su SHA-256, etiquetas de las librerias).
# manylinux2014: vale desde glibc 2.17 (casi cualquier Linux desde 2014).
TARGETS = {
    "windows-x64": ("x86_64-pc-windows-msvc",
                    "cf57a88854708ab4db73fbc025cad94bc690edf199302e64c6dcad5723417382",
                    ["win_amd64"]),
    "linux-x64": ("x86_64-unknown-linux-gnu",
                  "6b9a3ca15bd1a14613d89ad374d7bd2e020e7a5ac7df2ad0159fd10d8605a182",
                  ["manylinux2014_x86_64"]),
    "linux-arm64": ("aarch64-unknown-linux-gnu",
                    "13df21530cd9a7b6eb08dc9ee3d8a20ddfc68bf4ab8b06c209d026d59a893291",
                    ["manylinux2014_aarch64"]),
    "macos-arm64": ("aarch64-apple-darwin",
                    "268742d897c489ab565f7d6d00079ddf27cf5960abae4901dfb9abe51a774474",
                    ["macosx_11_0_arm64", "macosx_11_0_universal2"]),
    "macos-x64": ("x86_64-apple-darwin",
                  "da5273ffab2c8ea9dcade58c3f9fbf9df8cc43c7838b7d1e65b0a00b8c2e4e06",
                  ["macosx_10_15_x86_64", "macosx_10_15_universal2"]),
}
# Con todo lo que necesitan (pip mira las dependencias del sistema donde se
# ejecuta, no las del paquete: por eso van escritas).
LIBS = {"paramiko": "5.1.0", "smbprotocol": "1.17.0", "blake3": "1.0.12",
        "cryptography": "51.0.1", "cffi": "2.1.1", "pycparser": "3.12",
        "bcrypt": "5.1.0", "pynacl": "1.6.2", "invoke": "3.0.3", "pyspnego": "0.13.0"}
EXTRA = {"windows-x64": {"sspilib": "0.6.0"},
         # las ultimas publicadas para Mac con procesador de 64 bits antiguo
         "macos-x64": {"cryptography": "48.0.1", "bcrypt": "5.0.0"}}
LICENSES = ("bdb", "bzip2", "cpython", "expat", "libedit", "libffi", "liblzma", "libuuid",
            "mpdecimal", "ncurses", "openssl-3", "sqlite", "zlib-ng", "zlib", "zstd")
# De Python no hace falta: lo de compilar, ventanas (tkinter), pruebas y pip.
SKIP = re.compile(
    r"python/(include|libs|tcl|share|Scripts|pythonw\.exe|bin/(?!python3?(\.\d+)?$)"
    r"|lib/(lib|tcl|tk|itcl|thread|pkgconfig)"
    r"|DLLs/(_test|_ctypes_test|tcl|tk)"
    r"|(Lib|lib/python[\d.]+)/(test|idlelib|tkinter|turtledemo|turtle\.py|ensurepip|venv"
    r"|pydoc_data|config-|site-packages/.))"
    r"|.*(/__pycache__|/_tkinter\.)")
# Lanzadores. En Windows, un .exe: el de pip (distlib), que ejecuta el Python de
# su carpeta con lo que lleva pegado detras (un .cmd estropea los argumentos
# con & | % y al parar con Ctrl+C pregunta si se termina el lote).
PIP_EXE = "python/Lib/site-packages/pip/_vendor/distlib/"
EXE_PYTHON = b"#!<launcher_dir>\\python\\python.exe -E -s\r\n"
EXE_MAIN = ("import os, sys\nsys.path[0] = os.path.dirname(os.path.abspath(sys.argv[0]))\n"
            "import cr\n")
SH = ('#!/bin/sh\n'
      'd=$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")\n'
      'exec "$d/python/bin/python3" -E -s "$d/cr.py" "$@"\n')


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


class Package:
    """El .zip (Windows) o .tar.gz (los demas: guarda permisos y enlaces)."""

    def __init__(self, path, folder):
        self.folder = folder
        self.zip = self.tar = None
        if path.endswith(".zip"):
            self.zip = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9)
        else:
            self.tar = tarfile.open(path, "w:gz", compresslevel=9)

    def close(self):
        (self.zip or self.tar).close()

    def add(self, name, data, mode=0o644, link=None):
        name = self.folder + "/" + name
        if self.zip:
            self.zip.writestr(zipfile.ZipInfo(name, time.localtime()[:6]), data,
                              zipfile.ZIP_DEFLATED)
            return
        info = tarfile.TarInfo(name)
        info.mode, info.mtime = mode, int(time.time())
        if link:
            info.type, info.linkname = tarfile.SYMTYPE, link
        else:
            info.size = len(data)
        self.tar.addfile(info, None if link else io.BytesIO(data))

    def add_py(self, name, data, checked=False):
        """El .py y su version compilada, que no depende de la fecha (al
        descomprimir puede cambiar). checked: se compara con el .py (los de
        CopyResume se pueden sustituir por otros mas nuevos)."""
        self.add(name, data)
        try:
            code = compile(data, os.path.basename(name), "exec", dont_inherit=True)
        except (SyntaxError, ValueError):
            return
        base, _, leaf = name.rpartition("/")
        self.add(f"{base}/__pycache__/{leaf[:-3]}.{sys.implementation.cache_tag}.pyc".lstrip("/"),
                 importlib.util.MAGIC_NUMBER + (3 if checked else 1).to_bytes(4, "little")
                 + importlib.util.source_hash(data) + marshal.dumps(code))


def build(target, out, version, licenses):
    triple, sha, tags = TARGETS[target]
    raw = fetch(f"https://github.com/{REPO}/releases/download/{BUILD}/cpython-{PYTHON}%2B{BUILD}"
                f"-{triple}-install_only_stripped.tar.gz")
    if hashlib.sha256(raw).hexdigest() != sha:
        sys.exit(f"{target}: el Python descargado no es el esperado")
    windows = target.startswith("windows")
    folder = f"CopyResume-{version}-{target}"
    path = os.path.join(out, folder + (".zip" if windows else ".tar.gz"))
    minor = PYTHON.rpartition(".")[0]
    pkg = Package(path, folder)
    if not windows:
        pkg.add("copyresume", SH.encode(), 0o755)
    for name in ("CopyResume.py", "cr.py", "LICENSE", "README.md",
                 *("docs/" + n for n in sorted(os.listdir(os.path.join(ROOT, "docs"))))):
        with open(os.path.join(ROOT, name), "rb") as f:
            (pkg.add_py if name == "CopyResume.py" else pkg.add)(
                name, f.read(), *((True,) if name == "CopyResume.py" else ()))
    for name, data in licenses.items():
        pkg.add("python/licenses/" + name, data)
    with tarfile.open(fileobj=io.BytesIO(raw)) as src:
        if windows:
            main_zip = io.BytesIO()
            with zipfile.ZipFile(main_zip, "w") as z:
                z.writestr("__main__.py", EXE_MAIN)
            pkg.add("copyresume.exe", src.extractfile(PIP_EXE + "t64.exe").read() + EXE_PYTHON
                    + main_zip.getvalue())
            pkg.add("python/licenses/LICENSE.distlib.txt",
                    src.extractfile(PIP_EXE + "LICENSE.txt").read())
        for m in src:
            if m.isdir() or SKIP.match(m.name):
                continue
            if m.issym():
                pkg.add(m.name, None, link=m.linkname)
                continue
            data = src.extractfile(m).read()
            if m.name.endswith(".py"):
                pkg.add_py(m.name, data)
            else:
                pkg.add(m.name, data, m.mode)
    site = "python/Lib/site-packages/" if windows else f"python/lib/python{minor}/site-packages/"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "-d", tmp,
                        "--disable-pip-version-check", "--only-binary=:all:",
                        "--python-version", minor, "--implementation", "cp",
                        *(x for t in tags for x in ("--platform", t)),
                        *(f"{k}=={v}" for k, v in {**LIBS, **EXTRA.get(target, {})}.items())],
                       check=True)
        for whl in sorted(os.listdir(tmp)):
            with zipfile.ZipFile(os.path.join(tmp, whl)) as z:
                for name in z.namelist():
                    if name.endswith(".py"):
                        pkg.add_py(site + name, z.read(name))
                    elif not name.endswith("/"):
                        pkg.add(site + name, z.read(name))
    pkg.close()
    return path


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if "%d.%d" % sys.version_info[:2] != PYTHON.rpartition(".")[0]:
        sys.exit(f"Hace falta Python {PYTHON.rpartition('.')[0]} (el que va dentro)")
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(ROOT, "CopyResume.py"), encoding="utf-8") as f:
        version = re.search(r'^__version__ = "(.+)"', f.read(), re.M).group(1)
    licenses = {f"LICENSE.{n}.txt": fetch(f"https://raw.githubusercontent.com/{REPO}/{BUILD}/"
                                          f"LICENSE.{n}.txt") for n in LICENSES}
    with open(os.path.join(out, "SHA256SUMS"), "w", newline="\n") as sums:
        for target in sys.argv[2:] or TARGETS:
            path = build(target, out, version, licenses)
            with open(path, "rb") as f:
                digest = hashlib.sha256(f.read()).hexdigest()
            sums.write(f"{digest}  {os.path.basename(path)}\n")
            print(f"{os.path.basename(path)}: {os.path.getsize(path) / 1048576:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
