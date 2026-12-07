# Ejemplos y recomendaciones

🇺🇸 [English version](examples.en.md)

Todos los ejemplos usan `python` (en muchos Linux/macOS es `python3`).
La ayuda de cada opción: `python CopyResume.py --help`.

**No hace falta ajustar nada para ir rápido**: CopyResume mira el tamaño de
cada archivo y el tipo de destino y decide solo (archivos pequeños muchos a la
vez, grandes por bloques en paralelo, más hilos si el destino es de red). Las
opciones de rendimiento están para casos especiales.

## 1. Básicos

```text
# copia simple (reanudable) de una carpeta
python CopyResume.py D:\datos E:\backup\datos

# simular sin tocar nada (imprescindible antes de un espejo)
python CopyResume.py D:\datos E:\backup\datos --dry-run

# espejo: el destino queda igual que el origen (sobrantes a cuarentena,
# archivos movidos/renombrados se mueven en vez de copiarse otra vez)
python CopyResume.py D:\datos E:\backup\datos --mirror

# sincronizar: crear destino si falta y copiar solo diferencias (activa --delta)
python CopyResume.py D:\datos E:\backup\datos --sync --mirror

# preguntar antes de sustituir
python CopyResume.py D:\datos E:\backup\datos --ask

# solo listar diferencias, sin copiar
python CopyResume.py D:\datos E:\backup\datos --compare-only
```

Si se corta (red, VPN, apagado, Ctrl+C), **vuelve a lanzar el mismo
comando**: sigue donde estaba, sin perder lo copiado.

## 2. Archivos grandes

```text
# máquinas virtuales, bases de datos, vídeos: solo lo que cambió
python CopyResume.py D:\vm \\NAS\vm --sync

# un solo archivo enorme, comprobado al final con SHA-256
python CopyResume.py C:\vm\disco.img \\NAS\vm --verify-sha256

# VPN muy inestable: bloques más pequeños (los cortes se esperan solos)
python CopyResume.py D:\datos \\NAS\datos --block-mb 4
```

| Opción | Cuándo |
|---|---|
| `--sync` / `--delta` | El archivo ya está en el destino y cambia poco: solo se reescriben los bloques distintos. La segunda vez ni se relee el destino (huellas en `DESTINO/.copyresume`) |
| `--block-mb 4` | Red que se corta mucho: se repite menos tras cada corte (por defecto 16 MB) |
| `--threads 12` | VPN con mucha latencia: más bloques en paralelo (por defecto 8 en `smb://`/`sftp://` y 4 en rutas UNC) |
| `--verify-sha256` | Un archivo de GB merece la comprobación final completa |
| `--max-retry-min 120` | Rendirse a las 2 horas de corte (sin ella, espera sin límite a que vuelva el servidor) |

**Cuándo NO usar `--delta`**: si casi todo el archivo cambia o se insertan
datos en medio (desplaza todos los bloques). Aun así, si detecta que casi
todo es distinto, deja de comparar y escribe directamente.

## 3. Muchos archivos pequeños

```text
python CopyResume.py C:\fotos \\NAS\fotos --mirror
```

El plan automático ya los copia muchos a la vez (8 con destino de red) y el
destino se escanea una sola vez. Con decenas de miles de archivos por una
red con latencia puedes subirlo:

```text
python CopyResume.py C:\fotos \\NAS\fotos --mirror --file-threads 32
```

## 4. Remotos con credenciales propias

```text
# SMB sin estar autenticado en Windows (necesita: python -m pip install smbprotocol)
python CopyResume.py D:\datos "smb://EMPRESA;ana@nas/copias/datos" --password-file clave.txt
python CopyResume.py D:\datos smb://nas/copias/datos --user "EMPRESA\ana" --ask-password

# SFTP con clave SSH (necesita: python -m pip install paramiko)
python CopyResume.py D:\datos sftp://ana@servidor/copias/datos --ssh-key C:\Users\ana\.ssh\id_ed25519 --sync

# descargar de un SMB a local, reanudable por bloques
python CopyResume.py smb://nas/copias/vm D:\restaurado --user ana --ask-password

# remoto a remoto con usuarios distintos
python CopyResume.py smb://nas/datos sftp://copias@remoto/datos --src-user ana --src-password-file a.txt --dst-password-file b.txt

# FTP y WebDAV (sin librerías)
python CopyResume.py D:\datos ftpes://copias@ftp.ejemplo.com/datos --password-file clave.txt --sync
python CopyResume.py D:\fotos davs://ana@nube.ejemplo.com/remote.php/dav/files/ana/fotos --ask-password

# tarea programada sin la clave en el comando
set COPYRESUME_PASSWORD=...        (o export en Linux/macOS)
python CopyResume.py D:\datos smb://copias@nas/datos --sync --lines --log C:\logs\copia.log
```

Detalles y orden de búsqueda de las credenciales en
[protocols.es.md](protocols.es.md).

## 5. Copias de seguridad con historial

```text
# copia diaria: guarda las 30 últimas y una por mes del último año
python CopyResume.py D:\datos \\NAS\historial --backup --keep 30 --keep-monthly 12

# también a un repositorio remoto
python CopyResume.py D:\datos smb://nas/historial --backup --user ana --password-file clave.txt

# ver qué copias hay
python CopyResume.py \\NAS\historial --list

# ver cómo estaba todo en una fecha (+ nuevo, * cambiado; lo borrado ya no sale)
python CopyResume.py \\NAS\historial --show --at 2026-11-30
python CopyResume.py \\NAS\historial --show --at -2 --path docs --depth 2

# extraer una carpeta o un archivo de la penúltima copia
python CopyResume.py \\NAS\historial D:\recuperado --restore --at -2 --path docs/contrato.pdf

# extraer todo de la copia 5
python CopyResume.py \\NAS\historial D:\recuperado --restore --at 5

# explorar, marcar y extraer de forma interactiva
python CopyResume.py \\NAS\historial --browse

# poda manual y comprobación mensual (relee todo)
python CopyResume.py \\NAS\historial --prune --keep 7 --keep-weekly 4 --keep-monthly 12
python CopyResume.py \\NAS\historial --check --verify-sha256

# si algo se dañó: reparar, y rescatar bloques del origen actual
python CopyResume.py \\NAS\historial --check --repair --repair-from D:\datos
```

En el explorador (`--browse`): número = entrar en una carpeta, `..` = subir,
`m 3,5` = marcar, `u 3` = desmarcar, `a` = marcar todo, `l` = ver marcados,
`x D:\recuperado` = extraer, `c` = otra copia, `q` = salir.

## 6. Verificación y comparación

```text
# comprobar SHA-256 de todo lo que parecía al día (lento, para cambios raros)
python CopyResume.py D:\datos E:\datos --verify-existing-sha256

# comparar solo por tamaño (ignora fechas distintas)
python CopyResume.py D:\datos E:\datos --size-only

# no sobrescribir si el destino es más reciente
python CopyResume.py D:\datos E:\datos --update
```

## 7. Filtros

```text
python CopyResume.py D:\proy E:\backup --exclude "*.tmp" --exclude "*.log"
python CopyResume.py D:\proy E:\backup --include "*.pdf" --include "*.docx"
python CopyResume.py D:\proy E:\backup --exclude "re:(^|/)node_modules/"
python CopyResume.py D:\proy E:\backup --filter-file filtros.txt
```

`filtros.txt` (una regla por línea; se admiten comentarios):

```text
include *.pdf
exclude re:(^|/)\.git/
exclude *.tmp     # temporales
```

Los filtros valen igual con `--backup`.

## 8. Archivos en uso / bloqueados

```text
# Windows (como administrador): nada que añadir; un archivo bloqueado
# (un correo abierto, el disco de una VM en marcha...) se copia desde VSS solo
python CopyResume.py C:\datos D:\copia

# imagen coherente de TODO el origen en un instante
python CopyResume.py C:\datos D:\copia --snapshot always

# macOS: instantánea APFS (sudo); si no se puede, copia directamente
sudo python3 CopyResume.py /Users/ana/proy /Volumes/backup/proy --snapshot always

# Linux + consistencia total (root): congelar el FS durante cada archivo
sudo python3 CopyResume.py /var/datos /mnt/backup --fs-freeze
```

## 9. Nombres que solo cambian mayúsculas (SMB)

```text
python CopyResume.py /origen \\NAS\destino
# -> ERROR: nombres que solo distinguen mayusculas/minusculas...
#    - Foto.jpg  <->  foto.jpg
#    (no se toca nada; renombra o usa --ignore-name-collisions si el
#     destino distingue mayusculas)
```

## 10. Desbloquear y mantenimiento

```text
# ignorar un bloqueo de OTRO equipo (solo si estás seguro de que nadie copia)
python CopyResume.py D:\datos E:\datos --force-unlock

# conservar los restos de copias anteriores (no limpiar .cpypart huérfanos)
python CopyResume.py D:\datos E:\datos --no-cleanup

# registro en archivo con fecha y hora
python CopyResume.py D:\datos E:\datos --log E:\copia.log --lines
```

## 11. Tabla rápida: ¿qué combino?

| Escenario | Comando base |
|---|---|
| Sincronizar carpetas con archivos grandes | `--sync` (y `--mirror` si quieres quitar sobrantes) |
| Un archivo enorme por una VPN inestable | `--sync --block-mb 4 --verify-sha256` |
| Recurso SMB con otro usuario | `smb://DOMINIO;usuario@servidor/recurso/ruta --password-file clave.txt` |
| Historial de versiones | `--backup --keep 30 --keep-monthly 12` |
| Recuperar un archivo de hace una semana | `--restore --at AAAA-MM-DD --path ruta/archivo` |
| Sustituir avisando | `--ask` |
| Solo mirar qué cambiaría | `--dry-run` o `--compare-only` |
