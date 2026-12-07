# Protocolos, credenciales y librerías

🇺🇸 [English version](protocols.en.md)

## Resumen: qué necesita cada protocolo

| Protocolo | ¿Lo trae Python? | Motor | Reanudación | `--delta` |
|---|---|---|---|---|
| Local, UNC, unidad o montaje de red | ✅ | Bloques en paralelo + diario | Por bloques | ✅ |
| **SMB2/3** (`smb://`, `smb2://`, `smb3://`) | ❌ **`smbprotocol`** | Bloques en paralelo, una conexión por hilo | Por bloques | ✅ |
| **SFTP** (`sftp://`) / **SCP** (`scp://`, por SFTP) | ❌ **`paramiko`** | Bloques en paralelo, un canal por hilo | Por bloques | ✅ |
| **FTP** (`ftp://`), **FTPS** (`ftps://` implícito, `ftpes://` explícito) | ✅ (`ftplib`) | Flujo por archivo, varios a la vez | Sin pérdidas (`REST`/`APPE`) | ✅ (`REST`+`STOR`) |
| **WebDAV** (`webdav://`, `dav://`, `webdavs://`, `davs://`) | ✅ (`http.client`) | Flujo por archivo, varios a la vez | Descargas siempre; subidas si el servidor admite actualización parcial | ✅ (misma condición) |

**El script funciona sin ninguna dependencia externa mientras no uses un
protocolo que la necesite.** La librería solo se importa al usar ese esquema:

```text
python -m pip install smbprotocol    # para smb://
python -m pip install paramiko       # para sftp:// y scp://
```

Si falta, CopyResume **no copia nada**, sale con error y muestra ese comando.
Lo demás (local, FTP, WebDAV) sigue funcionando igual.

Todos los protocolos sirven como **origen o destino** (también remoto a
remoto, por ejemplo `smb://` → `sftp://`) y como **repositorio de copias de
seguridad** (`--backup`).

## 1. URLs

```text
smb://[DOMINIO;]usuario[:clave]@servidor[:puerto]/RECURSO/ruta
sftp://usuario[:clave]@servidor[:puerto]/ruta
scp://usuario[:clave]@servidor/ruta          # viaja por SFTP
ftp://usuario[:clave]@servidor[:puerto]/ruta
ftps://...                                   # TLS implícito (990)
ftpes://...                                  # TLS explícito (AUTH TLS)
webdav://usuario[:clave]@servidor/ruta       # http  (también dav://)
webdavs://usuario[:clave]@servidor/ruta      # https (también davs://)
```

- Puertos por omisión: SMB 445, SFTP 22, FTP 21, FTPS 990, WebDAV 80/443.
- En `smb://` el **primer tramo de la ruta es el recurso compartido**.
- Caracteres especiales en la clave de la URL (`: / @ # ? %`): codifícalos
  (`p%40ss` = `p@ss`) o, mejor, usa `--password-file`.

## 2. Credenciales

La clave **nunca** aparece en la salida ni en `--log` (solo
`esquema://servidor/ruta (usuario ...)`). Se busca en este orden:

1. La propia URL (`usuario:clave@`).
2. `--src-user` / `--src-password` / `--src-password-file` (origen) y
   `--dst-user` / `--dst-password` / `--dst-password-file` (destino): para
   remoto a remoto con usuarios distintos.
3. `--user` / `--password` / `--password-file` (los dos extremos).
4. Variables de entorno `COPYRESUME_SRC_PASSWORD`, `COPYRESUME_DST_PASSWORD`
   o `COPYRESUME_PASSWORD`.
5. Pregunta por teclado sin eco: con `--ask-password`, y siempre en SMB si
   hay usuario y no clave en una consola interactiva.

`--password` queda visible en la lista de procesos del equipo: para tareas
programadas usa `--password-file` (primera línea del archivo) o la variable.

### SMB con credenciales propias (aunque Windows no esté autenticado)

`smb://` abre **su propia conexión** con las credenciales que le des. No usa
la sesión de Windows, ni las unidades mapeadas, ni el administrador de
credenciales, así que:

- funciona aunque tu sesión de Windows **no esté autenticada** en ese
  recurso (o el equipo no esté en el dominio);
- funciona aunque Windows ya esté conectado a ese servidor **con otro
  usuario** (sin el error 1219 de "varias conexiones con distintos usuarios");
- se comporta igual en Windows, Linux y macOS.

```text
python CopyResume.py D:\vm "smb://EMPRESA;ana@nas/copias/vm" --password-file clave.txt
python CopyResume.py D:\vm smb://nas/copias/vm --user "EMPRESA\ana" --ask-password
python CopyResume.py smb://nas/datos smb://nas2/datos --src-user ana --dst-user copias --ask-password
```

- Usuario de dominio: `DOMINIO;usuario` en la URL, o `DOMINIO\usuario` /
  `usuario@dominio` en `--user`.
- `--smb-auth negotiate|ntlm|kerberos` (por defecto `negotiate`);
  `--smb-encrypt` exige cifrado SMB3.
- Sin usuario: Kerberos / inicio de sesión integrado si el sistema lo tiene.

### SFTP

- Clave de usuario o claves SSH: `--ssh-key ARCHIVO`, el agente SSH o
  `~/.ssh/id_*`.
- La huella del servidor se comprueba con `~/.ssh/known_hosts`: un servidor
  nuevo se acepta y se anota; una huella **distinta** se rechaza (posible
  suplantación).

## 3. Cómo funciona cada protocolo

### SMB y SFTP: el mismo motor que en local

- Bloques en paralelo (`--threads`) y archivos pequeños a la vez
  (`--file-threads`); en SMB **cada hilo tiene su propia conexión** y en SFTP
  su propio canal (como mucho 8 por conexión SSH, para no chocar con el límite
  de sesiones del servidor; si hacen falta más, se abren más conexiones), con
  escrituras y lecturas en tubería (mucho más rápido con latencia alta).
- Los nombres que envía el servidor se validan: uno con `..`, separadores o
  una ruta absoluta se ignora (no puede escribir fuera del destino).
- Diario de bloques y **reanudación por bloques**, `--delta` con huellas,
  espejo con detección de movidos y bloqueo del destino (que también protege
  frente a otros equipos y ve al empezar si otra copia trabaja en una
  carpeta que contiene el destino o dentro de él).
- Si la conexión se corta, se rehace sola y se reintenta.
- "Está al día": tamaño y fecha (SMB guarda fechas exactas; SFTP en
  segundos).
- Errores claros: clave incorrecta, recurso inexistente, sin permisos, disco
  lleno, huella SSH cambiada.

### FTP / FTPS / FTPES

| Aspecto | Comportamiento |
|---|---|
| Concurrencia | Varios archivos a la vez, cada uno con su conexión (`--file-threads`; por defecto 4, y 8 si un lado tarda 10 ms o más). Si el servidor admite menos conexiones, se usan las que acepte |
| Subida | Parcial `.cpypart` + `REST`/`APPE`. Un archivo grande se reanuda si su ficha dice que es la misma versión del origen y el **final** de lo ya subido coincide; uno pequeño (hasta `--block-mb`) se vuelve a subir entero. Nunca se mezclan versiones |
| Descarga | `REST` + `RETR` |
| `--delta` | Reescribe solo los bloques distintos con `REST`+`STOR`; si el servidor recorta el archivo, sigue subiendo desde ahí. Cada bloque reescrito se comprueba releyendo su final. Un delta cortado se reanuda; si el origen volvió a cambiar, o el servidor no admite `REST`, ese archivo se sube entero (nunca se añade nada al final por error) |
| Fechas | Se conservan con `MFMT`; si el servidor no lo tiene, un índice en `DESTINO/.copyresume` recuerda qué versión del origen hay |
| Servidor | Debe tener `SIZE` y `NLST`; si no, avisa y no copia |
| `--mirror` | Sí, con cuarentena en el servidor (los movidos se vuelven a subir y las carpetas sobrantes se quedan vacías). Si una carpeta del origen no se puede listar, es un error y su copia no se toca |

### WebDAV

| Aspecto | Comportamiento |
|---|---|
| Concurrencia | Varios archivos a la vez, cada uno con su conexión (`--file-threads`; por defecto 4, y 8 si un lado tarda 10 ms o más) |
| Descarga | `Range` (reanudable); si el servidor lo ignora, se vuelve a descargar |
| Subida reanudable y `--delta` | Si el servidor admite actualización parcial: `PATCH` con `X-Update-Range` o `PUT` con `Content-Range`. Si no, cada archivo se sube entero |
| Publicación | `MOVE` con `Overwrite: T`; si el servidor no lo admite, `GET`+`PUT` |
| Carpetas | `MKCOL` al vuelo |
| `--mirror` | Sí, con cuarentena en el servidor |

### Todos

- `--dry-run`, `--compare-only`, `--ask`, `--size-only`,
  `--verify-sha256` y `--verify-existing-sha256` funcionan con todos.
  `--update` necesita fechas fiables en el destino: local, SMB, SFTP o un FTP
  con `MFMT`.
- Un archivo bloqueado de un origen local en Windows se lee de una
  instantánea VSS también cuando el destino es FTP/WebDAV.
- Con un destino FTP/WebDAV, DESTINO es siempre una carpeta (se crea si no
  existe).
- No se copian permisos, propietarios ni ACL.
- FTP y WebDAV no tienen bloqueo exclusivo real en el servidor: no lances
  dos copias a la vez hacia el mismo destino FTP/WebDAV.
- `--fs-freeze` y `--require-mount` solo tienen sentido con rutas locales.

## 4. SMB sin librerías

Si ya montas recursos, también puedes usar la ruta del sistema:

1. **Windows**: `\\servidor\recurso` o una unidad (`net use Z: ...`). Usa las
   credenciales de tu sesión de Windows.
2. **Linux/macOS**: `mount -t cifs //servidor/recurso /mnt/x` (o desde el escritorio) y
   copia a `/mnt/x/...`; `--require-mount` garantiza que está montado.
3. **Con credenciales propias, sin montar nada**: `smb://` (necesita
   `smbprotocol`).

### Nombres que solo cambian mayúsculas

SMB/Windows no distingue mayúsculas: `Foto.jpg` y `foto.jpg` son el mismo
archivo. CopyResume **detecta esos pares en el origen y no copia** hasta que
los renombres o pases `--ignore-name-collisions` (solo si el destino sí
distingue mayúsculas, como Linux).

## 5. Pruebas incluidas

| Archivo | Qué prueba |
|---|---|
| `test_CopyResume.py` | Núcleo local: bloques, diario, reanudación, delta, espejo, filtros |
| `test_CopyResume_remote.py` | Mini-servidores **FTP y WebDAV** en el propio proceso: subidas, descargas, reanudación, servidores sin `SIZE`/`Range`/`MOVE`, 401, que la clave nunca sale en pantalla y que sin `paramiko`/`smbprotocol` no se copia nada |
| `test_CopyResume_sftp.py` | Servidor **SFTP** real con paramiko: ida y vuelta, delta, reanudación tras matar el proceso, clave incorrecta, huella cambiada |
| `test_CopyResume_smb.py` | Contra un **servidor SMB real** (variables `CR_SMB_URL`, `CR_SMB_USER`, `CR_SMB_PASSWORD`) |
| `test_CopyResume_audit.py` | Regresiones de la auditoría: bloqueos, enlaces, espejo, archivos en uso (VSS) |
| `test_CopyResume_backup.py` | Copias de seguridad en local, FTP, WebDAV, SFTP y SMB; corrupción, paridad, reparación y rescate |
| `test_CopyResume_audit2.py` | Regresiones de la auditoría final: deltas cortados, listados con error, nombres que escapan del destino, credenciales |
| `test_CopyResume_audit3.py` | Regresiones de la auditoría externa: Ctrl+C con la red caída, restauración segura, delta sin huellas |

La integración continua (GitHub Actions) las ejecuta en Windows, Linux y
macOS con Python 3.9, 3.11 y 3.13, y además contra un **SMB real** en los
tres sistemas (en Windows, con un usuario local distinto al de la sesión) y
con instantáneas VSS y APFS reales. Ver [instalacion.es.md](instalacion.es.md).
