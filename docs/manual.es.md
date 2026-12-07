# Manual de CopyResume 1.0 — cómo funciona, honestamente

🇺🇸 [English version](manual.en.md)

Este manual explica **qué hace realmente** cada mecanismo, **cuándo compensa**
y **cuándo no**. Sin adornos.

---

## 1. Qué es CopyResume

Un único archivo Python (3.9 o superior) para Windows, Linux y macOS que hace
dos cosas:

1. **Copiar y sincronizar** archivos y carpetas (con modo espejo), de forma
   **reanudable**: si se corta la luz, la VPN o se mata el proceso, vuelves a
   lanzar el mismo comando y sigue donde estaba.
2. **Copias de seguridad con historial** (`--backup`): versiones incrementales
   por bloques con deduplicación, compresión, paridad de recuperación y un
   explorador para ver y extraer cualquier versión (ver el apartado 9).

Origen y destino pueden ser carpetas locales, rutas UNC (`\\servidor\recurso`),
unidades o montajes de red, o URLs `smb://`, `sftp://`, `scp://`, `ftp://`,
`ftps://`, `ftpes://`, `webdav://`, `webdavs://` (ver
[protocols.es.md](protocols.es.md)).

## 2. Plan automático: el script decide cómo copiar

Antes de copiar, CopyResume mira **el tamaño de cada archivo** y el tipo de
destino y elige la forma más rápida:

| Archivos | Cómo se copian |
|---|---|
| **Pequeños** (caben en un bloque, `--block-mb`) | Muchos a la vez (`--file-threads`), sin diario: lo que cuesta es la latencia de cada archivo |
| **Grandes** | Uno detrás de otro, cada uno con **varios bloques en paralelo** (`--threads`), diario y reanudación por bloques |

Las **dos colas trabajan a la vez**: mientras un archivo enorme avanza por
bloques, los pequeños siguen saliendo. Entre dos archivos grandes no hay
parón: cuando al primero solo le quedan sus últimos bloques en marcha, el
siguiente ya se prepara (diario, bloqueo, carpeta) y ocupa los hilos que se
van quedando libres, sin pasar nunca de `--threads` bloques a la vez.

**Pocos viajes al destino** (en una VPN cada uno cuesta): cada hilo deja
abiertos sus archivos mientras dura la copia, el diario se anota por grupos,
el origen se comprueba cada pocos segundos (y siempre al final) y, en
Windows, se escribe **sin la caché del sistema**: en rutas
UNC y unidades de red siempre, y en disco local los archivos grandes. Con la
caché, Windows la vacía en trozos pequeños uno detrás de otro (en una VPN
cada trozo espera su viaje de ida y vuelta) y en disco local los datos se
copian primero a memoria y luego otra vez al disco. `--buffered-io` vuelve a
usar la caché (para leer y para escribir); si el origen o el destino no
admiten ir sin ella, se cambia solo.

**Los archivos grandes se escriben en orden y con varias peticiones en
camino a la vez** (de 2 MB, hasta 8), también hacia una
ruta UNC. En Linux y macOS, entre discos locales, los bloques también se leen
y se escriben en orden (1 GB en WSL1: de 7,2 s a 4,8 s); hacia un montaje
CIFS/NFS, varios a la vez. De una en una, el disco o la red se quedan parados
entre petición y petición; y si un bloque se adelanta a lo ya escrito, NTFS
(el de este equipo o el del servidor) rellena antes el hueco con ceros y esa
parte se escribe dos veces. Hacia una ruta UNC, escribir en orden bajó 1 GB
de 10,8 s a 9,0 s.

**Y también se leen sin la caché**, de disco local o de una ruta UNC: en
orden y con varias lecturas de 4 MB en camino a la vez. Con la caché,
Windows lee por delante en trozos pequeños y un archivo de 1 GB no se queda
en memoria (medido en este equipo: de disco local, 30-40 MB/s con la caché
y 300-365 MB/s sin ella; desde una ruta UNC, 1 GB en 11,5 s con ella y
7,4 s sin ella).

**Archivos pequeños en Windows: la copia del propio sistema.** Entre carpetas
del sistema (disco local, ruta UNC o unidad de red) cada archivo pequeño se
copia con `CopyFileEx`, la función de copia de Windows: abre el
destino **una sola vez** (crear, escribir y poner la fecha), mientras que el
motor propio lo abría tres veces, y en red cada apertura es un viaje de ida y
vuelta. Después se comprueba como en el motor: el destino mide lo que debe y
el origen no cambió mientras tanto. Con o sin la caché, según de dónde a dónde:

| Archivo pequeño | Caché |
|---|---|
| De disco local, menos de 256 KB | Con ella (sin ella cada copia espera al disco: con 1000 archivos de 128 KB a 1 MB, 13,7 s sin ella y 4,7 s con ella) |
| De disco local, de 256 KB a 1 MB | La que esté yendo más rápida: al empezar se prueban las dos, se sigue con la mejor y de vez en cuando se prueba la otra, por si cambia (a las 8 copias y, cada vez que vuelve a perder, al doble, hasta 64). Con el disco tranquilo suele ganar la caché; si otros programas escriben mucho a la vez, sin ella va casi el doble de rápido |
| De disco local, 1 MB o más | Sin ella (con ella, un archivo que no está en memoria se lee en trozos pequeños uno detrás de otro) |
| Hacia una ruta de red | Sin ella, siempre (nada se queda en la memoria de este equipo) |
| Desde una ruta de red | Con ella (lee por delante; sin ella iba más lento) |

No se usa con `--verify-*` ni con `--bwlimit` (necesitan ver los datos), ni
con `smb://`, `sftp://`, FTP o WebDAV (no son del sistema).

En **Linux y macOS** el mismo camino corto va con las llamadas justas al
sistema: abrir los dos, leer, escribir, cerrar, volver a mirar el origen y
poner la fecha. (En macOS no se ha medido.)

**Windows.** Medido en este equipo (Windows 11 en una máquina virtual con 2
núcleos y disco NVMe virtual, sin otros programas trabajando), con el origen
fuera de la caché y hasta tener los datos en el disco, alternando el orden de
las herramientas: mediana de 7 o 9 pasadas. CopyResume, con `python cr.py`.
"Arrastrar" es la copia del escritorio de Windows (`IFileOperation`, como
arrastrar la carpeta) y "Consola", la orden de copia avanzada que trae
Windows:

| Copia | CopyResume | Arrastrar | Consola, sin caché | Consola | Consola, 8 hilos |
|---|---|---|---|---|---|
| 1 archivo de 1 GB, disco local | 5,7 s | 6,6 s | 5,6 s | 6,4 s | 7,0 s |
| 1000 archivos de 5 KB a 1 MB y 6 de 100 MB (1,1 GB), disco local | 9,2 s | 17,2 s | 16,3 s | 13,2 s | 9,7 s |
| 5000 archivos de 1-16 KB, disco local | 6,3 s | 18,0 s | 12,1 s | 10,2 s | 7,7 s |
| 1500 archivos de 64 KB hacia una ruta UNC | 4,5 s | 11,7 s | 12,8 s | 12,6 s | 6,4 s |
| 150 archivos de 1 MB desde una ruta UNC | 1,66 s | 3,44 s | 2,34 s | 2,15 s | 1,44 s |
| 1 archivo de 1 GB hacia una ruta UNC | 5,5 s | 6,0 s | 6,2 s | 5,7 s | 5,6 s |
| 1 archivo de 1 GB desde una ruta UNC | 5,3 s | 5,9 s | 5,3 s | 5,7 s | 6,1 s |

CopyResume va siempre por delante de arrastrar la carpeta. Con un solo archivo
grande y el equipo tranquilo manda el disco y todos quedan muy cerca. La
consola con 8 hilos le gana por poco en dos casos: 150 archivos de 1 MB desde una ruta UNC (unas
décimas, en parte lo que tarda Python en arrancar) y la mezcla, donde aquí
salió detrás pero, repitiendo las dos 44 veces, fue más rápido en 27. En este
equipo, diferencias de menos de un 15 % cambian de una tanda a otra.

**Linux.** Con el mismo método, en WSL1 de este mismo equipo (no es un núcleo
Linux real: en otro equipo los tiempos cambiarán):

| Copia en el mismo disco | Pasadas | CopyResume | Sincronizador habitual | `cp -a` |
|---|---|---|---|---|
| 1 archivo de 1 GB | 21 | 4,3 s | 4,7 s | 3,9 s |
| 1000 archivos de 5 KB a 1 MB y 6 de 100 MB (1,1 GB) | 7 | 7,1 s | 10,9 s | 8,8 s |
| 5000 archivos de 1-16 KB | 11 | 6,4 s | 8,3 s | 7,1 s |

Con 1 GB, CopyResume fue más rápido que el sincronizador en 17 de las 21 pasadas, y
`cp -a` más rápido que CopyResume en 12. El tiempo cuenta hasta tener los
datos en el disco: `cp` y el sincronizador devuelven el control antes (2,0 y 3,1 s con
ese archivo), con parte de los datos aún en memoria; CopyResume los fuerza al
disco antes de dar por bueno un archivo grande.

Con otro programa escribiendo sin parar en el mismo disco, la mezcla de 1006
archivos (mediana de 3): CopyResume 21,0 s; eligiendo siempre la caché para
los de 256 KB a 1 MB, como antes, 36,1 s; la consola sin caché, 34,1 s;
la consola con 8 hilos, 44,8 s.

La ruta UNC era una carpeta compartida del propio equipo (`\\localhost`), sin
latencia; por VPN cada apertura ahorrada en un archivo pequeño es un viaje de
ida y vuelta más que no se espera. Y con `smb://` cada hilo abre su propia
conexión (más abajo), mientras que el cliente de Windows lo manda
todo por una sola.

Los hilos se ajustan solos si no los fijas:

| Destino u origen | `--threads` | `--file-threads` |
|---|---|---|
| Local | 2 en Windows, 4 en Linux y macOS | 4 |
| Ruta UNC o unidad de red (Windows) | 2 | 8 |
| Montaje CIFS/NFS/SSHFS (Linux, macOS) | 4 | 8 |
| `smb://`, `sftp://` | 8 | 8 |
| Destino de red que tarda 10 ms o más en responder (VPN) | (igual) | 16 |

En Windows (disco local o ruta UNC) cada bloque se lee y se escribe sin la
caché, en orden y con varias peticiones en camino (más arriba): con 2 hilos
uno lee mientras el otro escribe, y con más no va más rápido. Medido con
1 GB (mediana de 5, el equipo ocupado con otros programas): en disco local,
2 hilos 6,5 s y 4 hilos 8,0 s, con casi la misma CPU (0,9 y 0,8 s); hacia y
desde una ruta UNC, la diferencia entre 2 y 4 cambiaba de signo de una
tanda a otra. En `smb://` y `sftp://` cada hilo lleva su propia conexión
y lo que manda es la latencia, así que más hilos van mejor. Al empezar se
muestra una línea `Plan: ...` con la decisión.

**Una ruta UNC va por una sola conexión; `smb://`, por una por hilo.** Windows
manda todo lo de una ruta UNC (todos los hilos, y también lo que arrastras) por
**una sola conexión** con el servidor, así que `--threads` no cambia nada: el
límite es esa conexión. Con `smb://` cada hilo abre la suya y se suman, pero
gasta más CPU. Cuál va más rápido depende de la red.

Por eso, en Windows y con `smbprotocol` instalado, **con una ruta UNC se
prueban los dos clientes unos segundos y se usa el más rápido**: en el
destino escribiendo un temporal dentro de `.copyresume` (se borra), en el
origen leyendo parte de un archivo grande. Cada uno se mide como copia: el de
Windows sin la caché, un bloque detrás de otro y con varias peticiones en
camino a la vez. Sale así (medido en este equipo, con una ruta UNC a sí
mismo):

```text
Destino: comparando la velocidad del cliente SMB de Windows y de smb:// (unos 8 s)...
  destino: cliente de Windows 109.0 MB/s, smb:// 80.7 MB/s -> se usa el cliente de Windows (para fijarlo: --dst-smb-client windows|python)
```

El ganador **se recuerda 15 minutos**, por servidor, recurso, usuario y
distancia (red local o VPN), por si repites el mismo comando seguido: así
no se repite la prueba (unos 8 s y, por VPN, unos 40 MB escritos de más).
Pasado ese rato se vuelve a medir, porque la red cambia. Si ganó el cliente
de Windows, ni siquiera se conecta por `smb://`. Se guarda en
`%LOCALAPPDATA%\CopyResume\cliente-smb.json`. Para no medir nunca, fija el
cliente con `--dst-smb-client windows|python`.

`smb://` entra con el usuario de la sesión de Windows (o con el de `--user` /
`--dst-user`). Las contraseñas que Windows guarda para los recursos de red no
las puede leer ningún programa: si el servidor no acepta el usuario de la
sesión, se sigue con el cliente de Windows y se avisa; para que `smb://`
pueda entrar y competir, `--dst-user USUARIO --ask-password` (o la clave en
`COPYRESUME_DST_PASSWORD`). Se puede fijar, para los dos lados o para uno:

| Opción | Qué hace |
|---|---|
| `--smb-client auto` | Por defecto: prueba los dos y usa el más rápido |
| `--smb-client windows` | Siempre el cliente de Windows (una URL `smb://` se usa como `\\servidor\recurso`, con las credenciales de Windows) |
| `--smb-client python` | Siempre `smb://` de Python (una ruta `\\servidor\recurso` también) |
| `--src-smb-client ...` / `--dst-smb-client ...` | Lo mismo solo para el origen / solo para el destino |

Por ejemplo, origen en la red local por Windows y destino por VPN con
`smb://`: `--src-smb-client windows --dst-smb-client python`.

Para medir en tu red qué número de hilos va mejor:
`python tests/medir_velocidad.py ORIGEN DESTINO --hilos 4,8`.

Además, el destino se **escanea una sola vez**: el listado de cada carpeta ya
trae tamaño y fecha de cada archivo, así que decidir qué está "al día" no
cuesta un viaje de ida y vuelta por archivo (en red eso es lo que más tarda
en una sincronización de carpetas). En un recurso de red del sistema (ruta
UNC, unidad de red o montaje), al recorrer el origen y el destino se listan
**8 carpetas a la vez**, las que vienen a continuación: cada listado es al
menos un viaje de ida y vuelta, y así se esperan a la vez y no uno tras otro
(medido en este equipo con 25 carpetas por `\\localhost`: el recorrido del
origen pasó de 33-41 ms a 19-26 ms).

Y copiar un archivo pequeño **nuevo** cuesta los mínimos viajes: en `smb://`,
5 (crear, escribir, cerrar, fecha y renombrar; el renombrado va en una sola
petición, la librería hacía cuatro); en SFTP, 5 (se escribe en la misma
apertura que lo crea); en WebDAV, 3, y en FTP, 5 (no se pregunta por un
parcial que el escaneo ya sabe que no existe). En FTP y WebDAV van además
**varios archivos a la vez**, cada uno con su conexión (`--file-threads`; por
defecto 4, y 8 si un lado tarda 10 ms o más; si el servidor admite menos
conexiones, se usan las que acepte).

## 3. Cómo funciona la copia por bloques (el corazón)

Para **cada archivo grande**:

1. Se escribe directamente en `<nombre>.cpypart` (junto al destino final).
   **No se trocea en pedazos sueltos ni hace falta el doble de espacio.**
2. El archivo se divide en bloques (`--block-mb`, 16 MB) y varios bloques se
   copian **en paralelo**. En `smb://` y `sftp://` cada hilo usa **su propia
   conexión**: varios flujos TCP sobre la misma VPN rinden mucho más que uno.
3. Los bloques escritos se fuerzan a disco **cada 5 a 30 s** (o cada 256
   bloques) y solo entonces se anotan en el **diario**
   `<nombre>.cpypart.state` con su **CRC32**; si se corta antes, esos bloques
   se vuelven a copiar. Cada 5 s si forzarlo cuesta poco (una copia por VPN);
   cada 30 s en una copia rápida: medido en disco local, forzar cada 128 MB
   dejaba la copia en un tercio. Al terminar cada archivo se fuerza siempre,
   antes de darlo por copiado. En `smb://` y `sftp://` también se le pide al
   servidor, así que un NAS que se apaga de golpe no deja bloques perdidos
   que consten como copiados.
   Si el diario se corta por un apagado brusco, se recorta a la última línea
   buena; si una línea está dañada, se vuelve a copiar ese bloque. Cambiar
   `--block-mb` no afecta a un archivo a medias: sigue con sus bloques.
4. Al reanudar **no se relee todo**: se verifican los últimos bloques, con su
   huella o, si la copia no las calcula, comparándolos con los mismos bytes
   del origen (`--verify-tail`: 4, o 2 en destinos de red; `0` = ninguno;
   `--verify-all` = todos).
5. Al terminar, el `.cpypart` se **renombra** al nombre final (atómico) con la
   fecha del origen. El archivo final nunca queda a medias.

Un archivo **pequeño y nuevo** (cabe en un bloque y en el destino no hay
ninguno con ese nombre) se escribe directamente con su nombre, sin `.cpypart`
ni renombrado, como hace la copia de Windows: renombrar costaba más que
escribirlo (medido en este equipo, con el antivirus activo, 2,5-5 ms por
archivo; en red, un viaje de ida y vuelta más). Si la copia falla o la
paras, ese archivo se borra; si el programa muere de golpe, queda con otro
tamaño o con la fecha de ahora (no la del origen) y la siguiente ejecución lo
vuelve a copiar. **Sustituir un archivo que ya existe va siempre por
`.cpypart` y renombrado**: el anterior nunca queda a medias. Con `--update`
tampoco se escribe con su nombre (uno a medias con la fecha de ahora
parecería más nuevo que el origen).

Sin caché (Windows, disco local o ruta UNC) los bloques se comprueban en
paralelo, pero se **escriben en orden**: si uno se adelanta más allá de lo ya
escrito, NTFS rellena antes el hueco con ceros y esa parte se escribe dos
veces. Medido con el contador de escritura del propio Windows, 1 GB escrito
desordenado eran 1,45 GB escritos en el disco; en orden, 1,09 GB, igual que
al arrastrar el archivo. Los bloques también se **leen en orden** y sin la caché
(apartado 2). Cada bloque se lee dentro de
un búfer que se reutiliza y se escribe desde ahí mismo, sin copias
intermedias en memoria.

### Huellas de bloque: BLAKE3 (opcional, más rápido)

Con `--sync` o `--delta` cada bloque lleva su **huella** (8 bytes): con ellas
`--delta` sabe qué bloques cambiaron sin releer el destino, y al reanudar se
comprueba que los últimos bloques anotados están de verdad en el destino.
`--verify-final` también las calcula, para comprobar el destino sin releer el
origen. Una copia normal no las calcula, porque nadie las usaría: al
reanudar, los últimos bloques anotados se comparan con los mismos bytes del
origen. Por defecto la huella es **blake2b**, que viene con Python. Si
instalas la librería **BLAKE3**, CopyResume la usa sola, sin activar nada:

```text
python -m pip install blake3
```

Instálala con el **mismo** Python que ejecuta el script. La primera línea de
cada ejecución dice cuál se usa: `Huellas: BLAKE3` o `Huellas: BLAKE2B`.
Sin ella, una copia con `--sync` o `--delta` y archivos grandes lo recuerda
una vez:

```text
Consejo: con BLAKE3 las copias con huellas gastan menos de la mitad de CPU (se detecta sola): python -m pip install blake3
```

y `python CopyResume.py --version` también lo dice, por ejemplo
`CopyResume 1.0.0 (huellas de bloque: BLAKE3)`.

**¿Merece la pena?** blake2b calcula unos 250-700 MB/s por núcleo según el
procesador. En un disco rápido (NVMe, varios GB/s) eso es lo que frena una
copia local con huellas. BLAKE3 usa las instrucciones vectoriales del
procesador y va varias veces más rápido. Medido en este equipo: 1276 MB/s
frente a 279 MB/s por núcleo, y copiando 1 GB en el mismo disco con `--sync`
la CPU gastada (mediana de 5) bajó de 2,3 s a 0,72 s (una copia normal, que
no las calcula, 0,39 s). En copias por red (VPN, NAS) no se nota: allí manda
la red.

**Mezclar es seguro.** Cada diario y cada archivo de huellas anota con qué
algoritmo se hizo, y nunca se comparan huellas de algoritmos distintos:
- Si reanudas en un equipo sin BLAKE3 una copia empezada con ella, sigue donde
  iba: los bloques que se comprueban se comparan con el origen.
- Las huellas guardadas para `--delta` se ignoran, y se compara releyendo el
  destino.
- Las huellas del primer y último MB (para saber si el origen cambió) son
  siempre blake2b.

### Integridad al reanudar

Se reanuda solo si el origen sigue siendo **el mismo archivo**: mismo tamaño,
misma fecha y la misma **huella del primer y último MB**. Si algo cambió, ese
archivo empieza de cero.

### Comparación "ya está al día"

Tamaño y fecha iguales. La tolerancia de fecha depende de la **precisión real**
de cada sistema de archivos (2 s en FAT, 1 s en ext3/HFS+/SFTP, 10 ms en exFAT,
microsegundos en NTFS/ext4/APFS/SMB): una reescritura del mismo tamaño 1,9 s
después ya no pasa por "al día" en NTFS. `--size-only` ignora fechas;
`--update` no toca destinos más nuevos; `--verify-existing-sha256` compara el
contenido de verdad.

### Reintentos, cortes y bloqueos

- Cortes de red: **mientras el servidor no responda se espera sin límite** y
  la copia sigue sola cuando vuelve; no hace falta ninguna opción. Si el
  servidor responde pero un archivo sigue fallando, ese archivo se deja tras
  30 reintentos o 30 minutos y se pasa al siguiente. En discos locales y USB,
  también 30 reintentos o 30 minutos. En SMB y SFTP la conexión se **rehace
  sola**. Un corte momentáneo del ORIGEN
  (carpeta de red que desaparece unos segundos) también se reintenta: solo se
  da el archivo por "desaparecido" si su carpeta se ve y él no está.
- Con una **VPN que se cae o se reinicia** y el destino en una ruta UNC o
  unidad de red, el archivo abierto deja de valer (Windows lo da como `Bad file
  descriptor`) o el recurso "ya no está disponible": también se reintenta, y
  la copia sigue sola cuando vuelve la conexión (lo dice: `la conexion ha
  vuelto`). Cuando a un hilo le vuelve, los demás siguen enseguida.
- Para **rendirse antes**: `--max-retry-min 60` (minutos) o `--max-retries 50`
  (intentos) valen también con el servidor caído. `0` = sin límite.
- **Un error de red nunca cuenta como respuesta.** Si un corte impide saber si
  un archivo está, si es igual o hasta dónde llegó, se espera y se vuelve a
  preguntar: no se copia otra vez "por si acaso". Si aun así algo quedó sin
  hacer por un corte, la copia entera **se repasa sola** cuando vuelve la red.
- **Lo que se repite tras un corte**: los bloques en curso (uno por hilo, de
  16 MB) y lo escrito desde la última anotación en el diario (unos 5 s de copia
  en una red lenta; hasta 30 s en una rápida). Con Ctrl+C, solo los bloques en
  curso. En FTP se sigue desde el último byte guardado. En WebDAV, una subida
  solo se reanuda si el servidor lo admite; si no, ese archivo va entero.
- **Un corte no estropea la fecha de los archivos.** Tras un corte, el servidor
  puede seguir horas con la conexión rota abierta y, al cerrarla, poner a los
  archivos que tenía abiertos la fecha de ese momento (en la siguiente
  ejecución parecerían cambiados y se copiarían enteros). En `smb://`,
  CopyResume cierra en el servidor las conexiones perdidas antes de poner la
  fecha. Y si aun así cambió, con `--sync` lo reconoce solo al empezar: si lo
  terminó él desde ese mismo origen, la fecha cambió en las 3 horas siguientes
  y coinciden el principio, el final y al menos un trozo de cada GB, corrige
  la fecha y no lo copia otra vez. Solo en destinos de red y con archivos de
  256 MB o más (los demás se repasan: cuesta poco).
- En la consola salen los primeros reintentos y luego uno de cada 5 (un corte
  de varios minutos no llena la pantalla); el `--log` los anota todos.
- **Bloqueo del destino** (`.copyresume.lock`, también en SMB/SFTP, así que
  protege frente a otros equipos). Si otra copia trabaja en una carpeta que
  **contiene** el destino, o en una carpeta **dentro** de él, se ve al empezar
  y no se copia nada (escribirían los mismos archivos). Así no hace falta un
  bloqueo por cada archivo, que en red costaba unos 8 viajes de ida y vuelta
  por archivo; solo se usa (`.cpypart.lock`) al copiar un archivo suelto. Un
  bloqueo de un proceso muerto de este equipo se recupera solo, aunque su
  número de proceso lo haya reutilizado otro programa tras reiniciar. Si es de
  otro equipo: `--force-unlock`.
- **Ctrl+C** para en uno o dos segundos aunque haya varios archivos en marcha
  (también durante los reintentos de una red caída). Lo copiado se conserva:
  un bloque que estaba a medias simplemente se vuelve a copiar al seguir.
  Un **segundo Ctrl+C** sale al momento. Código de salida 130.
- Una **carpeta del origen que no se puede leer** (sin permisos) no para la
  copia: se avisa, su copia en el destino no se toca (ni el espejo) y la
  ejecución termina con código 1. Las carpetas del sistema que nadie puede
  leer (`System Volume Information`, `$RECYCLE.BIN`, `lost+found`) se omiten
  sin error.
- En `smb://` una operación que se queda colgada (servidor que no responde)
  se corta sola y se reintenta; en `sftp://` se aplica `--timeout`.

## 4. `--delta` y `--sync`: solo lo que cambió

Con `--delta` (o `--sync`, que lo activa), si el archivo ya existe en el
destino **solo se reescriben los bloques distintos**. Funciona en **todos los
protocolos**:

- **Local, UNC, SMB, SFTP**: el archivo viejo pasa a ser la base (renombrado
  instantáneo) y se comparan bloque a bloque.
- **Huellas de bloques**: con `--sync` o `--delta`, tras copiar un archivo
  grande se guardan las huellas de sus bloques en `DESTINO/.copyresume/`. La
  siguiente sincronización sabe qué bloques cambiaron **leyendo solo el
  origen**, sin releer el destino por la red. Antes de fiarse se comprueba
  que el destino sigue siendo ese archivo leyendo su primer y su último MB
  (en huellas de versiones anteriores, dos bloques enteros). Las huellas de
  un archivo se borran cuando el archivo sale del destino (`--mirror`, o
  borrado a mano), y la carpeta también si se queda vacía. `--no-manifest`
  no las crea. Una copia sin `--sync` ni `--delta` no las calcula y borra las
  de la versión anterior del archivo que sustituye. Por eso, si la primera
  copia se hace sin `--sync`, la primera sincronización de un archivo que
  cambió compara con el destino (punto siguiente).
- **Delta adaptativo**: si no hay huellas, cada bloque se compara con el
  destino mirando primero 64 KB (si ya difieren no se lee el resto); y si casi
  todos los bloques comparados son distintos, deja de leer el destino y
  escribe directamente.
- **Comparar solo si compensa**: sin huellas, comparar un bloque igual cuesta
  leerlo entero del destino, y uno distinto, leerlo y además escribirlo. Se
  mide lo que tarda leer el destino y lo que tarda escribirlo; si leer no es
  al menos un 30 % más rápido (en una VPN suele costar lo mismo), se deja de
  comparar y se escribe directamente, y lo dice. Las huellas se guardan al
  terminar: la siguiente vez ya no hace falta comparar.
- **FTP**: reescribe bloques con `REST`+`STOR`; si el servidor recorta el
  archivo, sigue subiendo desde ahí (lo anterior ya está bien).
- **WebDAV**: con actualización parcial (`PATCH` con `X-Update-Range` o
  `PUT` con `Content-Range`); si el servidor no la tiene, subida entera.

**Seguridad del delta**: mientras trabaja, el archivo viejo está en el
`.cpypart`. Ese parcial **nunca se borra** (ni si el origen cambia o
desaparece, ni en la limpieza de restos): se reutiliza al repetir. No se usa
delta si el destino es un enlace simbólico o tiene enlaces duros (cambiaría
otras copias); entonces se copia entero sin tocar el original.

**Cuándo NO compensa**: si casi todo el archivo cambia, o si se insertan datos
en medio (desplaza todos los bloques): mejor copia normal.

## 5. Archivos en uso: instantánea automática

Por defecto (`--snapshot auto`) un archivo **bloqueado por otro programa** en
Windows (un archivo de correo abierto, el disco de una máquina virtual en
marcha, una base de datos) se copia desde una **instantánea VSS** del
volumen, creada una sola vez por ejecución y borrada al terminar (las que
queden de una ejecución que murió se borran en la siguiente). Necesita
**ejecutar como administrador**; si no, el aviso lo dice y se copia el resto.

- `--snapshot always`: todo el origen desde la instantánea (imagen coherente
  de un instante). En macOS usa una instantánea APFS (`tmutil` + `mount_apfs`,
  con sudo); si el sistema no la permite, avisa una vez y copia directamente.
- `--snapshot never` / `--no-snapshot`: desactivado.
- En Linux los archivos en uso se leen sin problema; para una imagen coherente
  de un sistema de archivos está `--fs-freeze` (root).

## 6. Modo espejo (`--mirror`)

Deja DESTINO igual que ORIGEN: crea carpetas (también vacías) y retira lo que
sobra a una **cuarentena** `DESTINO/.mirror-trash/<fecha>/` durante
`--mirror-delete-delay` días (7). Reglas de seguridad:

- Si hubo errores en la copia, **no se aplica**.
- **Detecta archivos movidos o renombrados** (destinos locales, UNC, SMB y
  SFTP): si un archivo nuevo coincide en tamaño, fecha y huella con uno que
  sobra, se **mueve dentro del destino** en vez de volver a copiarlo (ideal
  para reorganizar carpetas con datos grandes). Después se comparan 64 trozos
  repartidos por todo el archivo: no hace falta releerlo entero del destino,
  que en una VPN lenta costaría lo mismo que copiarlo otra vez. Si algún trozo
  no coincide, se corrige por bloques. Con `--verify-existing-sha256` se
  comprueba entero.
- Un archivo **copiado a medias** que se mueve de carpeta (o se renombra) en el
  origen se lleva su parcial y su diario al sitio nuevo y **sigue donde iba**
  (con o sin `--mirror`): no se tira lo ya copiado.
- Si mueves **la copia del destino tal cual** (con sus `.cpypart`, sus diarios y
  la carpeta `.copyresume`) igual que en el origen, o todo el destino a otra
  ruta, también sigue donde iba.
- Si algo pasa de **archivo a carpeta (o al revés)** en el origen, lo viejo va a
  la cuarentena antes de copiar.
- No sigue enlaces ni uniones de Windows, no toca carpetas excluidas, ni las
  rutas de enlaces del origen que no se copian, ni el archivo de `--log`.
- En sistemas que no distinguen mayúsculas (macOS, exFAT, recursos SMB) un
  cambio solo de mayúsculas no se trata como sobrante.
- La purga solo borra cuarentenas creadas por CopyResume, nunca carpetas del
  usuario; `--mirror-delete-delay 0` no purga cuarentenas anteriores.
- Funciona en destinos locales, UNC, SMB, SFTP, FTP y WebDAV. En FTP/WebDAV
  los archivos movidos se vuelven a subir y las carpetas sobrantes se quedan
  (vacías).

## 7. Filtros

`--include` / `--exclude` / `--filter-file`, sin distinguir mayúsculas:

- Comodines (`*.tmp`, `~$*`) contra el **nombre** a cualquier nivel; con `/`
  contra la **ruta** (`docs/borradores`). En una ruta, `*` y `?` no pasan de
  una carpeta a otra (`docs/*.log` no incluye `docs/2024/a.log`); `**` sí
  (`docs/**/*.log` incluye `docs/a.log` y `docs/2024/a.log`).
- `/x` = solo en la raíz; `x/` = solo carpetas; `./x` = `x`.
- Los corchetes valen también como texto literal (`Fotos [2019]`).
- `--include` de una **carpeta** incluye todo lo que contiene.
- `re:<regex>`: expresión regular contra la ruta (carpetas con `/` final).
- En `--filter-file` se admiten comentarios al final con espacio antes y
  después de `#` (`exclude tmp/  # nota`); así `Notas #1.txt` no se corta. En
  una línea `re:` no se toca nada.
- Se **avisa** de los patrones que no coinciden con nada (un patrón mal
  escrito no protegería nada del espejo).

## 8. Progreso, tiempos y log

En la consola hay **dos líneas de estado** que se reescriben en su sitio
(nunca llenan la pantalla): el total y el archivo que se está copiando.

```text
TOTAL  37.5% 1.4 TB de 3.7 TB | 21 de 64 archivos | 5.1 MB/s | lleva 3d 02h 10m | quedan ~5d 04h 00m
  copias/maquina.img: 38.8% de 16.1 GB, quedan 33m
```

- El **TOTAL es todo el origen**: lo que ya estaba al día en el destino (y los
  bloques copiados en una ejecución anterior) cuenta como hecho desde el
  principio, así que al reanudar el porcentaje sigue donde iba y llega al 100 %.
  También los de archivos a medias a los que aún no les toca.
- Al empezar, una línea por cada archivo grande que ya tiene algo en el
  destino: `a medias, 12.0 GB de 50.0 GB ya copiados`, o `ya hay uno distinto
  en el destino`, con el tamaño y la fecha de los dos.
- La velocidad y el **tiempo restante** salen de lo que se copia ahora (media
  del último minuto); los primeros segundos pone `(calculando)`.
- Los tiempos de más de 24 horas salen en **días** (`3d 02h 10m`).
- La salida va **por fases** (`Preparacion`, `Copia`, `Espejo`, `Resultado`) y,
  en una consola, **con color** y una barra de avance: rojo, errores; amarillo,
  avisos y cortes; verde, lo hecho; gris, el detalle técnico. Para verla sin
  color, define la variable de entorno `NO_COLOR`.
- Sin red, la segunda línea pone `SIN CONEXION desde hace 1m 35s: la copia
  sigue sola cuando vuelva`.
- La segunda línea dice **qué archivo** se está copiando y **en qué va**
  desde el primer momento: `preparando: leyendo su diario en el destino`,
  `verificando 16 bloques ya copiados`, `comparando con el destino`,
  `38.8% de 16.1 GB`, `terminando...`. Si hay varios a la vez, el más grande
  y cuántos más van a la vez; solo entonces sale su velocidad (con uno solo
  es la del total).
- En una consola estrecha las líneas se acortan y dejan lo importante. En una
  consola sin secuencias de control, todo va en una sola línea.
- Con `--sync` sobre un archivo que ya está en el destino y sin huellas de
  bloques, primero se compara con lo que hay allí y la línea lo dice
  (`comparando con el destino`): en una red lenta cada bloque tarda en leerse
  antes de contar, no es que esté parado.

Por encima de esa línea sale **una línea por archivo terminado**
(`copiado: docs/a.pdf (2.1 MB)`), los avisos y los errores, nunca líneas de
progreso mezcladas. Con muchos archivos (más de 500 por copiar) en la consola
solo salen los grandes; el `--log` los anota todos.

`--lines` (o la salida redirigida a un archivo): las líneas de estado salen
cada 30 s como `[progreso] ...`.

**`--log ARCHIVO`** guarda un registro pensado para leerlo o **enviarlo por
email**: una cabecera con fecha, equipo y la orden usada (las claves se ven
como `***`), una línea con fecha y hora por cada cosa que pasa (copiado,
avisos, errores), el resumen final y un pie con el **resultado** (CORRECTO,
CON ERRORES, INTERRUMPIDO...) y la duración. Nunca lleva líneas de progreso.
Se añade al final del archivo: cada ejecución queda en su propio bloque.

Al terminar: tiempo total, datos escritos, velocidad media y, con delta,
datos reutilizados.

**¿Qué lado es el lento, el origen o el destino?** Al empezar sale lo que
tarda cada lado en responder una consulta (un NAS en la red local, ~1 ms;
uno al otro lado de una VPN, decenas de ms). En una ruta UNC o `smb://` se
mide abriendo una conexión con el servidor mientras se recorre el origen, así
que no retrasa la copia. Al terminar, cuánto tiempo han
pasado los hilos esperando a cada lado y quién limita la copia:

```text
Respuesta (una consulta): origen <1 ms, destino 34 ms
...
El limite es el DESTINO (tiempo esperando a cada lado: origen 8 %, ~210 MB/s; destino 92 %, ~18 MB/s)
```

Los MB/s son lo que daría cada lado si fuera el único límite. Sirve para
saber dónde mejorar: si limita el destino por VPN, probar `smb://` y más
`--threads`; si limita el origen, lo mismo en el origen.

## 9. Copias de seguridad con historial (`--backup`)

```text
python CopyResume.py ORIGEN REPOSITORIO --backup [--keep 30]
python CopyResume.py REPOSITORIO --list
python CopyResume.py REPOSITORIO --show [--at COPIA] [--path carpeta]
python CopyResume.py REPOSITORIO --browse
python CopyResume.py REPOSITORIO DESTINO --restore [--at COPIA] [--path ...]
python CopyResume.py REPOSITORIO --prune --keep 7 --keep-weekly 4 --keep-monthly 12
python CopyResume.py REPOSITORIO --check [--verify-sha256] [--repair] [--repair-from CARPETA]
```

El repositorio puede estar en una carpeta local, UNC, `smb://`, `sftp://`,
`ftp://` o `webdav://`, y el origen también puede ser remoto.

### Cómo guarda (para ocupar lo mínimo y ir rápido)

- **Por bloques con deduplicación global**: cada archivo se trocea en bloques
  (`--chunk-kb`, 1024 al crear el repositorio) y cada bloque se guarda **una
  sola vez** en todo el repositorio (identificado por su SHA-256). Un disco
  virtual de 200 GB que cambia 30 MB ocupa unos 30 MB más por copia; un
  archivo duplicado o renombrado, nada.
- **Incremental**: los archivos con el mismo tamaño y fecha que en la copia
  anterior **ni se leen**.
- **Compresión rápida**: zlib nivel 1, solo en los bloques donde ahorra (se
  prueba con una muestra: vídeo, fotos o zip no gastan CPU).
- **Paquetes**: los bloques se agrupan en archivos de ~32 MB en el orden de
  cada archivo (escribir y restaurar son secuenciales), en vez de millones de
  archivos sueltos.
- Las **carpetas** y las listas de bloques también se deduplican: una carpeta
  sin cambios no ocupa nada en la copia siguiente.
- Huellas y compresión en paralelo en varios núcleos; envío en paralelo.
- **Reanudable**: si se corta, lo ya guardado se reutiliza al repetir.

### Cada versión es completa

No es una cadena de diferencias: cada copia apunta a todos sus bloques. Si se
estropea un bloque, solo afecta a los archivos que contienen **exactamente**
ese bloque; las copias posteriores que ya no lo usan no se ven afectadas.

### Resistencia a la corrupción

1. **Paridad por paquete** (`--parity`, 1 bloque de paridad por cada 16, ~6 %
   de espacio): un bloque dañado de cada grupo se **reconstruye al vuelo**.
   Cambiar `--parity` en un repositorio que ya existe se guarda en su
   configuración (vale para los paquetes nuevos).
2. **Copia doble** de los árboles de carpetas, las listas de bloques, las
   fichas de cada copia y la configuración, en paquetes distintos.
3. **Paquetes autodescriptivos**: cada paquete lleva su índice al final;
   `--check --repair` regenera los índices aunque se pierdan.
4. `--check --repair` reescribe sanos los bloques reparados;
   `--repair-from CARPETA` rescata bloques idénticos de otra carpeta (por
   ejemplo, el origen actual).
5. **Restauración de rescate**: si un bloque es irrecuperable, el archivo no se
   pierde: se extrae todo lo demás, el hueco va a ceros y se guarda como
   `nombre.DANADO` con un informe `nombre.DANADO.txt` de los bytes afectados.
6. `--backup --verify-sha256` relee lo recién guardado antes de registrar la
   copia; `--check --verify-sha256` relee todo el repositorio.

Un archivo (o una carpeta) que no se puede leer durante la copia (por ejemplo,
en uso sin permisos de administrador) conserva su versión anterior y la copia
queda marcada como **INCOMPLETA** (salida 1). Un archivo que se borra del
origen mientras se hace la copia simplemente no consta en ella.

`--check --verify-sha256` relee **cada paquete entero** una vez: comprueba cada
ubicación de cada bloque (también las copias), el índice final de cada
paquete, su paridad y las dos copias de cada ficha y de la configuración.
`--check --repair` rehace lo que falte o esté dañado.

Al restaurar, un nombre que pudiera escribir **fuera de DESTINO** (`..`, rutas
absolutas, `C:`...) no se extrae: un repositorio manipulado no puede tocar
nada fuera de la carpeta de destino.

### Ver y extraer

- `--list`: tabla de todas las copias (número, id, fecha, archivos, tamaño,
  datos nuevos).
- `--show`: **imagen** de una copia como árbol: solo lo que había en ese
  momento, con marcas frente a la anterior (`+` nuevo, `*` cambiado). Lo que
  se borró del origen **ya no aparece** en las copias siguientes (ni en
  `--show`, ni en `--browse`, ni al restaurar); sigue en las copias anteriores
  mientras se conserven (`--at`). `--path` y `--depth` para acotar.
- `--at`: número de la lista (`1` la más antigua, `-1` la última, `-2` la
  penúltima), id completo, o fecha `AAAA-MM-DD[ HH:MM]` (la última hasta
  entonces). Un número es siempre el de la lista.
- `--restore`: reconstruye todo o parte (`--path`, repetible) en DESTINO.
  Lo que ya esté igual no se reescribe (se puede repetir y reanudar); con
  `--verify-existing-sha256` se comprueba también su contenido. DESTINO queda
  bloqueado mientras se extrae, y no puede ser el repositorio ni estar dentro
  de él (un nombre que pudiera salir de DESTINO nunca se extrae).
- `--browse`: explorador interactivo. Eliges copia, navegas por las carpetas
  tal como estaban, marcas (`m 3,5`), ves lo marcado (`l`) y extraes
  (`x DESTINO`).

### Retención

`--keep N` (las últimas N) y `--keep-daily/--keep-weekly/--keep-monthly N` (la
última de cada día/semana/mes). La retención se aplica a las copias de **cada
origen por separado** (varios orígenes pueden compartir un repositorio: la
deduplicación es común). La última copia de cada origen nunca se borra, y la
recién hecha tampoco. Con `--keep*` en cada `--backup` la poda es
**automática** y solo afecta a ese origen (o se lanza sola con `--prune`).

Al podar, el repositorio **se recompacta**:

- los paquetes que ya no tienen ningún bloque en uso se borran enteros;
- los paquetes con menos del 60 % en uso se **reescriben** solo con lo que
  sigue vivo (con su paridad nueva) y el viejo se borra;
- los que tienen más del 60 % en uso se dejan como están: reescribirlos
  costaría más lectura y escritura de lo que ahorra.

Ejemplo real: 6 copias de 30 MB con 5 MB distintos en cada una ocupan 62 MB;
al podar a 1 copia quedan 36 MB (los 30 MB vivos más la paridad).

Si alguna parte del repositorio no se puede leer, la poda no borra nada
(antes `--check --repair`).

## 10. Códigos de salida

| Código | Significado |
|---|---|
| 0 | todo correcto |
| 1 | algún archivo con errores (o copia incompleta, o daños en el repositorio) |
| 2 | uso incorrecto o destino bloqueado por otra copia |
| 130 | interrumpido con Ctrl+C |

## 11. Limitaciones honestas

- Remotos FTP/WebDAV: sin bloqueo exclusivo real en el servidor (no lances
  dos copias a la vez hacia el mismo destino FTP/WebDAV).
- SFTP guarda las fechas en segundos: un archivo del mismo tamaño modificado
  dentro del mismo segundo no se detecta.
- No se copian permisos, propietarios ni atributos extendidos.
- El repositorio de copias no va cifrado: protégelo como el propio origen.
- Cada ejecución tarda en arrancar unas décimas de segundo (medido copiando
  una carpeta vacía: 0,28 s con `python CopyResume.py`, 0,13 s con
  `python cr.py`, que no vuelve a compilar el script; la orden de copia de
  Windows, 0,02 s). Con muchos archivos no se nota; para copiar un único
  archivo pequeño, la de Windows termina antes.
- Los archivos pequeños no se fuerzan al disco uno a uno (tampoco lo hace la
  copia de Windows: costaría mucho más). Si se va la luz durante una
  copia a un disco local, alguno de los últimos copiados puede quedar con su
  tamaño y su fecha pero vacío por dentro; repite esa copia con
  `--verify-existing-sha256`, que compara el contenido. Los grandes sí se
  fuerzan (apartado 3), y en rutas de red todos se escriben sin la caché de
  este equipo.
