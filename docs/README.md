# CopyResume — Documentación / Documentation

[Español](#español) · [English](#english)

Copia y sincronización reanudables por bloques, con modo espejo y copias de
seguridad con historial, para Windows, Linux y macOS.
Resumable block-level copy and sync, with mirror mode and versioned backups,
for Windows, Linux and macOS.

---

## Español

Cada documento enlaza a su versión en inglés:

| Documento | Contenido |
|---|---|
| [manual.es.md](manual.es.md) · [EN](manual.en.md) | Cómo funciona: plan automático, bloques y reanudación, `--delta`, archivos en uso (VSS/APFS), espejo, filtros, progreso, copias de seguridad con historial y recuperación, limitaciones |
| [protocols.es.md](protocols.es.md) · [EN](protocols.en.md) | `smb://` con credenciales propias, `sftp://`/`scp://`, FTP/FTPS, WebDAV: qué hace cada uno y qué librería necesita |
| [examples.es.md](examples.es.md) · [EN](examples.en.md) | Ejemplos de comandos y recomendaciones |
| [instalacion.es.md](instalacion.es.md) · [EN](installation.en.md) | Instalar Python (también portátil), dependencias opcionales, pruebas e integración continua |

Uso rápido:

```text
python CopyResume.py ORIGEN DESTINO [--sync] [--mirror]
python CopyResume.py ORIGEN REPOSITORIO --backup --keep 30
python CopyResume.py REPOSITORIO --browse
python CopyResume.py --help
python -m pytest -q test_CopyResume*.py
```

---

## English

Each document links to its Spanish counterpart:

| Document | Contents |
|---|---|
| [manual.en.md](manual.en.md) · [ES](manual.es.md) | How it works: automatic plan, blocks and resume, `--delta`, files in use (VSS/APFS), mirror, filters, progress, versioned backups and recovery, limitations |
| [protocols.en.md](protocols.en.md) · [ES](protocols.es.md) | `smb://` with its own credentials, `sftp://`/`scp://`, FTP/FTPS, WebDAV: what each does and which library it needs |
| [examples.en.md](examples.en.md) · [ES](examples.es.md) | Example commands and recommendations |
| [installation.en.md](installation.en.md) · [ES](instalacion.es.md) | Installing Python (portable too), optional dependencies, tests and continuous integration |

Quick start:

```text
python CopyResume.py SOURCE DEST [--sync] [--mirror]
python CopyResume.py SOURCE REPOSITORY --backup --keep 30
python CopyResume.py REPOSITORY --browse
python CopyResume.py --help
python -m pytest -q test_CopyResume*.py
```
