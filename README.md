# CopyResume 1.0.0

[Español](#español) · [English](#english)

Proyecto y página oficial / Project and official page:
<http://miguelenred.es/copyresume>

---

## Español

**Copia y sincroniza archivos grandes con reanudación sin pérdidas, y hace
copias de seguridad con historial por bloques. Un solo archivo Python, para
Windows, Linux y macOS.**

- **Reanuda donde se quedó** en todos los protocolos: si se corta la red, la
  VPN o la luz, vuelves a lanzar el mismo comando y sigue.
- **Decide solo cómo copiar** según el tamaño de cada archivo: los pequeños
  muchos a la vez, los grandes por bloques en paralelo y sin parones entre
  uno y el siguiente.
- **`--sync` / `--delta`**: solo reescribe los bloques que cambiaron, también
  en `smb://`, `sftp://`, `ftp://` y `webdav://`.
- **`smb://` con credenciales propias**: funciona aunque tu sesión de Windows
  no esté autenticada en ese recurso (o lo esté con otro usuario).
- **Archivos en uso**: un archivo bloqueado en Windows se copia solo desde una
  instantánea VSS.
- **Progreso legible**: dos líneas que se reescriben en su sitio, el total
  (incluye lo ya copiado antes, así que llega al 100 %, con velocidad y tiempo
  transcurrido y restante, en días si pasa de 24 h) y el archivo en curso con
  lo que está haciendo y su porcentaje. `--log` deja un
  registro con cabecera, resultado y una línea por archivo, listo para
  enviarlo por email.
- **Ctrl+C** para en uno o dos segundos y conserva lo copiado.
- **Copias de seguridad con historial** (`--backup`): por bloques, con
  deduplicación, compresión rápida, retención configurable, paridad de
  recuperación y explorador para ver y extraer cualquier momento.
- **Modo espejo** con cuarentena y detección de archivos movidos (también
  los copiados a medias: siguen donde iban).

### Uso rápido

```text
python CopyResume.py D:\datos \\NAS\datos --sync
python CopyResume.py D:\datos "smb://EMPRESA;ana@nas/copias/datos" --password-file clave.txt --mirror
python CopyResume.py sftp://ana@servidor/origen E:\copia
python CopyResume.py D:\datos \\NAS\historial --backup --keep 30 --keep-monthly 12
python CopyResume.py \\NAS\historial --browse
```

**Arranque más rápido:** `python cr.py` admite lo mismo que
`python CopyResume.py` y arranca antes: Python guarda el script ya compilado
en `__pycache__` y no lo vuelve a compilar mientras no cambie. `cr.py` va en
la misma carpeta que `CopyResume.py`.

### Requisitos e instalación

- Python **3.9 o superior** (probado con 3.9, 3.11 y 3.13).
- **Núcleo sin dependencias** (local, UNC, unidades de red, FTP, WebDAV y
  copias de seguridad). Opcionales:

```text
python -m pip install smbprotocol     # smb://
python -m pip install paramiko        # sftp:// y scp://
python -m pip install blake3          # huellas BLAKE3: --sync/--delta más rápidos
```

**Sin instalar nada**: hay un paquete portátil para cada sistema, con Python y
las tres librerías dentro ([instalación](docs/instalacion.es.md), apartado 2).

`smbprotocol` y `paramiko` solo se importan cuando aparece su esquema; si
falta, el script se detiene **antes de copiar nada** y muestra el comando
exacto. `blake3` se usa sola si está instalada (si no, blake2b; ver el
[manual](docs/manual.es.md), apartado 3).

### Documentación

| Documento | Contenido |
|---|---|
| [docs/manual.es.md](docs/manual.es.md) | Cómo funciona todo, cuándo compensa y cuándo no; copias de seguridad |
| [docs/protocols.es.md](docs/protocols.es.md) | Protocolos, credenciales y librerías |
| [docs/examples.es.md](docs/examples.es.md) | Ejemplos y recomendaciones |
| [docs/instalacion.es.md](docs/instalacion.es.md) | Instalar Python (también portátil) y ejecutar las pruebas |

La ayuda completa también está en `python CopyResume.py --help` y en la
cabecera del script.

### Calidad

- Pruebas: `python -m pytest -q test_CopyResume*.py` (local, FTP y WebDAV con
  mini-servidores, SFTP real, auditoría, copias de seguridad; SMB real con
  las variables `CR_SMB_*`).
- Integración continua en GitHub Actions: Windows, Linux y macOS con Python
  3.9/3.11/3.13, SMB real en los tres sistemas e instantáneas VSS/APFS.
- **No se publica ninguna versión hasta que todo está en verde.**

### Autoría

- **Idea, revisión, pruebas y criterios de calidad: Miguel Sanchez** —
  define cómo se trabaja y cómo debe ser el script.
- Desarrollo asistido por inteligencia artificial.
- Licencia: **Apache 2.0** (ver [LICENSE](LICENSE)). Si clonas o copias el
  proyecto, se agradece (mención voluntaria) el comentario
  `Powered by CopyResume`.

---

## English

**Copies and synchronises big files with lossless resume, and makes
block-level versioned backups. A single Python file for Windows, Linux and
macOS.**

- **Resumes where it stopped** on every protocol: if the network, VPN or
  power drops, run the same command again and it continues.
- **Decides how to copy by itself** from each file's size: small files many
  at once, big ones in parallel blocks with no stall between one and the
  next.
- **`--sync` / `--delta`**: only rewrites changed blocks, also on `smb://`,
  `sftp://`, `ftp://` and `webdav://`.
- **`smb://` with its own credentials**: works even if your Windows session
  is not authenticated on that share (or is with another user).
- **Files in use**: a locked file on Windows is copied automatically from a
  VSS snapshot.
- **Readable progress**: two lines rewritten in place, the total (including
  what was copied before, so it reaches 100 %, with speed and elapsed and
  remaining time, in days over 24 h) and the current file with what it is
  doing and its percentage. `--log` keeps a record with header,
  result and one line per file, ready to send by email.
- **Ctrl+C** stops within a second or two and keeps what was copied.
- **Versioned backups** (`--backup`): block level, with deduplication, fast
  compression, configurable retention, recovery parity and a browser to view
  and extract any point in time.
- **Mirror mode** with quarantine and moved-file detection (half-copied
  ones too: they carry on where they were).

### Quick start

```text
python CopyResume.py D:\data \\NAS\data --sync
python CopyResume.py D:\data "smb://CORP;ana@nas/backups/data" --password-file pass.txt --mirror
python CopyResume.py sftp://ana@server/source E:\copy
python CopyResume.py D:\data \\NAS\history --backup --keep 30 --keep-monthly 12
python CopyResume.py \\NAS\history --browse
```

**Faster start:** `python cr.py` takes the same options as
`python CopyResume.py` and starts sooner: Python keeps the compiled script in
`__pycache__` and only recompiles it when it changes. Keep `cr.py` in the
same folder as `CopyResume.py`.

### Requirements and installation

- Python **3.9 or later** (tested with 3.9, 3.11 and 3.13).
- **Dependency-free core** (local, UNC, mapped drives, FTP, WebDAV and
  backups). Optional:

```text
python -m pip install smbprotocol     # smb://
python -m pip install paramiko        # sftp:// and scp://
python -m pip install blake3          # BLAKE3 block hashes: faster --sync/--delta
```

**Nothing to install**: there is a portable package for every system, with
Python and the three libraries inside
([installation](docs/installation.en.md), section 2).

`smbprotocol` and `paramiko` are only imported when their scheme is used; if
one is missing, the script stops **before copying anything** and shows the
exact command. `blake3` is used automatically when installed (otherwise
blake2b; see the [manual](docs/manual.en.md), section 3).

### Documentation

| Document | Contents |
|---|---|
| [docs/manual.en.md](docs/manual.en.md) | How everything works, when it pays off and when it does not; backups |
| [docs/protocols.en.md](docs/protocols.en.md) | Protocols, credentials and libraries |
| [docs/examples.en.md](docs/examples.en.md) | Examples and recommendations |
| [docs/installation.en.md](docs/installation.en.md) | Installing Python (portable too) and running the tests |

Full help is also in `python CopyResume.py --help` and in the script header.

### Quality

- Tests: `python -m pytest -q test_CopyResume*.py` (local, FTP and WebDAV
  with mini-servers, real SFTP, audit, backups; real SMB with the `CR_SMB_*`
  variables).
- Continuous integration on GitHub Actions: Windows, Linux and macOS with
  Python 3.9/3.11/3.13, real SMB on all three systems and VSS/APFS snapshots.
- **No version is released until everything is green.**

### Authorship

- **Idea, review, testing and quality criteria: Miguel Sanchez** — defines
  how the work is done and what the script must be like.
- Developed with AI assistance.
- License: **Apache 2.0** (see [LICENSE](LICENSE)). If you clone or copy the
  project, a `Powered by CopyResume` mention is appreciated (voluntary).
