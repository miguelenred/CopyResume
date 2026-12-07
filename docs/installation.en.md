# Installation / How to get Python

🇪🇸 [Versión en español](instalacion.es.md)

CopyResume needs **Python 3.9 or later**. The core (local copies, UNC, mapped
drives, FTP, WebDAV and backups) **needs no external library**. Only two
protocols use an optional one, and a third one, also optional, makes copies
faster:

```text
python -m pip install smbprotocol     # smb:// (with its own credentials)
python -m pip install paramiko        # sftp:// and scp://
python -m pip install blake3          # BLAKE3 block hashes: faster --sync/--delta
```

## 1. Download Python (normal installer)

1. Go to <https://www.python.org/downloads/> and press the yellow
   **Download Python 3.x.y** button (it detects your system).
2. **Windows**: run `python-3.x.y-amd64.exe`.
   - Tick **"Add python.exe to PATH"** on the first screen.
   - If you like the `py` launcher, leave it ticked as well.
   - Avoid the Windows store alias: if typing `python` opens the store, go
     to *Settings → Apps → App execution aliases* and turn off the
     **"App Installer / python.exe"** aliases.
3. **macOS**: install the `.pkg` from the official page. If you get an
   "unidentified developer" warning, go to *Settings → Privacy & Security*
   and press **Open Anyway**.
4. **Linux**: use your distribution's package manager, e.g.
   `sudo apt install python3` (Debian/Ubuntu), `sudo dnf install python3`
   (Fedora) or `sudo pacman -S python` (Arch). Check with `python3 --version`.

Check in a terminal (Windows: *Command Prompt* or PowerShell):

```text
python --version        # on some Linux/macOS systems it is:
python3 --version
```

It must print `Python 3.9.x` or later.

## 2. Portable Python (nothing to install)

Useful on a USB stick or on machines without install permissions.

### Portable CopyResume (the easiest way)

The project's *Releases* page has one package per system with everything
inside: CopyResume, Python and the `paramiko`, `smbprotocol` and `blake3`
libraries. Unpack it and it works.

| System | Package |
|---|---|
| 64-bit Windows 10/11 | `CopyResume-1.0.0-windows-x64.zip` |
| 64-bit Linux (glibc 2.17 or later) | `CopyResume-1.0.0-linux-x64.tar.gz` |
| 64-bit ARM Linux | `CopyResume-1.0.0-linux-arm64.tar.gz` |
| macOS with an ARM processor (M series) | `CopyResume-1.0.0-macos-arm64.tar.gz` |
| macOS with an x64 processor (older ones) | `CopyResume-1.0.0-macos-x64.tar.gz` |

```text
copyresume.exe D:\data \\NAS\data --sync       # Windows
./copyresume /home/ana/data /mnt/nas/data      # Linux and macOS
```

- It takes the same options as `python CopyResume.py`.
- **macOS** blocks unsigned files downloaded with the browser. Unblock it
  once, in the folder where you unpacked it:
  `xattr -dr com.apple.quarantine CopyResume-1.0.0-macos-*`
- `SHA256SUMS` has the hash of every package, to check the download.
- To update, replace `CopyResume.py` with the new one.
- `python tests/portable.py FOLDER` builds them again (with Python 3.13).

### Windows (embeddable package)

1. On the Python downloads page, open the version you want and download the
   **"Windows embeddable package (64-bit)"** ZIP (e.g.
   `python-3.12.x-embed-amd64.zip`).
2. Unzip it into a folder, for example `C:\Python312\`.
3. Use it like this (from a terminal in that folder, or with the full path):

```text
C:\Python312\python.exe CopyResume.py D:\data E:\copy
```

Notes on the embeddable package:

- **Nothing else is needed for the CopyResume core.**
- It ships without pip and with `import site` disabled. To use `smb://` or
  `sftp://`: edit `python312._pth` (the name includes the version), remove the
  `#` from the `#import site` line, save and then:

```text
C:\Python312\python.exe -c "import urllib.request as u; u.urlretrieve('https://bootstrap.pypa.io/get-pip.py', 'get-pip.py')"
C:\Python312\python.exe get-pip.py
C:\Python312\python.exe -m pip install smbprotocol paramiko
```

### Linux / macOS (portable build)

- Simple option: download the official source
  <https://www.python.org/downloads/source/> and build it into your folder
  (`./configure --prefix=$HOME/python-portable && make && make install`);
  binary at `$HOME/python-portable/bin/python3`.
- Prebuilt portable option: the community project
  **python-build-standalone** (GitHub `astral-sh/python-build-standalone`)
  provides packages that run after unpacking, with no installation.

## 3. How to use CopyResume with Python

Save `CopyResume.py` and `cr.py` in the same folder. In a terminal:

```text
cd C:\your\folder          # or cd ~/your/folder
python CopyResume.py --help
```

Real examples in [examples.en.md](examples.en.md):

```text
python CopyResume.py D:\data \\NAS\data --sync
python CopyResume.py D:\data \\NAS\history --backup --keep 30
```

**Faster start:** `python cr.py` takes the same options as
`python CopyResume.py`, but Python keeps the compiled script in
`__pycache__` (next to it) and only recompiles it when it changes.
Measured on this machine (copying an empty folder, median of 21):
`python CopyResume.py` 0.28 s and 0.28 s of CPU; `python cr.py` 0.13 s and
0.13 s of CPU (the Windows copy command, 0.02 s; Python doing nothing, 0.04 s). If the folder
is not writable, `cr.py` still works but compiles every time.

```text
python cr.py D:\data \\NAS\data --sync
```

On Linux/macOS, if `python` does not exist, use `python3`:

```text
python3 CopyResume.py /photos /mnt/nas/photos
```

## 4. Full dependency list

**Core (local, UNC, mounted SMB, FTP, WebDAV, backups): no dependencies.**

Optional, one per remote scheme:

```text
python -m pip install smbprotocol     # smb://
python -m pip install paramiko        # sftp:// and scp://
```

Optional, for speed with `--sync` and `--delta`:

```text
python -m pip install blake3
```

With it, the hash of every block (used by `--sync`, `--delta` and
`--verify-final`; a plain copy does not compute it) is computed with
**BLAKE3**, which uses the CPU's vector instructions and is several times
faster than blake2b, the one Python ships. It shows with fast disks; over a
network it does not (the network is the limit). Nothing to switch on: when
installed it is used automatically, and the first line of every run says so
(`Huellas: BLAKE3`). When it is missing, a copy with `--sync` or `--delta`
and big files reminds you once with the command to install it, and
`python CopyResume.py --version` says which one is used. Install it with the
**same** Python that runs the script. Details in [manual.en.md](manual.en.md),
section 3.

All at once:

```text
python -m pip install smbprotocol paramiko blake3
```

`smbprotocol` and `paramiko` are only imported when their scheme appears in
the command; if one is missing, the script stops **before copying anything**
and gives the exact command. Per-protocol details in
[protocols.en.md](protocols.en.md).

## 5. Running the tests (optional)

```text
python -m pip install pytest paramiko smbprotocol blake3
python -m pytest -q test_CopyResume.py test_CopyResume_remote.py test_CopyResume_sftp.py test_CopyResume_audit.py test_CopyResume_backup.py test_CopyResume_audit2.py test_CopyResume_audit3.py
```

| File | What it tests |
|---|---|
| `test_CopyResume.py` | Local copies, resume, delta, mirror, filters |
| `test_CopyResume_remote.py` | In-process FTP and WebDAV mini-servers |
| `test_CopyResume_sftp.py` | Real SFTP server with paramiko |
| `test_CopyResume_audit.py` | Audit regressions (locks, links, VSS...) |
| `test_CopyResume_backup.py` | Backups on every protocol, corruption and salvage |
| `test_CopyResume_audit2.py` | Final audit regressions (backups, FTP/WebDAV, local engine, credentials) |
| `test_CopyResume_audit3.py` | External audit regressions: Ctrl+C and retries, progress and log, filters, safe restore, parity, delta and overlapped big files |
| `test_CopyResume_smb.py` | Against a real SMB server |

Tests that need something that is not there (paramiko, an SMB server,
administrator rights) skip themselves. Each file can also run on its own:
`python test_CopyResume.py`.

### Against a real SMB server

Set `CR_SMB_URL`, `CR_SMB_USER` and `CR_SMB_PASSWORD`, then:

```text
python -m pytest -v test_CopyResume_smb.py test_CopyResume_backup.py -k SMB
```

On Linux/macOS, `tests/smb_server.sh` starts a test Samba (port 4445, share
`datos`):

```text
sudo CR_SMB_USER=cruser CR_SMB_PASSWORD='APassword.123' bash tests/smb_server.sh start /tmp/cr-smb 4445
CR_SMB_URL=smb://127.0.0.1:4445/datos CR_SMB_USER=cruser CR_SMB_PASSWORD='APassword.123' python3 -m pytest -v test_CopyResume_smb.py
```

### Measuring the speed on your network

`tests/medir_velocidad.py` copies the same file (or folder) to the same
destination with several settings and tells which is fastest; with `--viejo`
it also compares against another copy script. It works in a subfolder
`DEST/_medicion_xxxx` that it deletes at the end (nothing else is touched):

```text
python tests\medir_velocidad.py D:\image.iso \\NAS\tests --hilos 4,8 --pasadas 2
```

### Continuous integration

`.github/workflows/ci.yml` runs everything on GitHub Actions: Windows, Linux
and macOS with Python 3.9, 3.11 and 3.13; without the optional libraries (the
core keeps working); real SMB on all three systems (on Windows, with a local
user and share created for the test, on which the machine session is **not**
authenticated); real VSS with a locked file and an APFS snapshot. No version
is released until everything is green.

## 6. Common problems

| Symptom | Fix |
|---|---|
| `'python' is not recognized` | Add Python to PATH (installer) or use `python3` / the full path |
| Typing `python` opens the Windows store | Turn off the app execution aliases (step 1) |
| File in use or locked warning | On Windows run as administrator: the VSS snapshot is used automatically (see [manual.en.md](manual.en.md), section 5) |
| `SyntaxError` | Your Python is older than 3.9: upgrade |
| `necesita la libreria 'smbprotocol'` (or `'paramiko'`) | Install it with the **same** Python that runs the script: `python -m pip install smbprotocol` |
| SMB: wrong password or access denied | Check the user (`DOMAIN\user`) and password: `smb://` does not use the Windows session, it needs credentials |
| SFTP: server key differs | The server changed its key (or someone is impersonating it): verify and fix `~/.ssh/known_hosts` |
