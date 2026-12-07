# Instalación / Cómo conseguir Python

🇺🇸 [English version](installation.en.md)

CopyResume necesita **Python 3.9 o superior**. El núcleo (copias locales, UNC,
unidades de red, FTP, WebDAV y copias de seguridad) **no necesita ninguna
librería externa**. Solo dos protocolos usan una librería opcional, y hay
una tercera, también opcional, para ir más rápido:

```text
python -m pip install smbprotocol     # smb:// (con credenciales propias)
python -m pip install paramiko        # sftp:// y scp://
python -m pip install blake3          # huellas BLAKE3: --sync/--delta más rápidos
```

## 1. Descargar Python (instalador normal)

1. Ve a <https://www.python.org/downloads/> y pulsa el botón amarillo
   **Download Python 3.x.y** (detecta tu sistema).
2. **Windows**: ejecuta `python-3.x.y-amd64.exe`.
   - Marca la casilla **"Add python.exe to PATH"** en la primera pantalla.
   - Si prefieres el lanzador `py`, déjala marcada también.
   - Evita el alias de la tienda de Windows: si al ejecutar `python` se abre la
     tienda, abre *Configuración → Aplicaciones → Ejecución de aplicaciones* y
     desactiva los alias **"Ejecutar App Installer / python.exe"**.
3. **macOS**: instala el `.pkg` de la página oficial. Si sale un aviso de
   "desarrollador no identificado", ve a *Ajustes → Privacidad y seguridad* y
   pulsa **Seguir instalando**.
4. **Linux**: usa el gestor de tu distribución, por ejemplo
   `sudo apt install python3` (Debian/Ubuntu), `sudo dnf install python3`
   (Fedora) o `sudo pacman -S python` (Arch). Comprueba con `python3 --version`.

Comprobación en una terminal (Windows: *Símbolo del sistema* o PowerShell):

```text
python --version        # en algunos Linux/macOS es:
python3 --version
```

Debe salir `Python 3.9.x` o superior.

## 2. Python portátil (sin instalar nada)

Sirve para llevarlo en un USB o para máquinas donde no hay permisos de
instalación.

### CopyResume portátil (lo más sencillo)

En la página de versiones (*Releases*) del proyecto hay un paquete por sistema
con todo dentro: CopyResume, Python y las librerías `paramiko`, `smbprotocol`
y `blake3`. Se descomprime y funciona.

| Sistema | Paquete |
|---|---|
| Windows 10/11 de 64 bits | `CopyResume-1.0.0-windows-x64.zip` |
| Linux de 64 bits (glibc 2.17 o posterior) | `CopyResume-1.0.0-linux-x64.tar.gz` |
| Linux ARM de 64 bits | `CopyResume-1.0.0-linux-arm64.tar.gz` |
| macOS con procesador ARM (serie M) | `CopyResume-1.0.0-macos-arm64.tar.gz` |
| macOS con procesador x64 (los anteriores) | `CopyResume-1.0.0-macos-x64.tar.gz` |

```text
copyresume.exe D:\datos \\NAS\datos --sync     # Windows
./copyresume /home/ana/datos /mnt/nas/datos    # Linux y macOS
```

- Admite las mismas opciones que `python CopyResume.py`.
- **macOS** bloquea lo descargado con el navegador si no está firmado.
  Desbloquéalo una vez, en la carpeta donde lo descomprimiste:
  `xattr -dr com.apple.quarantine CopyResume-1.0.0-macos-*`
- `SHA256SUMS` tiene la huella de cada paquete, para comprobar la descarga.
- Para actualizar, sustituye `CopyResume.py` por el nuevo.
- `python tests/portable.py CARPETA` los vuelve a crear (con Python 3.13).

### Windows (paquete embebido)

1. En la página de descargas de Python, entra en la versión que quieras y
   descarga el ZIP **"Windows embeddable package (64-bit)"** (p. ej.
   `python-3.12.x-embed-amd64.zip`).
2. Descomprime el ZIP en una carpeta, por ejemplo `C:\Python312\`.
3. Úsalo así (desde una terminal en esa carpeta, o con la ruta completa):

```text
C:\Python312\python.exe CopyResume.py D:\datos E:\copia
```

Notas del paquete embebido:

- **Para el núcleo de CopyResume no hace falta nada más.**
- Viene sin pip y con `import site` desactivado. Para usar `smb://` o
  `sftp://`: edita `python312._pth` (el nombre lleva la versión), quita el
  `#` de la línea `#import site`, guarda y después:

```text
C:\Python312\python.exe -c "import urllib.request as u; u.urlretrieve('https://bootstrap.pypa.io/get-pip.py', 'get-pip.py')"
C:\Python312\python.exe get-pip.py
C:\Python312\python.exe -m pip install smbprotocol paramiko
```

### Linux / macOS (build portátil)

- Opción sencilla: descarga el código fuente oficial
  <https://www.python.org/downloads/source/> y compílalo en tu carpeta
  (`./configure --prefix=$HOME/python-portable && make && make install`);
  binario en `$HOME/python-portable/bin/python3`.
- Opción precompilada y portátil: el proyecto comunitario
  **python-build-standalone** (GitHub `astral-sh/python-build-standalone`)
  ofrece paquetes que se descomprimen y funcionan sin instalación.

## 3. Cómo usar CopyResume con Python

Guarda `CopyResume.py` y `cr.py` en la misma carpeta. En una terminal:

```text
cd C:\tu\carpeta          # o cd ~/tu/carpeta
python CopyResume.py --help
```

Ejemplos reales en [examples.es.md](examples.es.md):

```text
python CopyResume.py D:\datos \\NAS\datos --sync
python CopyResume.py D:\datos \\NAS\historial --backup --keep 30
```

**Arranque más rápido:** `python cr.py` admite lo mismo que
`python CopyResume.py`, pero Python guarda el script ya compilado en
`__pycache__` (junto a él) y no lo vuelve a compilar mientras no cambie.
Medido en este equipo (copiar una carpeta vacía, mediana de 21):
`python CopyResume.py` 0,28 s y 0,28 s de CPU; `python cr.py` 0,13 s y
0,13 s de CPU (la orden de copia de Windows, 0,02 s; Python sin hacer nada, 0,04 s). Si la
carpeta no admite escritura, `cr.py` funciona igual, pero compila cada vez.

```text
python cr.py D:\datos \\NAS\datos --sync
```

Si el sistema es Linux/macOS y `python` no existe, usa `python3`:

```text
python3 CopyResume.py /fotos /mnt/nas/fotos
```

## 4. Lista completa de dependencias

**Núcleo (local, UNC, SMB montado, FTP, WebDAV, copias de seguridad):
ninguna dependencia.**

Opcionales, una por cada esquema remoto:

```text
python -m pip install smbprotocol     # smb://
python -m pip install paramiko        # sftp:// y scp://
```

Opcional para ir más rápido con `--sync` y `--delta`:

```text
python -m pip install blake3
```

Con ella, la huella de cada bloque (la que usan `--sync`, `--delta` y
`--verify-final`; una copia normal no la calcula) se calcula con **BLAKE3**,
que usa las instrucciones vectoriales del procesador y va varias veces más
rápida que blake2b, la que trae Python. Se nota con discos rápidos; por red
no (allí manda la red). No hay que activar nada: si está instalada se usa
sola, y la primera línea de cada ejecución lo dice (`Huellas: BLAKE3`). Si no
lo está, una copia con `--sync` o `--delta` y archivos grandes lo recuerda una
vez con el comando para instalarla, y `python CopyResume.py --version` dice
cuál se usa. Instálala con el **mismo** Python que ejecuta el script. Detalle
en [manual.es.md](manual.es.md), apartado 3.

Todas de golpe:

```text
python -m pip install smbprotocol paramiko blake3
```

`smbprotocol` y `paramiko` solo se importan cuando aparece su esquema en el
comando; si falta, el script se detiene **antes de copiar nada** y da el
comando exacto. Detalle por protocolo en [protocols.es.md](protocols.es.md).

## 5. Ejecutar las pruebas (opcional)

```text
python -m pip install pytest paramiko smbprotocol blake3
python -m pytest -q test_CopyResume.py test_CopyResume_remote.py test_CopyResume_sftp.py test_CopyResume_audit.py test_CopyResume_backup.py test_CopyResume_audit2.py test_CopyResume_audit3.py
```

| Archivo | Qué prueba |
|---|---|
| `test_CopyResume.py` | Copias locales, reanudación, delta, espejo, filtros |
| `test_CopyResume_remote.py` | Mini-servidores FTP y WebDAV en el propio proceso |
| `test_CopyResume_sftp.py` | Servidor SFTP real con paramiko |
| `test_CopyResume_audit.py` | Regresiones de la auditoría (bloqueos, enlaces, VSS...) |
| `test_CopyResume_backup.py` | Copias de seguridad en todos los protocolos, corrupción y rescate |
| `test_CopyResume_audit2.py` | Regresiones de la auditoría final (copias, FTP/WebDAV, motor local, credenciales) |
| `test_CopyResume_audit3.py` | Regresiones de la auditoría externa: Ctrl+C y reintentos, progreso y log, filtros, restauración segura, paridad, delta y archivos grandes solapados |
| `test_CopyResume_smb.py` | Contra un servidor SMB real |

Las pruebas que necesitan algo que no está (paramiko, un servidor SMB,
permisos de administrador) se saltan solas. Cada archivo también se puede
ejecutar suelto: `python test_CopyResume.py`.

### Contra un SMB real

Variables `CR_SMB_URL`, `CR_SMB_USER` y `CR_SMB_PASSWORD`, y después:

```text
python -m pytest -v test_CopyResume_smb.py test_CopyResume_backup.py -k SMB
```

En Linux/macOS, `tests/smb_server.sh` levanta un Samba de prueba (puerto 4445,
recurso `datos`):

```text
sudo CR_SMB_USER=cruser CR_SMB_PASSWORD='UnaClave.123' bash tests/smb_server.sh start /tmp/cr-smb 4445
CR_SMB_URL=smb://127.0.0.1:4445/datos CR_SMB_USER=cruser CR_SMB_PASSWORD='UnaClave.123' python3 -m pytest -v test_CopyResume_smb.py
```

### Medir la velocidad en tu red

`tests/medir_velocidad.py` copia el mismo archivo (o carpeta) al mismo destino
con varias configuraciones y dice cuál va más rápido; con `--viejo` compara
también con otro script de copia. Trabaja en una subcarpeta
`DESTINO/_medicion_xxxx` que borra al terminar (no toca nada más):

```text
python tests\medir_velocidad.py D:\imagen.iso \\NAS\pruebas --hilos 4,8 --pasadas 2
```

### Integración continua

`.github/workflows/ci.yml` lo ejecuta todo en GitHub Actions: Windows, Linux
y macOS con Python 3.9, 3.11 y 3.13; sin las librerías opcionales (el núcleo
sigue funcionando); SMB real en los tres sistemas (en Windows, con un usuario
local y un recurso creados para la prueba en los que la sesión del equipo
**no** está autenticada); VSS real con un archivo bloqueado e instantánea
APFS. No se publica ninguna versión hasta que todo está en verde.

## 6. Problemas típicos

| Síntoma | Solución |
|---|---|
| `'python' no se reconoce` | Añade Python al PATH (instalador) o usa `python3` / la ruta completa |
| Se abre la tienda de Windows al escribir `python` | Desactiva los alias de ejecución de aplicaciones (punto 1) |
| Aviso de archivo en uso o bloqueado | En Windows ejecuta como administrador: la instantánea VSS se usa sola (ver [manual.es.md](manual.es.md), apartado 5) |
| `SyntaxError` | Tu Python es anterior a 3.9: actualiza |
| `necesita la libreria 'smbprotocol'` (o `'paramiko'`) | Instálala con el **mismo** Python que ejecuta el script: `python -m pip install smbprotocol` |
| SMB: clave incorrecta o acceso denegado | Revisa usuario (`DOMINIO\usuario`) y clave: `smb://` no usa la sesión de Windows, hay que darle credenciales |
| SFTP: huella del servidor distinta | El servidor cambió de clave (o alguien lo suplanta): compruébalo y corrige `~/.ssh/known_hosts` |
