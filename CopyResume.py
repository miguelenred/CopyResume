#!/usr/bin/env python3
# CopyResume 1.0.0 - http://miguelenred.es/copyresume
# Autoria / Authorship: Miguel Sanchez - tuvo la idea, revisa y prueba el
#   script, define como se trabaja y los criterios de calidad; desarrollo
#   asistido por inteligencia artificial.
#   Miguel Sanchez had the idea, reviews and tests the script and defines
#   how it should work; developed with AI assistance.
# Licencia / License: Apache License 2.0 (ver / see LICENSE).
#   Si clonas o copias el proyecto se agradece el comentario
#   "Powered by CopyResume" (mencion voluntaria, no obligatoria).
r"""
CopyResume.py
=============

ES: Copia y sincroniza archivos y carpetas (pensado para archivos GRANDES) con
    REANUDACION SIN PERDIDAS: si se corta la red o la VPN, se apaga el equipo
    o se mata el proceso, al volver a lanzar el MISMO comando sigue donde se
    quedo. Y hace COPIAS DE SEGURIDAD CON HISTORIAL (--backup): versiones
    incrementales por bloques, deduplicadas y comprimidas, con paridad de
    recuperacion, para ver y extraer cualquier momento.
    Origen y destino: carpetas locales, UNC (\\servidor\recurso), unidades o
    montajes de red, smb://, sftp://, scp://, ftp://, ftps://, ftpes://,
    webdav://, webdavs://.

EN: Copies and synchronises files and folders (designed for BIG files) with
    LOSSLESS RESUME: if the network or VPN drops, the computer shuts down or
    the process is killed, running the SAME command again continues where it
    stopped. It also makes VERSIONED BACKUPS (--backup): block-level,
    deduplicated, compressed incremental versions with recovery parity, to
    view and extract any point in time.
    Source and destination: local folders, UNC (\\server\share), mapped drives
    or network mounts, smb://, sftp://, scp://, ftp://, ftps://, ftpes://,
    webdav://, webdavs://.

Requiere / Requires: Python 3.9+. El nucleo no tiene dependencias / the core
    has no dependencies. Opcionales / optional:
        smb://            python -m pip install smbprotocol
        sftp:// y scp://  python -m pip install paramiko

Documentacion completa en docs/ (espanol e ingles) / Full documentation in
docs/ (Spanish and English).


PROTOCOLOS Y CREDENCIALES / PROTOCOLS AND CREDENTIALS
-----------------------------------------------------
    smb://[DOMINIO;]usuario[:clave]@servidor[:puerto]/RECURSO/ruta
        (alias smb2://, smb3://; el primer tramo es el recurso compartido)
    sftp://usuario[:clave]@servidor[:puerto]/ruta     (scp:// = igual, por SFTP)
    ftp:// | ftps:// (TLS implicito) | ftpes:// (TLS explicito)
    webdav:// | dav:// (http) | webdavs:// | davs:// (https)

ES: - smb:// abre SU PROPIA conexion con las credenciales que le des: no usa
      la sesion de Windows, ni las unidades mapeadas, ni las credenciales
      guardadas. Funciona aunque tu sesion de Windows NO este autenticada en
      ese recurso, o lo este con otro usuario (sin el error 1219). Igual en
      Windows, Linux y macOS. Sin usuario: Kerberos/inicio de sesion
      integrado si el sistema lo tiene.
    - Credenciales, por prioridad: la URL > --src-user/--src-password* o
      --dst-user/--dst-password* > --user/--password/--password-file >
      variables COPYRESUME_SRC_PASSWORD / COPYRESUME_DST_PASSWORD /
      COPYRESUME_PASSWORD > pregunta por teclado sin eco (--ask-password, y
      siempre en SMB con usuario y sin clave en una consola). La clave nunca
      se muestra ni se guarda en los logs.
    - SMB: --smb-auth negotiate|ntlm|kerberos, --smb-encrypt (exigir SMB3
      cifrado). Usuario de dominio: DOMINIO\usuario o usuario@dominio.
    - SMB en Windows: --smb-client auto|windows|python (y --src-smb-client,
      --dst-smb-client para un solo lado). auto (por defecto): con una ruta
      \\servidor\recurso se prueban los dos clientes unos segundos y se usa
      el mas rapido (el de Windows usa una sola conexion por servidor; smb://
      una por hilo; smb:// entra con
      el usuario de la sesion de Windows o el de --user). El ganador se
      recuerda 15 minutos (por si repites el mismo comando seguido) en
      %LOCALAPPDATA%\CopyResume\cliente-smb.json. windows: siempre el
      cliente de Windows (una URL smb:// se usa como \\servidor\recurso).
      python: siempre smb://.
    - SFTP: clave de usuario o claves SSH (--ssh-key, agente, ~/.ssh/id_*).
      La huella del servidor se comprueba con ~/.ssh/known_hosts: uno nuevo se
      anota; una huella DISTINTA se rechaza (posible suplantacion).
    - Caracteres especiales en la clave de la URL (: / @ # ? %): codificalos
      como %XX o usa --password-file.
EN: - smb:// opens ITS OWN connection with the credentials you give it: it
      does not use the Windows session, mapped drives or saved credentials.
      It works even if your Windows session is NOT authenticated on that
      share, or is with another user (no error 1219). Same on Windows, Linux
      and macOS. Without a user: Kerberos/integrated login if available.
    - Credentials, by priority: the URL > --src-user/--src-password* or
      --dst-user/--dst-password* > --user/--password/--password-file >
      COPYRESUME_SRC_PASSWORD / COPYRESUME_DST_PASSWORD / COPYRESUME_PASSWORD
      > silent keyboard prompt (--ask-password, and always for SMB with a user
      and no password on a console). Passwords are never shown or logged.
    - SMB: --smb-auth negotiate|ntlm|kerberos, --smb-encrypt (require SMB3
      encryption). Domain user: DOMAIN\user or user@domain.
    - SMB on Windows: --smb-client auto|windows|python (and --src-smb-client,
      --dst-smb-client for one side). auto (default): with a \\server\share
      path both clients are tried for a few seconds and the faster one is used
      (the Windows client uses one connection per server; smb:// one per
      thread; smb:// logs in as the
      Windows session user or the --user one). The winner is remembered for
      15 minutes (in case you repeat the same command right away) in
      %LOCALAPPDATA%\CopyResume\cliente-smb.json. windows: always the
      Windows client (an smb:// URL is used as \\server\share). python:
      always smb://.
    - SFTP: password or SSH keys (--ssh-key, agent, ~/.ssh/id_*). The server
      key is checked against ~/.ssh/known_hosts: a new one is recorded; a
      DIFFERENT one is refused (possible impersonation).
    - Special characters in a URL password (: / @ # ? %): encode them as %XX
      or use --password-file.

    Ej./E.g.:
      python CopyResume.py D:\vm "smb://EMPRESA;ana@nas/copias/vm" --password-file clave.txt
      python CopyResume.py D:\vm smb://nas/copias/vm --user "EMPRESA\ana" --ask-password
      python CopyResume.py sftp://ana@servidor/datos D:\datos --ssh-key ~/.ssh/id_ed25519


LIMITACIONES POR PROTOCOLO / PROTOCOL LIMITATIONS
--------------------------------------------------
ES: - Local, UNC, montajes, smb:// y sftp://: motor completo de bloques en
      paralelo (cada hilo con su propia conexion en smb:// y sftp://), diario,
      reanudacion por bloques, --delta, espejo y bloqueo del destino (que
      tambien protege frente a otros equipos).
    - FTP/FTPS/FTPES: varios archivos a la vez, cada uno con su conexion
      (--file-threads); reanudacion sin perdidas con
      REST/APPE (se comprueba el final de lo ya subido antes de seguir);
      --delta reescribe bloques con REST+STOR; el servidor debe tener SIZE y
      NLST. La fecha se conserva si el servidor tiene MFMT; si no, se usa un
      indice en DESTINO/.copyresume.
    - WebDAV: varios archivos a la vez; descargas reanudables (Range); subidas
      reanudables y --delta solo si el servidor admite actualizacion parcial
      (PATCH con X-Update-Range o PUT con Content-Range); si no, cada
      archivo se sube entero. Publicacion con MOVE (con respaldo GET+PUT).
    - FTP y WebDAV: sin bloqueo exclusivo real en el servidor (no lances dos
      copias a la vez hacia el mismo destino FTP/WebDAV).
    - FTP y WebDAV con --mirror: los archivos movidos se vuelven a subir y
      las carpetas sobrantes se quedan (vacias). Un archivo pequeno (hasta
      --block-mb) cortado a medias se vuelve a subir entero. --update solo si
      el destino guarda fechas fiables (FTP con MFMT).
    - Todos: no se copian permisos, propietarios ni atributos extendidos.
      --fs-freeze y --require-mount solo con rutas locales.
EN: - Local, UNC, mounts, smb:// and sftp://: full parallel block engine
      (each thread with its own connection on smb:// and sftp://), journal,
      block-level resume, --delta, mirror and destination lock (which also
      protects against other machines).
    - FTP/FTPS/FTPES: several files at once, each with its own connection
      (--file-threads); lossless resume with REST/APPE (the
      tail of what was uploaded is checked before continuing); --delta
      rewrites blocks with REST+STOR; the server must support SIZE and NLST.
      Dates are kept if the server has MFMT; otherwise an index in
      DEST/.copyresume is used.
    - WebDAV: several files at once; resumable downloads (Range); resumable
      uploads and --delta only if the server supports partial updates
      (PATCH with X-Update-Range or PUT with Content-Range); otherwise
      every file is uploaded whole. Publish with MOVE (GET+PUT fallback).
    - FTP and WebDAV: no real exclusive lock on the server (do not run two
      copies at once towards the same FTP/WebDAV destination).
    - FTP and WebDAV with --mirror: moved files are uploaded again and extra
      folders are left (empty). An interrupted small file (up to --block-mb)
      is uploaded again in full. --update only if the destination keeps
      reliable dates (FTP with MFMT).
    - All: permissions, owners and extended attributes are not copied.
      --fs-freeze and --require-mount only with local paths.

Plataformas / Platforms: Windows, Linux y macOS. En Windows se usan rutas
    largas (prefijo \\?\) cuando una ruta supera los 260 caracteres / on
    Windows long paths (\\?\ prefix) are used beyond 260 characters.


COMO FUNCIONA / HOW IT WORKS
----------------------------
ES: - PLAN AUTOMATICO: mira el tamano de cada archivo y el tipo de destino.
      Los pequenos (caben en un bloque) se copian muchos a la vez; los
      grandes, por bloques en paralelo con diario. Las dos colas trabajan a
      la vez. Hilos automaticos: 2 en Windows (local y UNC), 4 en
      Linux/macOS, 8 con smb:// y sftp://.
    - El destino se escanea UNA vez (tamano y fecha de cada archivo vienen en
      el listado de cada carpeta): una sincronizacion de miles de archivos no
      hace un viaje de red por archivo.
    - Escribe directamente en <nombre>.cpypart y al terminar lo renombra a
      <nombre> (atomico, con la fecha del origen). No trocea el archivo ni
      necesita el doble de espacio.
    - Diario <nombre>.cpypart.state: cada bloque se anota con su CRC32 cuando
      ya esta escrito y sincronizado. Si el proceso muere solo se pierden los
      bloques a medias. Al reanudar NO relee todo: verifica los ultimos.
    - Al reanudar comprueba que el origen NO ha cambiado (tamano, fecha y
      huella del primer y ultimo MB). Si cambio, ese archivo empieza de cero.
    - Cortes de red, USB desconectados, servidores que se reinician: se
      espera a que vuelvan (en red, sin limite) y la copia sigue sola. Los
      errores permanentes (permisos, disco lleno...) se notifican y se pasa
      al siguiente.
    - --delta (y --sync): solo reescribe los bloques que cambiaron, en TODOS
      los protocolos. Guarda huellas de bloques en DESTINO/.copyresume para
      saber que cambio leyendo solo el origen.
    - ARCHIVOS EN USO: un archivo bloqueado por otro programa en Windows se
      copia automaticamente desde una instantanea VSS (como administrador).
    - --mirror detecta archivos movidos o renombrados y los mueve dentro del
      destino en vez de volver a copiarlos.
    - Progreso por archivo y TOTAL: porcentaje, tiempo transcurrido, tiempo
      restante y velocidad.
    - Bloqueo del destino: dos ejecuciones nunca escriben lo mismo (tambien
      si una trabaja en una carpeta de la otra: se ve al empezar); los
      bloqueos de procesos muertos se recuperan solos.
    - Detecta nombres que solo cambian mayusculas (en SMB/Windows serian el
      mismo archivo): avisa y no deja perder datos.
EN: - AUTOMATIC PLAN: looks at each file's size and the kind of destination.
      Small files (fit in one block) are copied many at once; large ones in
      parallel blocks with a journal. Both queues run at the same time.
      Automatic threads: 2 on Windows (local and UNC), 4 on Linux/macOS,
      8 for smb:// and sftp://.
    - The destination is scanned ONCE (each folder listing carries sizes and
      dates): syncing thousands of files does not cost a round trip each.
    - Writes straight into <name>.cpypart and renames it to <name> when done
      (atomic, with the source date). No splitting, no need for twice the
      space.
    - Journal <name>.cpypart.state: each block is recorded with its CRC32 once
      written and synced. If the process dies only in-flight blocks are lost.
      On resume it does NOT re-read everything: it checks the last blocks.
    - On resume it checks the source has NOT changed (size, date and a
      fingerprint of the first and last MB). If it changed, it restarts.
    - Network drops, unplugged USB drives, rebooting servers: it waits for
      them (over a network, without limit) and the copy goes on by itself.
      Permanent errors (permissions, disk full...) are reported and the next
      file is processed.
    - --delta (and --sync): only rewrites changed blocks, with EVERY protocol.
      Block fingerprints are kept in DEST/.copyresume to know what changed by
      reading only the source.
    - FILES IN USE: a file locked by another program on Windows is copied
      automatically from a VSS snapshot (as administrator).
    - --mirror detects moved or renamed files and moves them inside the
      destination instead of copying them again.
    - Per-file and TOTAL progress: percentage, elapsed time, remaining time
      and speed.
    - Destination lock: two runs never write the same thing (also when one
      works in a folder of the other: seen at the start); locks from dead
      processes are recovered automatically.
    - Detects names differing only by case (the same file on SMB/Windows):
      warns and refuses to lose data.


USO / USAGE
-----------
    python CopyResume.py ORIGEN DESTINO [opciones / options]
    python CopyResume.py ORIGEN REPOSITORIO --backup [--keep N]
    python CopyResume.py REPOSITORIO --list | --show | --browse | --prune | --check
    python CopyResume.py REPOSITORIO DESTINO --restore [--at COPIA] [--path RUTA]


ARGUMENTOS / ARGUMENTS
----------------------
ORIGEN / SOURCE
    ES: Carpeta, archivo o URL remota. Si es una carpeta se copia su CONTENIDO
        (con subcarpetas) dentro de DESTINO.
    EN: Folder, file or remote URL. If it is a folder, its CONTENTS (with
        subfolders) are copied into DESTINATION.
    Ej./E.g.:  D:\datos   /home/ana/fotos   C:\vm\disco.img   smb://nas/datos

DESTINO / DESTINATION
    ES: Carpeta de destino o URL remota. Una carpeta local debe existir
        (salvo con --sync: asi se detecta un recurso de red no montado); una
        carpeta FTP/WebDAV se crea si falta. Si ORIGEN es un archivo, DESTINO
        puede ser una carpeta o (local, SMB, SFTP) la ruta del archivo final
        (acabada en / o \ es siempre una carpeta).
    EN: Destination folder or remote URL. A local folder must exist (except
        with --sync: this detects an unmounted network share); an FTP/WebDAV
        folder is created if missing. If SOURCE is a file, DEST can be a
        folder or (local, SMB, SFTP) the final file path (ending in / or \ is
        always a folder).
    Ej./E.g.:  \\NAS\copias\datos   /mnt/nas/fotos   sftp://ana@srv/copias


FILTROS / FILTERS
-----------------
--include PATRON / PATTERN      (repetible / repeatable)
    ES: Copia SOLO los archivos que coincidan con algun --include (y todo lo
        que haya dentro de una CARPETA que coincida). Las carpetas se recorren
        siempre, salvo que se excluyan.
    EN: Copies ONLY files matching at least one --include (and everything
        inside a matching FOLDER). Folders are always walked unless excluded.
    Ej./E.g.:  --include "*.pdf" --include "*.docx"
               --include "re:\.(jpe?g|png|heic)$"

--exclude PATRON / PATTERN      (repetible / repeatable)
    ES: Excluye archivos o carpetas. --exclude gana siempre a --include. Una
        carpeta excluida no se recorre (ni se toca en el destino con --mirror).
    EN: Excludes files or folders. --exclude always wins over --include. An
        excluded folder is not walked (nor touched in the destination by --mirror).
    Ej./E.g.:  --exclude "*.tmp" --exclude "~$*" --exclude "Thumbs.db"
               --exclude "node_modules" --exclude "docs/borradores"
               --exclude "re:(^|/)\.git/"

--filter-file ARCHIVO      (repetible / repeatable)
    ES: Lee patrones de un archivo (UTF-8), una regla por linea:
        "include PATRON" o "exclude PATRON" (tambien se aceptan --include y
        --exclude); las lineas vacias y las que empiezan por # se ignoran, y
        " # comentario" al final de una linea tambien (con espacio antes y
        despues; en una linea re: no se toca nada). Los patrones se anaden a
        los --include/--exclude de la linea de comandos.
    EN: Read patterns from a file (UTF-8), one rule per line: "include PATTERN"
        or "exclude PATTERN" (--include/--exclude also accepted); blank lines
        and lines starting with # are ignored, and so is a trailing
        " # comment" (with a space before and after; a re: line is never
        touched). Patterns are added to the command-line --include/--exclude.
    Ej./E.g.:  --filter-file filtros.txt
        filtros.txt:
            # basura comun / common junk
            exclude *.tmp
            exclude re:(^|/)(node_modules|\.git)/
            include re:\.(pdf|docx)$

    Tipos de patron / Pattern types (no distinguen mayusculas / case-insensitive):

    1) Comodines / Wildcards:  *  ?  [abc]  [!abc]
       ES: - Sin "/" (*.log, temp, ~$*): se compara con el NOMBRE del archivo o
             carpeta, en cualquier nivel.
           - Con "/" (docs/temp, docs/*.log): se compara con la RUTA relativa al
             origen, usando "/" como separador (tambien en Windows). Ahi "*" y
             "?" no pasan de una carpeta a otra (docs/*.log no incluye
             docs/2024/a.log); "**" si (docs/**/*.log incluye docs/a.log y
             docs/2024/a.log).
           - Excluir una carpeta excluye todo lo que contiene.
       EN: - Without "/" (*.log, temp, ~$*): matched against the file or folder
             NAME, at any depth.
           - With "/" (docs/temp, docs/*.log): matched against the path relative
             to the source, using "/" as separator (on Windows too). There "*"
             and "?" do not cross folders (docs/*.log does not include
             docs/2024/a.log); "**" does (docs/**/*.log includes docs/a.log
             and docs/2024/a.log).
           - Excluding a folder excludes everything inside it.

    2) Expresion regular / Regular expression:  prefijo / prefix  "re:"
       ES: - Sintaxis del modulo "re" de Python; se busca (re.search) en
             cualquier parte de la RUTA relativa, con "/" como separador.
             Usa ^ y $ para anclar.
           - Las CARPETAS se comparan con una "/" final ("fotos/2019/"), y los
             archivos sin ella ("fotos/2019/a.jpg"). Asi un patron que acaba en
             "/" solo afecta a carpetas, y uno que acaba en "$" solo a archivos.
           - "(^|/)" significa "al principio o tras una carpeta" = cualquier nivel.
           - Para distinguir mayusculas usa (?-i:...), p. ej. "re:(?-i:README)".
       EN: - Python "re" syntax; searched (re.search) anywhere in the relative
             PATH, with "/" as separator. Use ^ and $ to anchor.
           - FOLDERS are matched with a trailing "/" ("fotos/2019/"), files
             without it ("fotos/2019/a.jpg"). So a pattern ending in "/" only
             affects folders and one ending in "$" only affects files.
           - "(^|/)" means "at the start or after a folder" = at any depth.
           - For case-sensitive matching use (?-i:...), e.g. "re:(?-i:README)".

       Ejemplos / Examples:
         --exclude "re:\.(tmp|bak|part)$"         archivos .tmp .bak .part / files
         --exclude "re:(^|/)node_modules/"        carpeta a cualquier nivel / folder at any depth
         --exclude "re:^fotos/20(0\d|1[0-8])/"    fotos/2000 ... fotos/2018
         --exclude "re:(^|/)~\$"                  temporales de ofimatica / office temp files
         --include "re:\.(docx?|xlsx?|pdf)$"      solo documentos / documents only
         --include "re:^proyectos/[^/]+/final/"   solo .../final/ de cada proyecto

    Comillas / Quoting:
       ES: Pon SIEMPRE el patron entre comillas para que la consola no lo expanda.
           bash/zsh: comillas simples '...'.  cmd: comillas dobles "...".
           PowerShell: comillas simples '...'.
       EN: ALWAYS quote the pattern so the shell does not expand it.
           bash/zsh: single quotes '...'.  cmd: double quotes "...".
           PowerShell: single quotes '...'.
           Si la consola te pasa \*.txt (cmd, PowerShell, Windows) tambien
           funciona: la barra invertida delante de un comodin se ignora, y una
           barra invertida normal (docs\temp) es un separador de ruta.
           If your shell gives you \*.txt (cmd, PowerShell, Windows) it also
           works: a backslash before a wildcard is ignored, and a plain
           backslash (docs\temp) is a path separator.

MODO ESPEJO / MIRROR MODE
-------------------------
--mirror
    ES: Deja DESTINO igual que ORIGEN: ademas de copiar, crea las carpetas
        vacias y retira lo que sobra en el destino a una cuarentena
        (DESTINO/.mirror-trash/<fecha>/) en vez de borrarlo. Un archivo movido
        o renombrado en el origen se MUEVE dentro del destino (no se vuelve a
        copiar; se confirma comparando trozos de todo el archivo, sin
        releerlo entero); si estaba copiado a medias, su parcial se va con el
        y sigue donde iba. Lo excluido por los filtros NO se toca. Si hubo errores en la
        copia, el espejo no se aplica. Solo con ORIGEN carpeta. Vale con
        destinos locales, UNC, SMB, SFTP, FTP y WebDAV. Recomendado: probar
        antes con --dry-run.
    EN: Makes DESTINATION identical to SOURCE: besides copying, it creates
        empty folders and moves extra items to a quarantine
        (DEST/.mirror-trash/<date>/) instead of deleting them. A file moved or
        renamed in the source is MOVED inside the destination (not copied
        again; confirmed by comparing pieces of the whole file, without
        re-reading it all); if it was half copied, its partial goes with it
        and carries on. Anything excluded by the filters is NOT touched. If the copy
        had errors, mirroring is skipped. SOURCE must be a folder. Works with
        local, UNC, SMB, SFTP, FTP and WebDAV destinations. Recommended: try
        it first with --dry-run.
    Ej./E.g.:  --mirror --dry-run          (ver que haria / preview)
               --mirror                    (aplicar / apply)

--mirror-delete-delay DIAS / DAYS       (por defecto / default 7)
    ES: Dias que se conserva lo retirado en la cuarentena antes de borrarlo
        definitivamente. 0 = borrar directamente, sin cuarentena (peligroso).
        Solo se purgan cuarentenas creadas por CopyResume.
    EN: Days removed items are kept in quarantine before being permanently
        deleted. 0 = delete right away, no quarantine (dangerous). Only
        quarantines created by CopyResume are purged.
    Ej./E.g.:  --mirror --mirror-delete-delay 30

--no-empty-dirs
    ES: No crea en DESTINO las carpetas del origen que estan vacias (con
        --mirror tampoco las crea; las que ya existan se conservan).
    EN: Do not create in DESTINATION the source folders that are empty (with
        --mirror they are not created either; existing ones are kept).
    Ej./E.g.:  --mirror --no-empty-dirs


SINCRONIZACION Y COMPARACION / SYNC AND COMPARISON
---------------------------------------------------
--sync
    ES: Crea DESTINO si no existe y copia solo las diferencias (activa
        --delta). No borra sobrantes (para eso esta --mirror; se combinan).
    EN: Creates DESTINATION if missing and copies only the differences
        (enables --delta). Does not delete extras (use --mirror; both combine).
    Ej./E.g.:  --sync      --sync --mirror

--delta
    ES: Si el archivo ya existe en el destino, solo reescribe los bloques que
        difieren, en TODOS los protocolos (local/UNC/SMB/SFTP comparando
        bloques; FTP con REST+STOR; WebDAV con actualizacion parcial si el
        servidor la tiene). Con las huellas de DESTINO/.copyresume sabe que
        cambio leyendo solo el origen. Si casi todo es distinto, deja de
        comparar y escribe directamente. El parcial .cpypart con el archivo
        viejo nunca se borra: se reutiliza al repetir. No se usa delta sobre
        enlaces simbolicos ni archivos con enlaces duros.
    EN: If the file already exists at the destination, only the differing
        blocks are rewritten, with EVERY protocol (local/UNC/SMB/SFTP by
        comparing blocks; FTP with REST+STOR; WebDAV with partial updates when
        the server has them). With the fingerprints in DEST/.copyresume it
        knows what changed by reading only the source. If almost everything
        differs, it stops comparing and just writes. The .cpypart partial
        holding the old file is never deleted: it is reused on the next run.
        Delta is not used on symlinks or hard-linked files.
    Ej./E.g.:  --delta      (o con --sync / or with --sync)

--no-manifest
    ES: Con --sync/--delta, no guardar huellas de bloques en
        DESTINO/.copyresume (sin ellas --delta tiene que releer el destino).
        Sin --sync ni --delta no se guardan nunca.
    EN: With --sync/--delta, do not keep block fingerprints in
        DEST/.copyresume (--delta must then re-read the destination). Without
        --sync or --delta they are never kept.

--size-only
    ES: Un archivo se da por actual solo si el tamano coincide (ignora las
        fechas). Por defecto se comparan tamano y fecha, con la precision real
        de cada sistema de archivos (FAT 2 s, SFTP 1 s, NTFS/SMB/APFS/ext4
        microsegundos).
    EN: Treat a file as up to date when the size matches (dates ignored). By
        default size and date are compared, with each filesystem's real
        precision (FAT 2 s, SFTP 1 s, NTFS/SMB/APFS/ext4 microseconds).
    Ej./E.g.:  --size-only

--update
    ES: No sobrescribe si el destino es mas reciente que el origen.
    EN: Do not overwrite when the destination is newer.

--ask
    ES: Pregunta antes de sustituir un archivo que ya existe en destino (por
        defecto sustituye en silencio). Respuestas: sustituir / no (este) /
        siempre / no sustituir ninguno mas. Pregunta de una en una. Sin
        teclado (tuberia, tarea programada) no sustituye ninguno.
    EN: Ask before replacing an existing destination file (by default it
        replaces silently). Answers: replace / no (this one) / always / never
        replace any more. One question at a time. Without a keyboard (pipe,
        scheduled task) it replaces none.

--ignore-name-collisions
    ES: Permite nombres que solo cambian mayusculas (en SMB/Windows uno
        sobrescribiria al otro: peligroso).
    EN: Allow names differing only by case (on SMB/Windows one would
        overwrite the other: dangerous).


COPIAS DE SEGURIDAD CON HISTORIAL / VERSIONED BACKUPS
-----------------------------------------------------
    python CopyResume.py ORIGEN REPOSITORIO --backup [--keep 30]
    python CopyResume.py REPOSITORIO --list
    python CopyResume.py REPOSITORIO --show [--at COPIA] [--path RUTA] [--depth N]
    python CopyResume.py REPOSITORIO --browse
    python CopyResume.py REPOSITORIO DESTINO --restore [--at COPIA] [--path RUTA ...]
    python CopyResume.py REPOSITORIO --prune --keep 7 --keep-weekly 4 --keep-monthly 12
    python CopyResume.py REPOSITORIO --check [--verify-sha256] [--repair] [--repair-from CARPETA]

ES: - El repositorio puede estar en local, UNC, smb://, sftp://, ftp:// o
      webdav://; el origen tambien puede ser remoto.
    - Por BLOQUES con deduplicacion global (SHA-256): cada bloque se guarda
      una sola vez en todo el repositorio. Un disco de 200 GB que cambia
      30 MB ocupa ~30 MB mas por copia; un archivo duplicado, nada.
    - Incremental: lo que tiene el mismo tamano y fecha que en la copia
      anterior ni se lee. Compresion rapida (zlib nivel 1) solo donde ahorra.
      Bloques agrupados en paquetes de ~32 MB. Reanudable si se corta.
    - Cada copia es COMPLETA (no una cadena de diferencias): un bloque danado
      solo afecta a los archivos que contienen ese bloque exacto.
    - Resistencia: paridad por paquete (--parity, 1 de cada 16: un bloque
      danado por grupo se reconstruye solo), copia doble de arboles, listas,
      fichas y configuracion, paquetes con su propio indice, --check --repair
      y --repair-from. Si un bloque es irrecuperable, --restore extrae el
      resto del archivo como nombre.DANADO con un informe de los bytes
      afectados (nombre.DANADO.txt).
    - Un archivo que no se puede leer conserva su version anterior y la copia
      queda marcada INCOMPLETA (salida 1).
EN: - The repository can live locally, on UNC, smb://, sftp://, ftp:// or
      webdav://; the source can be remote too.
    - BLOCK level with global deduplication (SHA-256): every block is stored
      once in the whole repository. A 200 GB disk that changes 30 MB takes
      ~30 MB more per backup; a duplicated file, nothing.
    - Incremental: files with the same size and date as in the previous
      backup are not even read. Fast compression (zlib level 1) only where it
      saves space. Blocks grouped in ~32 MB packs. Resumable if interrupted.
    - Every backup is COMPLETE (not a chain of diffs): a damaged block only
      affects the files containing that exact block.
    - Resilience: per-pack parity (--parity, 1 per 16: one damaged block per
      group is rebuilt automatically), double copy of trees, lists, records
      and configuration, self-indexed packs, --check --repair and
      --repair-from. If a block is unrecoverable, --restore extracts the rest
      of the file as name.DANADO with a report of the affected bytes
      (name.DANADO.txt).
    - A file that cannot be read keeps its previous version and the backup
      is marked INCOMPLETE (exit 1).

--backup                 ES: nueva copia de ORIGEN en REPOSITORIO (se crea
                             si no existe)    EN: new backup of SOURCE
--list                   ES: tabla de copias  EN: table of backups
--show                   ES: arbol de una copia tal como era (+ nuevo,
                             * cambiado); lo borrado del origen ya no sale
                         EN: tree of a backup as it was (+ new, * changed);
                             items deleted from the source are not listed
--browse                 ES: explorador interactivo (elegir copia, navegar,
                             m N = marcar, l = ver marcados, x DESTINO =
                             extraer)   EN: interactive browser
--restore                ES: reconstruir todo o parte en DESTINO (repetible
                             y reanudable; DESTINO queda bloqueado y no puede
                             ser el repositorio ni estar dentro de el)
                         EN: rebuild all or part into DEST (repeatable and
                             resumable; DEST is locked and cannot be the
                             repository nor be inside it)
--at COPIA               ES: numero de --list (1 = la mas antigua, -1 = la
                             ultima, -2 = la penultima), id completo, o fecha
                             AAAA-MM-DD[ HH:MM] (la ultima hasta entonces).
                             Un numero es siempre el de la lista.
                         EN: number, id or date (the latest up to then)
--path RUTA              ES: solo esta carpeta o archivo (repetible)
                         EN: only this folder or file (repeatable)
--depth N                ES: niveles a mostrar con --show  EN: tree depth
--keep N                 ES: conservar las ultimas N (de cada origen)
                         EN: keep the last N (of each source)
--keep-daily/--keep-weekly/--keep-monthly N
                         ES: y la ultima de cada dia/semana/mes
                         EN: and the last one per day/week/month
--prune                  ES: aplicar la retencion sin hacer copia; borra los
                             bloques que ya no usa nadie y reempaqueta
                         EN: apply retention only; frees and repacks
--check                  ES: comprobar (con --verify-sha256 relee cada
                             paquete: todas las copias, paridad e indices)
                         EN: check (with --verify-sha256 re-reads every pack:
                             all copies, parity and indexes)
--repair                 ES: con --check: regenerar indices y reescribir
                             sanos los bloques reparados
                         EN: with --check: rebuild indexes, rewrite repaired
--repair-from CARPETA    ES: con --check: rescatar bloques de otra carpeta
                         EN: with --check: rescue blocks from another folder
--parity N               ES: 1 bloque de paridad por cada N (16; 0 = sin
                             paridad); en un repositorio que ya existe se
                             guarda para los paquetes nuevos
                         EN: 1 parity block per N (16; 0 = none); on an
                             existing repository it is saved for new packs
--chunk-kb KB            ES: tamano de bloque al crear el repositorio (1024)
                         EN: block size when creating the repository (1024)


RENDIMIENTO / PERFORMANCE
-------------------------
--threads N             (auto: 2 local y UNC en Windows, 4 Linux/macOS,
                         8 smb:// y sftp://)
    ES: Bloques que se copian a la vez en los archivos grandes (en smb:// y
        sftp:// cada uno con su propia conexion). En Windows cada bloque ya
        va con varias peticiones en camino: con 2, uno se lee mientras otro
        se escribe, y mas solo gastan CPU. En VPN con mucha latencia y
        smb:// o sftp://, subirlo suele ayudar. Cada hilo usa aprox. un
        bloque de memoria. Entre dos archivos grandes no hay paron: el
        siguiente empieza cuando al anterior solo le quedan sus ultimos
        bloques.
    EN: Blocks copied at once for big files (on smb:// and sftp:// each with
        its own connection). On Windows every block already has several
        requests in flight: with 2, one is read while another is written,
        and more only use CPU. On high-latency VPNs with smb:// or sftp://,
        raising it usually helps. Each thread uses about one block of
        memory. No stall between two big files: the next one starts when
        the previous one only has its last blocks left.
    Ej./E.g.:  --threads 12

--file-threads N        (auto: 4 local, 8 red / network: UNC, smb://, sftp://;
                         16 si el destino tarda 10 ms o mas / if it takes 10 ms+;
                         FTP/WebDAV: 4, 8 si un lado tarda 10 ms o mas)
    ES: Archivos pequenos copiados a la vez (mientras los grandes avanzan por
        bloques). Subelo (16-32) con miles de archivos pequenos por red. En
        FTP/WebDAV, archivos a la vez, cada uno con su propia conexion (si el
        servidor admite menos, se usan las que acepte).
    EN: Small files copied at once (while big ones advance in blocks). Raise
        it (16-32) for thousands of small files over a network. On
        FTP/WebDAV, files at once, each with its own connection (if the server
        accepts fewer, the ones it accepts are used).
    Ej./E.g.:  --file-threads 16

--block-mb MB           (por defecto / default 16)
    ES: Tamano de bloque: unidad de reanudacion y de --delta, y limite entre
        archivo "pequeno" y "grande". Cambiarlo con una copia a medias obliga
        a empezar ese archivo de cero.
    EN: Block size: unit of resume and --delta, and the limit between "small"
        and "big" files. Changing it mid-copy restarts that file from zero.
    Ej./E.g.:  --block-mb 4     (red inestable / flaky network)
               --block-mb 64    (red estable y rapida / fast stable network)

--buffered-io
    ES: En Windows se lee y se escribe SIN la cache del sistema:
        en rutas UNC y unidades de red se escribe siempre asi
        (en orden, varias peticiones en camino a la vez; con la cache,
        Windows la vacia en trozos pequenos, uno detras de otro); en disco
        local, los archivos grandes se leen y se escriben asi (con la cache
        los datos pasan por la memoria y se leen en trozos pequenos) y los
        pequenos de 1 MB o mas se copian asi. Esta opcion vuelve a usar la
        cache. Si el origen o el destino no lo admiten, se cambia solo.
    EN: On Windows data is read and written WITHOUT the system cache:
        on UNC paths and mapped drives writes always go this way
        (in order, several requests in flight at once; through the cache,
        Windows flushes it in small pieces, one after another); on local
        disks, big files are read and written this way (through the cache
        data goes through memory and is read in small pieces) and small
        files of 1 MB or more are copied this way. This option uses the
        cache again. If the source or the destination does not support it,
        it switches by itself.

--bwlimit LIMITE         (por defecto / default 0 = sin limite)
    ES: Limita el ancho de banda total hacia el destino, en KB/s. Sufijos K,
        M, G (binarios); B = bytes/s.
    EN: Limits total bandwidth towards the destination, in KB/s. K, M, G
        suffixes (binary); B = bytes/s.
    Ej./E.g.:  --bwlimit 5M      --bwlimit 500      --bwlimit 64000B


VERIFICACION / VERIFICATION
---------------------------
--verify-tail N         (por defecto / default 4; 2 en destinos de red / on network)
    ES: Al reanudar, cuantos de los ultimos bloques anotados se releen y
        comprueban. 0 = ninguno. (Un bloque solo se anota despues de
        forzarlo a disco; en una VPN cada bloque releido es un viaje.)
    EN: On resume, how many of the last recorded blocks are re-read and
        checked. 0 = none. (A block is only recorded after it was forced to
        disk; over a VPN every re-read block costs a transfer.)

--verify-all
    ES: Al reanudar, comprueba TODOS los bloques ya copiados (lento).
    EN: On resume, check ALL already-copied blocks (slow).

--verify-final
    ES: Al terminar cada archivo, relee sus bloques del destino y recopia los
        que fallen.
    EN: When each file finishes, re-read its blocks from the destination and
        copy failing ones again.

--verify-sha256
    ES: Al terminar cada archivo, compara el SHA-256 completo de origen y
        destino (los dos a la vez y con varios hilos). La comprobacion mas
        fiable. Con --backup relee lo recien guardado; con --check relee todo
        el repositorio.
    EN: When each file finishes, compare the full SHA-256 of source and
        destination (both at once, several threads). The most reliable check.
        With --backup it re-reads what was just stored; with --check, the
        whole repository.

--verify-existing-sha256
    ES: Para decidir si un archivo YA esta al dia, compara tambien su SHA-256
        (detecta cambios que no alteran tamano ni fecha). Muy lento.
    EN: To decide whether a file is ALREADY up to date, also compare its
        SHA-256 (detects changes keeping size and date). Very slow.
    Ej./E.g.:  --verify-existing-sha256      (p. ej. una vez al mes / monthly)


ARCHIVOS EN USO / FILES IN USE
------------------------------
--snapshot [auto|always|never]     (por defecto / default auto)
    ES: auto: un archivo bloqueado por otro programa en Windows (un correo
        abierto, el disco de una maquina virtual en marcha...) se copia desde
        una instantanea VSS, creada una vez por ejecucion y borrada al
        terminar (necesita administrador; si no, avisa y copia el resto).
        always: todo el origen desde la instantanea (imagen coherente); en
        macOS usa una instantanea APFS (sudo) y, si no se puede crear, avisa y
        copia directamente. never (= --no-snapshot): desactivado. En Linux
        los archivos en uso se leen sin problema.
    EN: auto: a file locked by another program on Windows (an open mailbox, a
        running virtual machine disk...) is copied from a VSS snapshot,
        created once per run and deleted at the end (needs administrator;
        otherwise it warns and copies the rest). always: the whole source from
        the snapshot (consistent image); on macOS an APFS snapshot (sudo) and,
        if it cannot be created, it warns and copies directly. never
        (= --no-snapshot): disabled. On Linux files in use are read normally.

--fs-freeze
    ES: (Linux, root) congela el sistema de archivos del origen durante cada
        archivo para una imagen coherente.
    EN: (Linux, root) freezes the source filesystem during each file for a
        consistent image.


CORTES DE RED Y SEGURIDAD / NETWORK DROPS AND SAFETY
----------------------------------------------------
Sin estas dos opciones / Without these two options:
    ES: si el servidor no responde (VPN, red o NAS caidos) se espera lo que
        haga falta. Si responde y lo que falla es un archivo, se deja tras 30
        reintentos o 30 minutos y se sigue con los demas.
    EN: if the server does not answer (VPN, network or NAS down) it waits as
        long as needed. If it answers and one file keeps failing, that file is
        left after 30 retries or 30 minutes and the copy goes on.

--max-retry-min MIN
    ES: Minutos maximos reintentando, tambien sin servidor, antes de dar el
        archivo por fallido (se conserva el parcial). 0 = sin limite.
    EN: Maximum minutes retrying, also without a server, before giving up on
        the file (the partial is kept). 0 = no limit.

--max-retries N
    ES: Reintentos por operacion, tambien sin servidor. 0 = sin limite de
        intentos (pero 30 minutos si no se pone --max-retry-min).
    EN: Retries per operation, also without a server. 0 = no attempt limit
        (but 30 minutes unless --max-retry-min is given).

--timeout SEG            (por defecto / default 30; alias --ftp-timeout)
    ES: Tiempo de espera de conexion y E/S de los remotos.
    EN: Remote connection and I/O timeout.

--require-mount
    ES: Aborta si DESTINO no esta en un recurso montado (Linux/macOS: un
        punto de montaje que no sea /; Windows: que no sea el disco del
        sistema). Evita llenar el disco local si el recurso no esta montado.
    EN: Abort if DESTINATION is not on a mounted filesystem (Linux/macOS: a
        mount point other than /; Windows: not the system drive). Prevents
        filling the local disk when the share is not mounted.

--force-unlock
    ES: Ignora un bloqueo (DESTINO/.copyresume.lock) de otra ejecucion. Los de
        procesos muertos de ESTE equipo se recuperan solos; usalo solo si es
        de otro equipo y estas SEGURO de que no hay otra copia en marcha.
    EN: Ignore a lock (DEST/.copyresume.lock) from another run. Locks from
        dead processes on THIS computer are recovered automatically; use it
        only if it belongs to another computer and you are SURE no other copy
        is running.

--no-cleanup
    ES: No borra los restos huerfanos (.cpypart / .cpypart.state) de copias
        anteriores cuyo origen ya no existe o quedo fuera de los filtros
        (destinos locales, UNC, SMB y SFTP).
    EN: Do not delete orphan leftovers (.cpypart / .cpypart.state) from
        previous copies whose source no longer exists or is filtered out
        (local, UNC, SMB and SFTP destinations).


SALIDA / OUTPUT
---------------
--dry-run          ES: simular: que se copiaria, crearia o retiraria, sin
                       cambiar nada   EN: simulate without changing anything
--compare-only     ES: solo comparar e informar   EN: compare and report only
--lines            ES: el estado sale cada 30 s como "[progreso]" en vez
                       de reescribirse (para logs)
                   EN: the status is printed every 30 s as "[progreso]"
                       instead of being rewritten (for logs)
--log ARCHIVO      ES: registro para leerlo o enviarlo por email: cabecera
                       con fecha, equipo y la orden (claves como ***), una
                       linea con hora por cada archivo, aviso o error, el
                       resumen, la lista de fallos y un pie con el
                       resultado (CORRECTO, CON ERRORES, INTERRUMPIDO...).
                       Nunca lleva lineas de progreso. Se anade al final.
                   EN: a record to read or send by email: header with date,
                       machine and the command (passwords as ***), one
                       timestamped line per file, warning or error, the
                       summary, the failures and a footer with the result.
                       Never contains progress lines. Appended to.

    PROGRESO / PROGRESS
    ES: Dos lineas que se reescriben en su sitio:
          TOTAL  37.5% 1.4 TB de 3.7 TB | 21 de 64 archivos | 5.1 MB/s |
          lleva 3d 02h 10m | quedan ~5d 04h 00m
            copias/maquina.img: 38.8% de 16.1 GB, quedan 33m
        El TOTAL es todo el origen: lo que ya estaba al dia (y lo copiado en
        una ejecucion anterior) cuenta como hecho, asi que al reanudar sigue
        donde iba y llega al 100 %. Mas de 24 h se muestra en dias. La
        segunda linea dice que archivo va y en que esta desde el principio
        (preparando, verificando bloques, comparando con el destino, %...).
        Encima, una linea por archivo terminado ("copiado: ...") y avisos.
        La salida va por fases (Preparacion, Copia, Espejo, Resultado) y, en
        una consola, con color: rojo, errores y sin conexion; amarillo,
        avisos y cortes; verde, hecho; gris, detalle tecnico. Sin color con
        la variable de entorno NO_COLOR, --lines o redirigida.
    EN: Two lines rewritten in place (example above): TOTAL is the whole
        source (what was already up to date, and what an earlier run copied,
        counts as done, so on resume it reaches 100 %; over 24 h in days),
        and the current file with what it is doing from the very start.
        Above them, one line per finished file and the warnings. The output
        is split into phases and, on a console, coloured (red: errors and no
        connection; yellow: warnings and drops; green: done; grey: technical
        detail). No colour with the NO_COLOR environment variable, --lines or
        when redirected.


CODIGOS DE SALIDA / EXIT CODES
------------------------------
    0    ES: todo correcto                 EN: everything OK
    1    ES: algun archivo con errores, copia de seguridad incompleta o
             repositorio con danos
         EN: some files failed, incomplete backup or repository damage
    2    ES: bloqueado o uso incorrecto    EN: locked or invalid usage
    130  ES: interrumpido con Ctrl+C (para en uno o dos segundos y conserva
             lo copiado; un segundo Ctrl+C sale al momento)
         EN: interrupted with Ctrl+C (stops within a second or two keeping
             what was copied; a second Ctrl+C exits at once)


ARCHIVOS QUE CREA EN EL DESTINO / FILES CREATED IN THE DESTINATION
------------------------------------------------------------------
    <nombre>.cpypart          ES: archivo a medio copiar      EN: partial file
    <nombre>.cpypart.state    ES: diario de bloques           EN: block journal
    <nombre>.cpypart.lock     ES: bloqueo por archivo (al copiar un archivo
                                  suelto)
                              EN: per-file lock (copying a single file)
    .copyresume.lock          ES: bloqueo de ejecucion        EN: run lock
    .copyresume/              ES: huellas de bloques (--delta) e indice de
                                  fechas (FTP/WebDAV)
                              EN: block fingerprints and date index
    .mirror-trash/            ES: cuarentena de --mirror      EN: --mirror quarantine
    Repositorio de copias / backup repository:
        copyresume-repo.json (+ .copia), snapshots/ y snapshots-copia/
        (una ficha por copia / one record per backup), packs/ (.pack =
        bloques, .par = paridad / blocks, parity), index/ (.idx)


EJEMPLOS COMPLETOS / FULL EXAMPLES
----------------------------------
  # Windows: carpeta a un NAS por UNC / folder to a NAS via UNC
  python CopyResume.py D:\datos \\NAS\copias\datos

  # smb:// con un usuario propio, sin estar autenticado en Windows
  # smb:// with its own user, without being authenticated in Windows
  python CopyResume.py D:\vm "smb://EMPRESA;ana@nas/copias/vm" --password-file clave.txt

  # Sincronizar solo lo que cambio (tambien en sftp://, ftp://, webdav://...)
  # Sync only what changed (also on sftp://, ftp://, webdav://...)
  python CopyResume.py D:\vm sftp://ana@servidor/copias/vm --sync

  # Linux: recurso montado, comprobando el montaje / mounted share, checking it
  python3 CopyResume.py /datos /mnt/nas/datos --require-mount

  # Un solo archivo grande, verificado / a single big file, verified
  python CopyResume.py C:\vm\disco.img \\NAS\vm --verify-sha256

  # VPN lenta e inestable / slow and flaky VPN
  python CopyResume.py D:\datos \\NAS\datos --threads 12 --block-mb 4

  # Espejo: primero simular, luego aplicar / mirror: preview first, then apply
  python CopyResume.py D:\datos \\NAS\datos --mirror --dry-run
  python CopyResume.py D:\datos \\NAS\datos --mirror --mirror-delete-delay 14

  # Solo fotos, sin miniaturas ni carpetas de cache / photos only, no thumbs or cache
  python3 CopyResume.py ~/fotos /mnt/nas/fotos \
      --include 're:\.(jpe?g|png|heic|raw|cr2)$' --exclude 're:(^|/)(cache|\.thumbnails)/'

  # Proyecto sin basura de desarrollo / project without dev clutter
  python3 CopyResume.py ~/proyecto /mnt/nas/proyecto --mirror \
      --exclude node_modules --exclude .git --exclude '*.pyc' --exclude 're:(^|/)(build|dist)/'

  # Copias con historial: 30 ultimas + 12 mensuales / versioned backups
  python CopyResume.py D:\datos \\NAS\historial --backup --keep 30 --keep-monthly 12
  python CopyResume.py \\NAS\historial --list
  python CopyResume.py \\NAS\historial --show --at 2026-11-30 --path docs
  python CopyResume.py \\NAS\historial D:\recuperado --restore --at -2 --path docs/contrato.pdf
  python CopyResume.py \\NAS\historial --browse

  # Tarea programada con log (cron) / scheduled task with log (cron)
  0 2 * * *  python3 /opt/CopyResume.py /datos /mnt/nas/datos --require-mount --lines >> /var/log/copia.log 2>&1

  # Comprobacion mensual de integridad / monthly integrity check
  python CopyResume.py D:\datos \\NAS\datos --verify-existing-sha256
  python CopyResume.py \\NAS\historial --check --verify-sha256
"""
import argparse
import contextlib
import json
import mmap
import os
import posixpath
import re
import stat as statmod
import struct
import errno
import sys
import threading
import _thread
import time
import weakref
import zlib
import atexit
from collections import deque


class _LazyModule:
    """Un modulo que se importa la primera vez que se usa. La copia local no
    usa estos, y cada uno costaba 5-15 ms en cada arranque (medido con
    python -X importtime en un equipo ocupado)."""

    def __init__(self, name):
        self.__dict__["_lazy_name"] = name

    def __getattr__(self, attr):
        mod = self.__dict__.get("_lazy_mod")
        if mod is None:
            # (con "urllib.parse" devuelve urllib, ya con parse dentro)
            mod = self.__dict__["_lazy_mod"] = __import__(self.__dict__["_lazy_name"])
        return getattr(mod, attr)


base64 = _LazyModule("base64")
hashlib = _LazyModule("hashlib")    # (carga OpenSSL: solo si hay huellas)
copy = _LazyModule("copy")
shutil = _LazyModule("shutil")        # (mover, borrar arboles, which: poco)
socket = _LazyModule("socket")
subprocess = _LazyModule("subprocess")
tempfile = _LazyModule("tempfile")
unicodedata = _LazyModule("unicodedata")
urllib = _LazyModule("urllib.parse")


def _term_cols(unknown=120):
    """Columnas de la consola (unknown si no se sabe), sin importar shutil."""
    try:
        return (int(os.environ.get("COLUMNS") or 0)
                or os.get_terminal_size(sys.__stdout__.fileno()).columns or unknown)
    except (AttributeError, ValueError, OSError):
        return unknown


def _hostname():
    """El nombre del equipo (el de socket.gethostname)."""
    import _socket as sock_c
    return sock_c.gethostname()

__version__ = "1.0.0"

PART = ".cpypart"
STATE = ".cpypart.state"
PART_LOCK = PART + ".lock"        # bloqueo por archivo (dos escritores a la vez)
FP_SIZE = 1024 * 1024             # tamano de la huella inicial/final (1 MB)
LEGACY = (".cpypart.json", ".cpypart.json.tmp")  # versiones anteriores del script
GONE = ".borrar"                  # un resto que se esta borrando (ver remove_quiet)
STATE_VERSION = 2
NO_HASH = "-"                     # diario sin huellas de bloque (copia normal)
WRITE_CHUNK = 1024 * 1024           # el progreso avanza de 1 MB en 1 MB
SMALL_CHUNK = 1024 * 1024           # lecturas de un archivo pequeno (Linux y macOS)
DELTA_PEEK = 64 * 1024              # delta sin huellas: se mira esto antes de leer el bloque
DELTA_READ_GAIN = 1.3               # delta sin huellas: comparar solo si leer el destino es
#                                     al menos un 30 % mas rapido que escribirlo
# escritura directa en recursos de red de Windows: "auto"; "off" con
# --buffered-io; "force" (tambien en disco local) solo para las pruebas
DIRECT_IO = os.environ.get("COPYRESUME_DIRECT_IO", "auto")
# Escritura directa en red: EN ORDEN (como en disco local), en peticiones de
# 2 MB con hasta 8 en camino a la vez. Medido hacia una ruta UNC con 1 GB
# (mediana de 3): 4 hilos escribiendo bloques distintos sin orden, 10,8 s; en
# orden, 2 MB x 8, 9,0 s; la copia por consola de Windows, 8,4 s sin la cache
# y 11,9 s con ella. Al parar con Ctrl+C se espera a lo que ya
# va en camino (16 MB: en una VPN de 5 MB/s, ~3 s).
DIRECT_CHUNK = 2 * 1024 * 1024
# En disco local, cada bloque se lee en peticiones de 4 MB con hasta 4 en
# camino a la vez y se escribe en peticiones de 2 MB con hasta 8:
# de una en una el disco se queda parado entre peticion y
# peticion. Medido con 1 GB (medianas de 6, alternando el orden): de una en
# una de 8 MB, 7,05 s (la consola de Windows sin cache, 5,48 s); leyendo 4 de
# 4 MB, 5,93 s; y escribiendo 8 de 2 MB, 6,87 s (la consola, 7,79 s en esa
# tanda).
DIRECT_CHUNK_LOCAL = 4 * 1024 * 1024
DIRECT_DEPTH = 4
DIRECT_WCHUNK_LOCAL = 2 * 1024 * 1024
DIRECT_WDEPTH = 8
DIRECT_DEPTH_NET = 8
DIRECT_ALIGN = 4096                 # posiciones y tamanos de la escritura directa
# Diario: lo escrito se fuerza a disco y se anota cada 30 s (o cada 256
# bloques, 4 GB). Forzar a disco hace que el sistema escriba YA, de golpe,
# en vez de por detras mientras se sigue copiando: medido en disco local,
# forzar cada 128 MB dejaba la copia en un tercio. Tras un corte de luz se
# repiten como mucho ~30 s de copia.
COMMIT_BLOCKS = 256
COMMIT_SEC = 30.0
# Si forzarlo a disco cuesta poco (hasta un 2 % del tiempo) se anota mas a
# menudo, hasta cada 5 s: en una copia lenta (VPN) un corte repite unos
# segundos, no medio minuto. En smb:// y sftp:// se empieza ya por 5 s y se
# admite un 10 %: solo espera uno de los hilos.
COMMIT_MIN = 5.0
# solo para las pruebas: COPYRESUME_COMMIT=bloques,segundos
try:
    _cb, _cs = os.environ.get("COPYRESUME_COMMIT", "").split(",")
    COMMIT_BLOCKS = int(_cb)
    COMMIT_SEC = COMMIT_MIN = float(_cs)
except ValueError:
    pass
FLUSH_SEC = 300                     # smb:// y sftp://: lo que puede tardar en forzar a disco
SMB_RACE_SEC = 4.0                  # --smb-client auto: segundos de prueba de cada cliente
REDATE_MIN = 256 * 1024 * 1024      # fix_dates: desde este tamano...
REDATE_SEC = 3 * 3600               # ... y hasta este tiempo despues de terminarlo
SMB_SPARE_CONNS = 32                # smb://: conexiones libres que se guardan para reutilizar
SMB_RACE_MARGIN = 1.15              # smb:// tiene que ganar por un 15 % (gasta mas CPU)
SMB_RACE_KEEP_SEC = 15 * 60         # el ganador se recuerda 15 min (el mismo comando seguido)
FAR_RTT = 0.008                     # solo para avisar: servidor "lejos" (VPN) desde 8 ms
FAR_FILES_RTT = 0.010               # destino a 10 ms o mas: 16 archivos pequenos a la vez
SRC_CHECK_SEC = 5.0                 # el origen se comprueba cada 5 s (y siempre al final)
TTY = sys.stdout.isatty()
COLOR = False                       # la consola admite color (lo decide main)
REGEX_PREFIX = "re:"                # --include/--exclude "re:..." = expresion regular
TRASH_DIR = ".mirror-trash"         # cuarentena del modo espejo, DENTRO del destino
LOCK_FILE = ".copyresume.lock"
MANIFEST_DIR = ".copyresume"         # huellas de bloques para --delta/--sync
INTERNAL_NAMES = (TRASH_DIR, LOCK_FILE, MANIFEST_DIR)  # nunca se copian, comparan ni borran
RETRY_MAX_SEC = 30 * 60             # se ajusta con --max-retry-min (0 = sin limite)
MAX_RETRIES = 30                    # reintentos por operacion; --max-retries (0 = sin limite)
NET_DOWN = []                       # una funcion por lado de red: True si no responde
NET_CUT = threading.Event()         # ha habido un corte de red en esta pasada
LOG_FH = None                       # archivo de --log (se abre en main)
RATE = None                         # limitador de --bwlimit (RateLimiter o None)
STOP = threading.Event()            # Ctrl+C: los hilos terminan lo que tienen en curso y paran

if sys.version_info < (3, 9):
    sys.exit("Este script necesita Python 3.9 o superior / "
             "This script requires Python 3.9 or newer.")


def _detect_platform():
    """Windows, Linux o macOS / detect Windows, Linux or macOS."""
    if os.name == "nt" or sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return sys.platform


PLATFORM = _detect_platform()       # "windows" | "macos" | "linux" | otro


def lp(path):
    """En Windows, anade el prefijo \\\\?\\ a las rutas largas (mas de ~260
    caracteres). Idempotente; en Linux/macOS no hace nada.
    On Windows, add the \\\\?\\ long-path prefix to long paths. No-op elsewhere."""
    if os.name != "nt" or not path:
        return path
    if path.startswith("\\\\?\\") or path.startswith("//?/"):
        return path
    try:
        ap = os.path.abspath(path)
    except (OSError, ValueError):
        return path
    if len(ap) < 240:
        return path
    ap = ap.replace("/", "\\")
    if ap.startswith("\\\\"):
        # UNC: \\servidor\recurso -> \\?\UNC\servidor\recurso
        return "\\\\?\\UNC\\" + ap[2:]
    return "\\\\?\\" + ap


def lp_force(path):
    """Como lp() pero SIEMPRE con prefijo en Windows (para recorrer arboles
    que pueden superar los 260 caracteres por debajo de una raiz corta)."""
    if os.name != "nt" or not path:
        return path
    if path.startswith("\\\\?\\"):
        return path
    ap = os.path.abspath(path)
    if ap.startswith("\\\\"):
        return "\\\\?\\UNC\\" + ap[2:]
    return "\\\\?\\" + ap


def unlp(path):
    """Quita el prefijo \\\\?\\ (o \\\\?\\UNC\\) para mostrar o comparar rutas."""
    if os.name == "nt" and path:
        if path.startswith("\\\\?\\UNC\\"):
            return "\\\\" + path[8:]
        if path.startswith("\\\\?\\"):
            return path[4:]
    return path


class SourceGone(Exception):
    """El archivo de origen ya no existe."""


class SourceChanged(Exception):
    """El archivo de origen ha cambiado de tamano o fecha durante la copia."""


class Cancelled(Exception):
    """Operacion cancelada porque otra parte de la misma tarea fallo."""


class Interrupted(Exception):
    """El usuario pidio parar (Ctrl+C): el parcial se conserva."""


_STOP_SAID = threading.Event()


def announce_stop():
    """Primer Ctrl+C: se avisa UNA vez. Lo que estaba a medias se corta (un
    bloque sin terminar no esta en el diario: se vuelve a copiar al seguir)."""
    STOP.set()
    if not _STOP_SAID.is_set():
        _STOP_SAID.set()
        log("\nDeteniendo: se corta lo que estaba en curso (lo copiado se conserva). "
            "Ctrl+C otra vez para salir ya.")


_FUT_LOCK = threading.Lock()
FIRST_COMPLETED = "FIRST_COMPLETED"


class CancelledError(Exception):
    """La tarea se cancelo antes de empezar."""


class _Waiter:
    __slots__ = ("left", "ev")

    def __init__(self, left):
        self.left, self.ev = left, threading.Event()

    def hit(self):
        self.left -= 1
        if self.left <= 0:
            self.ev.set()


class Future:
    """Resultado de una tarea de _Pool: lo que usa este programa de
    concurrent.futures.Future (importar concurrent.futures arrastra logging
    y traceback: 30-250 ms en cada arranque, medido con python -X importtime)."""
    __slots__ = ("_state", "_result", "_exc", "_waiters")
    # 0 pendiente, 1 en marcha, 2 cancelada, 3 terminada

    def __init__(self):
        self._state = 0
        self._result = self._exc = None
        self._waiters = []

    def _finish(self, state):           # (con _FUT_LOCK)
        self._state = state
        ws, self._waiters = self._waiters, []
        for w in ws:
            w.hit()

    def cancel(self):
        with _FUT_LOCK:
            if self._state == 0:
                self._finish(2)
            return self._state == 2

    def done(self):
        return self._state >= 2

    def set_running_or_notify_cancel(self):
        with _FUT_LOCK:
            if self._state == 2:
                return False
            self._state = 1
            return True

    def set_result(self, r):
        with _FUT_LOCK:
            self._result = r
            self._finish(3)

    def set_exception(self, e):
        with _FUT_LOCK:
            self._exc = e
            self._finish(3)

    def result(self, timeout=None):
        wait((self,), timeout)
        if self._state == 2:
            raise CancelledError()
        if self._state != 3:
            raise TimeoutError()
        if self._exc is not None:
            raise self._exc
        return self._result


def wait(fs, timeout=None, return_when=None):
    """(terminadas, pendientes), como concurrent.futures.wait: espera a que
    terminen todas (o la primera, con FIRST_COMPLETED) o 'timeout' segundos."""
    fs = set(fs)
    with _FUT_LOCK:
        pend = [f for f in fs if f._state < 2]
        if not pend or (return_when == FIRST_COMPLETED and len(pend) < len(fs)):
            return fs.difference(pend), set(pend)
        w = _Waiter(1 if return_when == FIRST_COMPLETED else len(pend))
        for f in pend:
            f._waiters.append(w)
    w.ev.wait(timeout)
    with _FUT_LOCK:
        for f in pend:
            if f._state < 2:
                f._waiters.remove(w)
        pend = {f for f in pend if f._state < 2}
    return fs - pend, pend


class _Pool:
    """Grupo de hilos como ThreadPoolExecutor (submit, map, shutdown y 'with',
    con Future como los suyos), pero cada hilo arranca SIN esperar a que el sistema
    lo ponga en marcha. Thread.start() espera a que el hilo nuevo corra, y con
    la CPU ocupada por otros programas eso eran 50-130 ms por hilo (medido), y
    cada archivo grande arranca varios. Un hilo sin trabajo sale a los pocos
    segundos. Al salir del programa se termina lo que quede en la cola antes
    de las tareas de cierre, igual que con ThreadPoolExecutor."""

    IDLE_EXIT = 2.0

    def __init__(self, max_workers):
        self._max = max(1, int(max_workers))
        self._cv = threading.Condition()
        self._q = deque()
        self._workers = 0
        self._idle = 0
        self._shut = False
        _POOLS.add(self)

    def submit(self, fn, /, *args, **kwargs):
        fut = Future()
        with self._cv:
            if self._shut:
                raise RuntimeError("cannot schedule new futures after shutdown")
            self._q.append((fut, fn, args, kwargs))
            if self._idle:
                self._cv.notify()
            if len(self._q) > self._idle and self._workers < self._max:
                self._workers += 1
                try:
                    _thread.start_new_thread(self._work, ())
                except BaseException:
                    self._workers -= 1
                    if not self._workers:       # nadie que lo haga
                        self._q.pop()
                        raise
        return fut

    def _work(self):
        cv, q = self._cv, self._q
        try:
            while True:
                with cv:
                    while not q:
                        if self._shut:
                            return
                        self._idle += 1
                        try:
                            woke = cv.wait(self.IDLE_EXIT)
                        finally:
                            self._idle -= 1
                        if not woke and not q:
                            return
                    fut, fn, args, kwargs = q.popleft()
                if fut.set_running_or_notify_cancel():
                    try:
                        r = fn(*args, **kwargs)
                    except BaseException as e:
                        fut.set_exception(e)
                    else:
                        fut.set_result(r)
                fut = fn = args = kwargs = r = None
        finally:
            with cv:
                self._workers -= 1
                cv.notify_all()

    def map(self, fn, *iterables):
        futs = [self.submit(fn, *a) for a in zip(*iterables)]

        def results():
            try:
                for f in futs:
                    yield f.result()
            finally:
                for f in futs:
                    f.cancel()
        return results()

    def shutdown(self, wait=True, *, cancel_futures=False):
        with self._cv:
            self._shut = True
            if cancel_futures:
                while self._q:
                    self._q.popleft()[0].cancel()
            self._cv.notify_all()
            if wait:
                while self._workers:
                    self._cv.wait(0.5)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.shutdown(wait=True)
        return False


_POOLS = weakref.WeakSet()


def _pools_drain():
    for p in list(_POOLS):
        p.shutdown(wait=True)


# antes de las tareas de cierre (atexit), como concurrent.futures
getattr(threading, "_register_atexit", atexit.register)(_pools_drain)


class _Alive:
    __slots__ = ("__weakref__",)


_ALIVE = threading.local()


def _thread_alive_ref():
    """Referencia debil que muere cuando termina el hilo actual (el objeto
    vive en el almacen local del hilo): 'sigue vivo' sin objeto Thread."""
    tok = getattr(_ALIVE, "tok", None)
    if tok is None:
        tok = _ALIVE.tok = _Alive()
    return weakref.ref(tok)


def hard_exit(rc=130):
    """Segundo Ctrl+C: salir YA, sin esperar a nadie. Se ejecutan las tareas
    de cierre (instantaneas VSS, log); los bloqueos que queden se recuperan
    solos en la siguiente ejecucion."""
    _RUN["rc"] = rc
    try:
        log("\nSalida forzada. Lo copiado se conserva: ejecuta el mismo comando "
            "para continuar donde se quedo.")
    except BaseException:
        pass
    exit_now(rc)


def exit_now(rc):
    """Salida inmediata tras las tareas de cierre (atexit: instantaneas VSS,
    log): el interprete no se queda esperando a hilos que ya no hacen nada."""
    try:
        atexit._run_exitfuncs()
    except BaseException:
        pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except BaseException:
            pass
    os._exit(rc)


def run_all(calls, workers):
    """Ejecuta calls [(funcion, argumentos...)] con 'workers' hilos y devuelve
    sus resultados en orden. Ctrl+C: se avisa, lo que no empezo se cancela y
    se espera (segundos) a que paren los que estaban en marcha."""
    pool = _Pool(max_workers=workers)
    futs = [pool.submit(*c) for c in calls]
    try:
        pending = set(futs)
        while pending:                  # a ratos: asi llega el Ctrl+C
            _done, pending = wait(pending, timeout=0.5)
    except BaseException:
        announce_stop()
        pool.shutdown(wait=False, cancel_futures=True)
        wait_stopped(futs)              # segundos; un segundo Ctrl+C sale ya
        raise
    pool.shutdown()
    return [f.result() for f in futs]


def log_finish(copied, skipped, failed, t_start, totals, failed_list):
    """Resumen final de una copia (todos los motores)."""
    elapsed = max(time.time() - t_start, 0.001)
    section("Resultado")
    log(f"Terminado: {copied} copiados, {skipped} ya estaban al dia, {failed} con errores "
        f"(tiempo total {human_time(elapsed)}).")
    if totals["written"] or totals["reused"]:
        extra = (f"; {human(totals['reused'])} reutilizados sin reescribir (delta)"
                 if totals["reused"] else "")
        log(f"Datos: {human(totals['written'])} escritos "
            f"({human(totals['written'] / elapsed)}/s){extra}")
    side = SIDES.summary(elapsed)
    if side:
        log(side)
    if failed_list:
        log(f"Archivos con errores ({len(failed_list)}):")
        for rel, why in failed_list:
            log(f"  - {rel}: {why}")


def wait_stopped(futs=None, max_wait=60):
    """Tras Ctrl+C, espera (poco: cada hilo para en cuanto termina el MB que
    estaba leyendo o escribiendo) a que paren las tareas 'futs' o, sin
    'futs', todos los hilos del programa. Un segundo Ctrl+C sale ya."""
    deadline = time.monotonic() + max_wait
    try:
        while time.monotonic() < deadline:
            if futs is not None:
                if all(f.done() for f in futs):
                    return True
            else:
                me = threading.current_thread()
                alive = [t for t in threading.enumerate()
                         if t is not me and not t.daemon and t.is_alive()]
                if not alive:
                    return True
            time.sleep(0.2)
    except KeyboardInterrupt:
        hard_exit(EXIT_INTERRUPTED)
    return False


def read_exact_stoppable(f, n, stop=None, chunk=1 << 20):
    """read_exact por trozos de 1 MB que se corta con Ctrl+C (en red un bloque
    de 16 MB puede tardar mucho en leerse)."""
    parts, got = [], 0
    while got < n:
        if STOP.is_set() or (stop is not None and stop.is_set()):
            raise Interrupted()
        b = f.read(min(chunk, n - got))
        if not b:
            break
        parts.append(b)
        got += len(b)
    return parts[0] if len(parts) == 1 else b"".join(parts)


def readinto_stoppable(f, mv, stop=None, chunk=4 << 20):
    """Como read_exact_stoppable, pero leyendo DENTRO de mv (memoryview
    escribible): sin crear un bytes por trozo ni juntarlos despues (en un
    disco rapido esas copias de memoria frenaban la copia). Devuelve los
    bytes leidos (menos que len(mv) solo al llegar al final)."""
    got, n = 0, len(mv)
    while got < n:
        if STOP.is_set() or (stop is not None and stop.is_set()):
            raise Interrupted()
        k = f.readinto(mv[got:got + min(chunk, n - got)])
        if not k:
            break
        got += k
    return got


# Buferes de bloque reutilizables (memoria alineada a pagina): el bloque se
# lee dentro y la escritura sin cache sale de ahi mismo, sin copiarlo
_BUFPOOL = []
_BUFPOOL_LOCK = threading.Lock()
_BUFPOOL_MAX = 256 * 1024 * 1024        # lo que se guarda para reutilizar


def _buf_take(size):
    with _BUFPOOL_LOCK:
        for k, b in enumerate(_BUFPOOL):
            if len(b) == size:
                return _BUFPOOL.pop(k)
    return mmap.mmap(-1, size)


def _buf_give(buf):
    with _BUFPOOL_LOCK:
        if sum(len(b) for b in _BUFPOOL) + len(buf) <= _BUFPOOL_MAX:
            _BUFPOOL.append(buf)


class RemoteError(RuntimeError):
    """Error de un protocolo remoto. transient=True: corte de red/servidor
    que merece reintento (retry_io lo reintenta tras reconectar)."""

    def __init__(self, msg, transient=False):
        super().__init__(msg)
        self.transient = transient


_LOG_LOCK = threading.RLock()


def log(msg, console=True):
    """Linea PERMANENTE: en la consola (por encima de la linea de estado) y,
    con --log, en el archivo con fecha y hora. console=False: solo al log."""
    with _LOG_LOCK:
        if console:
            UI.clear()
            print("\n".join(map(_dress, str(msg).split("\n"))) if COLOR else msg, flush=True)
        _log_file(msg)


def section(title):
    """Titulo de cada fase: preparacion, copia, espejo, resultado."""
    log(f"\n--- {title} ".ljust(64, "-"))


# Color de cada linea de la consola segun lo que dice. Rojo: hay que mirarlo;
# amarillo: aviso o corte; verde: hecho; gris: detalle tecnico. En azul y
# verde normales solo se pinta el principio (lo que casa), no la linea entera.
_LINE_COLORS = (
    ("1;36", r"--- "),
    ("1;31", r"\s*ERROR|Archivos con errores|No se |El (origen|destino) no "
             r"|Terminado: .*, [1-9]\d* con errores"),
    ("33", r"\s+!|\s*aviso|.*: (aviso|!)|Corte de red|\s+no responde|Deteniendo|Salida forzada"),
    ("1;32", r"Terminado: "),
    ("32", r"\s+copiado:|.*(la conexion ha vuelto|SHA-256 correcto)"),
    ("96", r".*: (reanudando|a medias)"),
    ("90", r"CopyResume \d|Respuesta \(|El limite |Consejo|Limitaciones|.*: delta:"),
)


def _dress(ln):
    """Una linea para la consola: con su color y, si no cabe, partida por
    palabras y sangrada (una ruta no se parte: se puede copiar)."""
    cols = _term_cols() - 1
    sgr, m = next(((c, m) for c, m in ((c, re.match(rx, ln)) for c, rx in _LINE_COLORS) if m),
                  ("", None))
    if len(ln) > cols:
        import textwrap
        ln = "\n".join(textwrap.wrap(
            ln, max(cols, 30), subsequent_indent=" " * (len(ln) - len(ln.lstrip()) + 4),
            break_long_words=False, break_on_hyphens=False))
    if m is None:
        return ln
    n = m.end() if sgr in ("32", "96") else len(ln)
    return f"\x1b[{sgr}m{ln[:n]}\x1b[0m{ln[n:]}"


_TOLD = {}              # que -> cuando se dijo por ultima vez en la consola


def _tell(what, sec):
    """En una consola, lo que dicen varios hilos a la vez (un corte, que ya
    ha vuelto) sale una vez cada 'sec' segundos; redirigido, siempre."""
    now = time.monotonic()
    if TTY and now - _TOLD.get(what, -sec) < sec:
        return False
    _TOLD[what] = now
    return True


def _log_file(msg):
    if LOG_FH is None:
        return
    try:
        text = str(msg)
        while text.startswith("\n"):
            LOG_FH.write("\n")
            text = text[1:]
        stamp = time.strftime('%Y-%m-%d %H:%M:%S')
        for ln in text.split("\n"):
            LOG_FH.write(f"[{stamp}] {ln}\n" if ln.strip() else "\n")
        LOG_FH.flush()
    except OSError:
        pass


def _n(n, one, many):
    """'1 archivo' / '3 archivos'."""
    return f"{n} {one if n == 1 else many}"


def _short(rel, width=48):
    """Nombre recortado por el medio para la linea de estado."""
    rel = str(rel)
    return rel if len(rel) <= width else rel[:width // 2 - 2] + "..." + rel[-(width // 2 - 1):]


def _enable_vt():
    """Activa las secuencias de control de la consola (subir una linea,
    borrar linea). En Windows 10+ hay que pedirlo; si no se puede, la
    linea de estado se queda en una sola linea."""
    if os.name != "nt":
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(h, ctypes.byref(mode)):
            return False
        if mode.value & 0x0004:
            return True
        return bool(k.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        return False


class _StatusLine:
    """El estado de la consola, siempre en su sitio (nunca llena la pantalla):
      linea 1: TOTAL, archivos, velocidad, lo que lleva y lo que queda
      linea 2: el archivo que se esta copiando y en que va (preparando,
               comparando, 37.5% de 7.0 GB...), y cuantos mas van a la vez
    Con color, delante del total va una barra. En una consola sin secuencias
    de control, todo en una sola linea. Con
    --lines o redirigido sale cada 30 s como lineas normales. Nunca va al
    --log. Las tareas (cada archivo, cada verificacion) solo dejan aqui su
    avance: varias a la vez no llenan la pantalla de lineas."""

    def __init__(self):
        self.lock = threading.Lock()
        self.items = {}          # clave -> (etiqueta, texto, peso, velocidad, resta)
        self.rows = 0            # lineas de estado pintadas ahora
        self.shown = 0           # ancho pintado (modo de una sola linea)
        self.vt = False          # admite secuencias de control (lo decide main)
        self.paused = False      # una pregunta (--ask) en pantalla: no pintar
        self.started = False
        self.last_plain = time.time()

    def poke(self):
        # sin esperar a que el hilo se ponga en marcha (Thread.start espera, y
        # con la CPU ocupada eso son decenas de ms)
        if not self.started:
            with self.lock:
                if self.started:
                    return
                self.started = True
            _thread.start_new_thread(self._loop, ())

    def detail(self, key, label, msg, weight=0, speed="", eta=""):
        with self.lock:
            self.items[key] = (label, msg, weight, speed, eta)
        self.poke()

    def done(self, key):
        with self.lock:
            self.items.pop(key, None)

    def _loop(self):
        while True:
            time.sleep(1.0)
            try:
                self.render()
            except Exception:
                pass

    def lines(self, width=200):
        """(total, archivo). Cada una cabe en 'width' (si no, se compacta)."""
        with self.lock:
            items = list(self.items.values())
        cur = ""
        waiting = list(_WAITING.values())
        if waiting:
            cur = (f"SIN CONEXION desde hace {human_time(time.monotonic() - min(waiting))}: "
                   f"la copia sigue sola cuando vuelva")
        elif items:
            label, msg, _w, speed, eta = max(items, key=lambda it: it[2])
            # con uno solo, su velocidad es la del total; y si es el ultimo,
            # lo que le queda tambien
            if len(items) > 1 or not PROGRESS.active:
                msg += speed + eta
            elif PROGRESS.files - PROGRESS.files_done > 1:
                msg += eta
            more = f" (y {len(items) - 1} mas a la vez)" if len(items) > 1 else ""
            room = max(20, width - len(msg) - len(more) - 4)
            cur = (f"{_short(label, room)}: {msg}" if label else msg) + more
        total = ""
        if PROGRESS.active:
            total = PROGRESS.status()
            if len(total) > width:
                total = PROGRESS.status(compact=True)
        return total, cur

    def text(self, width=200):
        """Todo en una linea (consolas sin secuencias de control)."""
        total, cur = self.lines(width)
        if not total:
            return cur
        if not cur:
            return total
        full = f"{total} | {cur}"
        if len(full) <= width:
            return full
        return f"{PROGRESS.status(compact=True)} | {cur}"

    def render(self):
        if STOP.is_set() or self.paused:
            return
        width = max(30, _term_cols() - 1) if TTY else 200
        with _LOG_LOCK:
            if not TTY:
                now = time.time()
                if now - self.last_plain >= 30:
                    total, cur = self.lines(width)
                    if total or cur:
                        self.last_plain = now
                        for ln in (total, cur):
                            if ln:
                                print("  [progreso] " + ln, flush=True)
                return
            if self.vt:
                bar = 16 if COLOR and width >= 80 else 0
                total, cur = self.lines(width - bar)
                if not total and not cur:
                    return
                rows = [total[:width - bar], "  " + cur[:width - 2] if cur else ""]
                pct = bar and re.search(r"([\d.]+)%", total)
                if pct:
                    n = int(float(pct[1]) * 0.15)
                    rows[0] = (f"\x1b[42m{' ' * n}\x1b[100m{' ' * (15 - n)}\x1b[0m "
                               f"\x1b[1m{rows[0][:pct.end()]}\x1b[0m{rows[0][pct.end():]}")
                if COLOR and cur.startswith("SIN CONEXION"):
                    rows[1] = f"\x1b[1;31m{rows[1]}\x1b[0m"
                out = "\r" + ("\x1b[1A" if self.rows == 2 else "")
                out += rows[0] + "\x1b[K\n" + rows[1] + "\x1b[K"
                sys.stdout.write(out)
                sys.stdout.flush()
                self.rows = 2
                return
            txt = self.text(width)
            if not txt:
                return
            if len(txt) > width:
                txt = txt[:width - 3] + "..."
            pad = max(0, self.shown - len(txt))
            sys.stdout.write("\r" + txt + " " * pad)
            sys.stdout.flush()
            self.shown = len(txt)

    def clear(self):
        """Borra el estado (para escribir una linea permanente en su sitio)."""
        if not TTY:
            return
        if self.rows == 2:
            sys.stdout.write("\r\x1b[2K\x1b[1A\x1b[2K")
            sys.stdout.flush()
            self.rows = 0
        elif self.shown:
            sys.stdout.write("\r" + " " * self.shown + "\r")
            sys.stdout.flush()
            self.shown = 0

    def finish(self):
        """Fin de la fase de copia: se quita el estado."""
        with _LOG_LOCK:
            PROGRESS.active = False
            with self.lock:
                self.items.clear()
            self.clear()


UI = _StatusLine()


_RUN = {"t0": time.time(), "rc": None, "footer": False}
_RESULTS = {0: "CORRECTO", 1: "CON ERRORES", 2: "USO INCORRECTO O DESTINO BLOQUEADO",
            130: "INTERRUMPIDO"}


def _masked_command():
    """La orden tal como se lanzo, sin claves (ni las de --password* ni las
    que vayan dentro de una URL)."""
    out, hide = [], False
    for a in sys.argv[1:]:
        if hide:
            out.append("***")
            hide = False
            continue
        if a in ("--password", "--src-password", "--dst-password"):
            out.append(a)
            hide = True
            continue
        if a.startswith(("--password=", "--src-password=", "--dst-password=")):
            out.append(a.split("=", 1)[0] + "=***")
            continue
        a = re.sub(r"(://[^/@:\s]*):[^@/\s]*@", r"\1:***@", a)
        out.append(f'"{a}"' if (" " in a or not a) else a)
    return os.path.basename(sys.argv[0] or "CopyResume.py") + " " + " ".join(out)


def _log_header():
    """Cabecera del --log: cuando, donde y que orden (para leerlo despues o
    enviarlo por email)."""
    if LOG_FH is None:
        return
    try:
        LOG_FH.write("\n" + "=" * 72 + "\n"
                     f"CopyResume {__version__} - inicio {time.strftime('%Y-%m-%d %H:%M:%S')}"
                     f" en {_hostname()} ({PLATFORM})\n"
                     f"Orden: {_masked_command()}\n" + "-" * 72 + "\n")
        LOG_FH.flush()
    except OSError:
        pass


def _log_footer():
    """Pie del --log con el resultado (se escribe al salir, pase lo que pase)."""
    if LOG_FH is None or _RUN["footer"]:
        return
    _RUN["footer"] = True
    rc = _RUN["rc"]
    res = _RESULTS.get(rc, "ERROR INESPERADO" if rc is None else f"codigo {rc}")
    el = time.time() - _RUN["t0"]
    try:
        LOG_FH.write("-" * 72 + "\n"
                     f"Resultado: {res}" + (f" (codigo {rc})" if rc else "") + "\n"
                     f"Fin: {time.strftime('%Y-%m-%d %H:%M:%S')} "
                     f"(duracion {human_time(el)})\n" + "=" * 72 + "\n")
        LOG_FH.flush()
    except OSError:
        pass


def _close_log():
    if LOG_FH is not None:
        try:
            LOG_FH.close()
        except OSError:
            pass


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def human_time(sec):
    sec = int(max(0, sec))
    if sec >= 86400:                       # mas de un dia: tambien en dias
        d, r = divmod(sec, 86400)
        return f"{d}d {r // 3600:02d}h {r % 3600 // 60:02d}m"
    if sec >= 3600:
        return f"{sec // 3600}h {sec % 3600 // 60:02d}m"
    if sec >= 60:
        return f"{sec // 60}m {sec % 60:02d}s"
    return f"{sec}s"


class Ticker:
    """Avance de UNA tarea (un archivo, una verificacion...). No escribe
    nada por si mismo: lo muestra la linea de estado unica (UI), junto al
    total. 'label' es el nombre que se ve; 'weight' decide cual se muestra
    cuando hay varias a la vez (la mas grande)."""

    def __init__(self, label=None, weight=0):
        self.key = object()
        self.label = label
        self.weight = weight

    def __call__(self, msg, speed="", eta=""):
        UI.detail(self.key, self.label, msg.strip(), self.weight, speed, eta)

    def end(self):
        UI.done(self.key)


# Huella de cada bloque (diario para reanudar y manifiesto para --delta).
# BLAKE3 si la libreria esta instalada (python -m pip install blake3): en un
# disco rapido, calcular blake2b (~250-700 MB/s por nucleo) limitaba la copia
# local; BLAKE3 usa las instrucciones vectoriales del procesador y va varias
# veces mas rapido. Cada diario y manifiesto anota con cual se hizo: nunca se
# comparan huellas de algoritmos distintos (sin la libreria, los hechos con
# BLAKE3 se ignoran y se vuelve a comparar o copiar). Las huellas del primer
# y ultimo MB (file_fingerprints) son siempre blake2b.
try:
    import blake3 as _blake3
except ImportError:
    _blake3 = None


def _h_blake2b(data):
    return hashlib.blake2b(data, digest_size=8).hexdigest()


class _Blake3Inc:
    """BLAKE3 incremental con la misma forma que hashlib (8 bytes)."""
    __slots__ = ("h",)

    def __init__(self):
        self.h = _blake3.blake3()

    def update(self, data):
        self.h.update(data)

    def hexdigest(self):
        return self.h.hexdigest(length=8)


BLOCK_HASHES = {"blake2b": _h_blake2b}
BLOCK_HASHERS = {"blake2b": lambda: hashlib.blake2b(digest_size=8)}
if _blake3 is not None:
    BLOCK_HASHES["blake3"] = lambda data: _blake3.blake3(data).hexdigest(length=8)
    BLOCK_HASHERS["blake3"] = _Blake3Inc
# solo para las pruebas: COPYRESUME_HASH=blake2b fuerza la de la libreria estandar
BLOCK_HASH_NAME = os.environ.get("COPYRESUME_HASH") or (
    "blake3" if _blake3 is not None else "blake2b")
if BLOCK_HASH_NAME not in BLOCK_HASHES:
    BLOCK_HASH_NAME = "blake2b"


BLAKE3_PIP = "python -m pip install blake3"
_BLAKE3_HINTED = threading.Event()


def blake3_hint():
    """Una vez por ejecucion, si hay archivos grandes que copiar con huellas
    (--sync/--delta, --verify-final) y no esta BLAKE3: recomienda instalarla
    (sus huellas de bloque van varias veces mas rapidas)."""
    if _blake3 is not None or os.environ.get("COPYRESUME_HASH") \
            or _BLAKE3_HINTED.is_set():
        return
    _BLAKE3_HINTED.set()
    log(f"Consejo: con BLAKE3 los archivos grandes se copian algo mas rapido y "
        f"gastando la mitad de CPU (se detecta sola): {BLAKE3_PIP}")


def hash_name_of(d):
    """Algoritmo anotado en un diario/manifiesto (dict); sin anotar = blake2b."""
    name = d.get("hash", "blake2b") if isinstance(d, dict) else "blake2b"
    return name if isinstance(name, str) else "?"


def block_hasher(name=None):
    """Funcion data -> huella (texto) del algoritmo 'name' (o el de esta
    ejecucion). KeyError si no esta disponible aqui."""
    return BLOCK_HASHES[name or BLOCK_HASH_NAME]


# ---- archivos pequenos entre carpetas del sistema: camino corto
# Un archivo que cabe en un bloque no necesita diario, bloques ni hilos. En
# Linux y macOS se copia con las llamadas justas (_small_posix). En Windows,
# con CopyFileExW (la copia del propio sistema) cuesta la mitad que
# abrir, leer, crear, escribir y fijar la fecha desde Python (medido en este
# equipo con el antivirus activo: 3,2 ms frente a 6,3 ms por archivo). Hacia
# una ruta de red de Windows (UNC o unidad de red) tambien, y alli siempre sin
# la cache: una sola apertura del destino (crear, escribir y poner la fecha)
# frente a tres del motor (crear, reabrir sin cache y fijar la fecha), y cada
# una es un viaje de ida y vuelta (medido con 1500 archivos de 64 KB: 56 s ->
# 14 s; la consola de Windows con 8 hilos, 29 s). No con smb://, SFTP... (no
# son del sistema) ni con opciones que necesiten ver los datos (--verify-*,
# --bwlimit).
# COPYRESUME_NATIVE=0 lo desactiva (las pruebas del motor la usan).
_NATIVE = {"on": os.environ.get("COPYRESUME_NATIVE", "1") != "0", "api": None}
_COPY_FAIL_IF_EXISTS = 0x1
_COPY_ALLOW_DECRYPTED = 0x8       # origen cifrado (EFS): se copian sus datos
_COPY_NO_BUFFERING = 0x1000       # sin la cache del sistema
# Desde este tamano los archivos van sin la cache: con ella, un archivo que no
# esta en memoria se lee en trozos pequenos, uno detras de otro (medido en
# disco local con el origen frio, 150 archivos de 1 MB: 1,17 s sin ella y
# 1,34 s con ella). Por debajo, con ella: sin la cache cada copia espera al
# disco, y con muchos archivos de 128 KB a 1 MB la copia iba a tirones y hasta
# 3 veces mas lenta (medido: 1000 archivos de 128 KB a 1 MB, mediana de 6,
# 13,7 s sin ella y 4,7 s con ella; la consola con 8 hilos, 4,2 s).
NATIVE_NOBUF_MIN = 1024 * 1024
# Pero desde NATIVE_RACE_MIN depende de lo que haga el resto del equipo: si
# otros programas escriben mucho a la vez, las escrituras con la cache esperan
# su turno y sin ella va casi el doble de rapido (medido en disco local, 1000
# archivos de 5 KB a 1 MB y 6 de 100 MB, mediana de 3, con otro programa
# escribiendo: 31,1 s con ella y 18,4 s sin ella; la consola de Windows sin
# cache, 30,6 s; con el disco tranquilo, 7,2 s con ella y 9,2 s sin ella).
# Ahi se usa la que este yendo mas rapida (_CacheRace).
NATIVE_RACE_MIN = 256 * 1024
_NATIVE_NOBUF_BROKEN = threading.Event()   # el volumen no la admite
_ATTR_RO_HIDDEN_SYSTEM = 0x7
_ATTR_REPARSE = 0x400
_FILETIME_UNIX = 116444736000000000   # 1601 -> 1970 en unidades de 100 ns


def _native_api():
    """(ctypes, kernel32, WIN32_FILE_ATTRIBUTE_DATA) o None si no hay."""
    api = _NATIVE["api"]
    if api is not None or not _NATIVE["on"]:
        return api
    try:
        import ctypes
        from ctypes import wintypes as wt

        class _FAD(ctypes.Structure):
            _fields_ = [("attrs", wt.DWORD), ("ctime", wt.FILETIME),
                        ("atime", wt.FILETIME), ("mtime", wt.FILETIME),
                        ("size_hi", wt.DWORD), ("size_lo", wt.DWORD)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CopyFileExW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, ctypes.c_void_p,
                                  ctypes.c_void_p, ctypes.POINTER(wt.BOOL), wt.DWORD]
        k.CopyFileExW.restype = wt.BOOL
        k.GetFileAttributesExW.argtypes = [wt.LPCWSTR, ctypes.c_int, ctypes.c_void_p]
        k.GetFileAttributesExW.restype = wt.BOOL
        k.SetFileAttributesW.argtypes = [wt.LPCWSTR, wt.DWORD]
        k.SetFileAttributesW.restype = wt.BOOL
        api = _NATIVE["api"] = (ctypes, wt, k, _FAD)
    except (OSError, AttributeError, ImportError):
        _NATIVE["on"] = False
    return api


def _native_small_ok(sfs, dfs, args):
    """True si este archivo pequeno puede ir por el camino corto."""
    if (not _NATIVE["on"] or DIRECT_IO == "force" or RATE is not None
            or type(sfs) is not LocalFS or type(dfs) is not LocalFS
            or getattr(args, "verify_final", False)
            or getattr(args, "verify_sha256", False)):
        return False
    return os.name != "nt" or _native_api() is not None


class _CacheRace:
    """Con la cache o sin ella, la que vaya mas rapida ahora: cada una lleva
    la media de lo que tardan sus ultimas copias (segundos por byte) y se usa
    la mejor. De vez en cuando se prueba la otra, por si cambia: a las 8
    copias y, cada vez que vuelve a perder, al doble (hasta 64)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.rate = [None, None]            # [con cache, sin cache]
        self.left = self.every = 8          # copias hasta probar la otra

    def _nobuf_wins(self):
        return None not in self.rate and self.rate[1] < self.rate[0]

    def pick(self):
        """True: sin la cache. Al empezar se prueban las dos."""
        with self.lock:
            if None in self.rate:
                return self.rate[0] is not None
            self.left -= 1
            if self.left:
                return self._nobuf_wins()
            self.left = self.every = min(64, self.every * 2)
            return not self._nobuf_wins()

    def note(self, nobuf, secs, size):
        with self.lock:
            before = self._nobuf_wins()
            v, old = secs / size, self.rate[nobuf]
            self.rate[nobuf] = v if old is None else 0.75 * old + 0.25 * v
            if self._nobuf_wins() != before:
                self.left = self.every = 8


_CACHE_RACE = _CacheRace()


def _small_windows(src, target, excl, size, sfs, dfs):
    """Copia con CopyFileExW (la fecha va incluida; si falla, no deja nada).
    False si excl y ya habia algo con ese nombre."""
    ctypes, wt, k, _fad = _native_api()
    cancel = wt.BOOL(0)
    flags = _COPY_ALLOW_DECRYPTED | (_COPY_FAIL_IF_EXISTS if excl else 0)
    try:
        net_dst = dfs.is_network(target)
    except OSError:
        net_dst = True
    try:
        net_src = sfs.is_network(src)
    except OSError:
        net_src = True
    # sin la cache: hacia la red siempre (como el resto de escrituras en red:
    # nada se queda en la memoria de este equipo) y, desde un disco local, a
    # partir de NATIVE_NOBUF_MIN (desde NATIVE_RACE_MIN, si va mas rapido).
    # Desde la red no: alli la cache lee por delante y sin ella iba mas lento
    # (medido: 1 MB por archivo, 6,7 s con ella y 10,9 s sin ella)
    direct = DIRECT_IO != "off" and not _NATIVE_NOBUF_BROKEN.is_set()
    race = (direct and not (net_dst or net_src)
            and NATIVE_RACE_MIN <= size < NATIVE_NOBUF_MIN)
    nobuf = direct and (_CACHE_RACE.pick() if race else
                        net_dst or (size >= NATIVE_NOBUF_MIN and not net_src))

    def copy_it(extra):
        ok = k.CopyFileExW(lp(src), lp(target), None, None, ctypes.byref(cancel),
                           flags | extra)
        return 0 if ok else ctypes.get_last_error() or 1
    t0 = time.perf_counter()
    err = copy_it(_COPY_NO_BUFFERING if nobuf else 0)
    if race and not err:
        _CACHE_RACE.note(nobuf, time.perf_counter() - t0, size)
    if nobuf and err in (1, 50, 87, 1784):
        # el volumen no admite la copia sin cache: con ella, y ya siempre
        _NATIVE_NOBUF_BROKEN.set()
        err = copy_it(0)
    if excl and err in (80, 183):                # ya existe: no se toca
        return False
    if err:
        raise ctypes.WinError(err)
    return True


def _small_check_windows(src, target, size, sfs):
    """Comprueba que el destino mide 'size' y devuelve el tamano y la fecha
    del origen ahora. Solo lectura, oculto y sistema se quitan del destino
    (no se copian, como en el resto de copias)."""
    ctypes, _wt, k, fad = _native_api()
    d = fad()
    if not k.GetFileAttributesExW(lp(target), 0, ctypes.byref(d)):
        raise ctypes.WinError(ctypes.get_last_error())
    if (d.size_hi << 32 | d.size_lo) != size:
        raise SourceChanged()
    if d.attrs & _ATTR_RO_HIDDEN_SYSTEM:
        k.SetFileAttributesW(lp(target), (d.attrs & ~_ATTR_RO_HIDDEN_SYSTEM) or 0x80)
    # el origen, otra vez: una sola llamada que no abre el archivo
    # (os.stat lo abre, y con el antivirus eso eran 0,2-0,4 ms por archivo)
    a = fad()
    if k.GetFileAttributesExW(lp(src), 0, ctypes.byref(a)) and not (
            a.attrs & _ATTR_REPARSE):
        ft = a.mtime.dwHighDateTime << 32 | a.mtime.dwLowDateTime
        return a.size_hi << 32 | a.size_lo, (ft - _FILETIME_UNIX) * 100
    st = sfs.stat(src)                           # un enlace (hay que seguirlo)
    return st.st_size, st.st_mtime_ns


def _small_posix(src, target, excl, size, _sfs, _dfs):
    """Lo mismo que _small_windows, en Linux y macOS."""
    fi = os.open(src, os.O_RDONLY | os.O_CLOEXEC)
    try:
        try:
            fo = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_CLOEXEC
                         | (os.O_EXCL if excl else os.O_TRUNC), 0o666)
        except FileExistsError:
            if excl:
                return False
            raise
        try:
            left = size
            while left:
                if STOP.is_set():
                    raise Interrupted()
                mv = memoryview(os.read(fi, min(left, SMALL_CHUNK)))
                if not mv:
                    raise SourceChanged()        # el origen es mas corto
                left -= len(mv)
                while mv:
                    mv = mv[os.write(fo, mv):]
        except BaseException:
            os.close(fo)
            with contextlib.suppress(OSError):
                os.remove(target)
            raise
        os.close(fo)
    finally:
        os.close(fi)
    return True


def _small_check_posix(src, target, _size, sfs):
    """Pone la fecha y devuelve el tamano y la fecha del origen ahora."""
    st = sfs.stat(src)
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns))
    return st.st_size, st.st_mtime_ns


_small_copy, _small_check = ((_small_windows, _small_check_windows) if os.name == "nt"
                             else (_small_posix, _small_check_posix))


def _native_small(src, dst, in_place, size, mtime_ns, sfs, dfs):
    """Copia un archivo pequeno por el camino corto. in_place: archivo nuevo,
    con su nombre y en EXCLUSIVA (devuelve False si ya habia algo con ese
    nombre: se sigue por el camino seguro); si no, a .cpypart y renombrado
    atomico. Despues, como el motor: el destino mide lo que debe y el origen
    no cambio mientras tanto (si no, se borra lo copiado). True si se copio."""
    target = dst if in_place else dst + PART
    if STOP.is_set():
        raise Interrupted()
    try:
        with SIDES.timed("dst", size):
            if not _small_copy(src, target, in_place, size, sfs, dfs):
                return False
    except FileNotFoundError:
        if _source_really_gone(sfs, src):
            raise SourceGone() from None
        raise
    try:
        try:
            now = _small_check(src, target, size, sfs)
        except FileNotFoundError:
            if _source_really_gone(sfs, src):
                raise SourceGone() from None
            raise
        if now != (size, mtime_ns):
            raise SourceChanged()
        if target != dst:
            rename_sure(dfs, target, dst, size, mtime_ns, threading.Event(),
                        "publicando archivo")
    except BaseException:
        with contextlib.suppress(OSError):
            dfs.remove(target)
        raise
    return True


_DIRECT_BROKEN = threading.Event()   # el destino no admite escritura directa
_DIRECT_READ_BROKEN = threading.Event()   # el origen no admite lectura directa
_WIN = {}


def _win_api():
    """(ctypes, wintypes, kernel32, OVERLAPPED) para la escritura directa."""
    if not _WIN:
        import ctypes
        import ctypes.wintypes as wt
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                                  wt.DWORD, wt.DWORD, wt.HANDLE]
        k.CreateFileW.restype = wt.HANDLE
        k.WriteFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD,
                                ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
        k.WriteFile.restype = wt.BOOL
        k.ReadFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD,
                               ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
        k.ReadFile.restype = wt.BOOL
        k.CloseHandle.argtypes = [wt.HANDLE]
        k.CloseHandle.restype = wt.BOOL
        k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD]
        k.VirtualAlloc.restype = ctypes.c_void_p
        k.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wt.DWORD]
        k.VirtualFree.restype = wt.BOOL
        k.GetOverlappedResult.argtypes = [wt.HANDLE, ctypes.c_void_p,
                                          ctypes.POINTER(wt.DWORD), wt.BOOL]
        k.GetOverlappedResult.restype = wt.BOOL
        k.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
        k.CreateEventW.restype = wt.HANDLE

        class OVERLAPPED(ctypes.Structure):
            _fields_ = [("Internal", ctypes.c_size_t), ("InternalHigh", ctypes.c_size_t),
                        ("Offset", wt.DWORD), ("OffsetHigh", wt.DWORD),
                        ("hEvent", wt.HANDLE)]
        _WIN.update(ct=ctypes, wt=wt, k=k, ov=OVERLAPPED)
    return _WIN


class _Overlapped:
    """Varias peticiones de lectura o escritura en camino a la vez sobre un
    archivo abierto con FILE_FLAG_OVERLAPPED, como CopyFileEx:
    mientras el disco atiende una, la siguiente ya esta en su cola (de una en
    una, el disco se queda parado entre peticion y peticion). Cada peticion
    tiene su OVERLAPPED y su evento, que viven tanto como el objeto (Windows
    escribe en ellos al terminar)."""

    def __init__(self, w, depth):
        ct, k = w["ct"], w["k"]
        self.w, self.ovs = w, []
        for _ in range(max(1, depth)):
            ov = w["ov"]()
            ov.hEvent = k.CreateEventW(None, True, False, None)
            if not ov.hEvent:
                err = ct.get_last_error()
                self.close()
                raise ct.WinError(err)
            self.ovs.append(ov)

    def run(self, h, fn, jobs, stop=None, eof_ok=False):
        """jobs: [(posicion, puntero, n)], lanzadas en orden con hasta
        'depth' en camino. Devuelve los bytes de cada una. eof_ok (lectura):
        al llegar al final del archivo no lanza mas (las que faltan dan 0).
        Nunca vuelve (ni con error ni al parar) con una peticion aun en
        camino: su bufer y su OVERLAPPED siguen en uso hasta que termina."""
        w = self.w
        ct, k = w["ct"], w["k"]
        res = [0] * len(jobs)
        free = list(range(len(self.ovs)))
        pend = deque()
        err = None
        eof = False
        nxt = 0
        while True:
            while nxt < len(jobs) and free and err is None and not eof:
                if STOP.is_set() or (stop is not None and stop.is_set()):
                    err = Interrupted()
                    break
                slot = free.pop()
                pos, ptr, m = jobs[nxt]
                ov = self.ovs[slot]
                ov.Internal = ov.InternalHigh = 0
                ov.Offset, ov.OffsetHigh = pos & 0xFFFFFFFF, pos >> 32
                if not fn(h, ptr, m, None, ct.byref(ov)):
                    e = ct.get_last_error()
                    if e != 997:                        # ERROR_IO_PENDING
                        free.append(slot)
                        if eof_ok and e == 38:          # ERROR_HANDLE_EOF
                            eof = True
                        else:
                            err = ct.WinError(e)
                        break
                pend.append((nxt, slot))
                nxt += 1
            if not pend:
                break
            j, slot = pend.popleft()
            got = w["wt"].DWORD(0)
            if k.GetOverlappedResult(h, ct.byref(self.ovs[slot]), ct.byref(got), True):
                res[j] = got.value
                if got.value < jobs[j][2]:
                    eof = True                          # (lectura) fin del archivo
            else:
                e = ct.get_last_error()
                if eof_ok and e == 38:
                    eof = True
                elif err is None:
                    err = ct.WinError(e)
            free.append(slot)
        if err is not None:
            raise err
        return res

    def close(self):
        ovs, self.ovs = self.ovs, []
        for ov in ovs:
            if ov.hEvent:
                self.w["k"].CloseHandle(ov.hEvent)


class _DirectWriter:
    """Escribe en el parcial SIN pasar por la cache de Windows: cada
    escritura va tal cual al disco o al recurso de red, con varias en camino a
    la vez. Con la cache, Windows la manda en trozos pequenos uno detras de
    otro al vaciarla, y en una VPN cada trozo espera su viaje de ida y
    vuelta. Requiere
    posiciones y tamanos multiplos de 4 KB y un bufer alineado (propio).
    Un hilo de copia tiene el suyo abierto mientras dura el archivo."""

    def __init__(self, path, chunk=None, depth=1):
        w = _win_api()
        ct, k = w["ct"], w["k"]
        self.chunk = chunk or DIRECT_CHUNK
        # GENERIC_WRITE, compartir lectura/escritura/borrado, OPEN_EXISTING (no
        # crea nada: si el destino desaparecio da error y se reintenta),
        # FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED
        h = k.CreateFileW(lp(path), 0x40000000, 7, None, 3, 0x60000000, None)
        if not h or h == ct.c_void_p(-1).value:
            raise ct.WinError(ct.get_last_error())
        try:
            self.io = _Overlapped(w, depth)
        except BaseException:
            k.CloseHandle(h)
            raise
        buf = k.VirtualAlloc(None, self.chunk, 0x3000, 0x04)   # alineado a pagina
        if not buf:
            err = ct.get_last_error()
            self.io.close()
            k.CloseHandle(h)
            raise ct.WinError(err)
        self.h, self.buf, self.w = h, buf, w

    def write_at(self, off, data, start, n, stop=None, done=None):
        """Escribe data[start:start+n] en la posicion off (n multiplo de 4 KB)
        en trozos del tamano del bufer; done(m) tras cada trozo escrito. Al
        parar (STOP/stop) no lanza mas trozos: Interrupted."""
        w = self.w
        ct, k = w["ct"], w["k"]
        if isinstance(data, bytes):
            base = ct.cast(ct.c_char_p(data), ct.c_void_p).value
        elif isinstance(data, memoryview) and not data.readonly and data.contiguous:
            base = ct.addressof(ct.c_char.from_buffer(data))
        else:
            base = None
        # bufer del bloque alineado a pagina: se escribe desde el, sin copiarlo,
        # con varios trozos en camino a la vez
        if (base is not None and not isinstance(data, bytes)
                and (base + start) % DIRECT_ALIGN == 0):
            jobs = [(off + d, base + start + d, min(self.chunk, n - d))
                    for d in range(0, n, self.chunk)]
            for (_p, _b, m), got in zip(jobs, self.io.run(self.h, k.WriteFile, jobs, stop)):
                if got != m:
                    raise OSError(errno.EIO, "escritura incompleta en el destino")
                if done is not None:
                    done(m)
            return
        d = 0
        while d < n:
            m = min(self.chunk, n - d)
            if base is not None:
                ct.memmove(self.buf, base + start + d, m)
            else:
                ct.memmove(self.buf, bytes(memoryview(data)[start + d:start + d + m]), m)
            got, = self.io.run(self.h, k.WriteFile, [(off + d, self.buf, m)], stop)
            if got != m:
                raise OSError(errno.EIO, "escritura incompleta en el destino")
            if done is not None:
                done(m)
            d += m

    def close(self):
        h, self.h = self.h, None
        if h:
            k = self.w["k"]
            k.CloseHandle(h)
            self.io.close()
            k.VirtualFree(self.buf, 0, 0x8000)


class _DirectReader:
    """Lee el origen SIN pasar por la cache de Windows, en peticiones grandes
    y con varias en camino a la vez. Con la cache, Windows lee por delante en trozos
    pequenos y un archivo de 1 GB no se queda en memoria: medido en este
    equipo (disco virtual), 30-40 MB/s con la cache y 300-365 MB/s sin ella.
    Posiciones multiplos de 4 KB y un bufer alineado a pagina (los de la
    reserva de bloques lo estan)."""

    def __init__(self, path, chunk, depth=1):
        w = _win_api()
        ct, k = w["ct"], w["k"]
        # GENERIC_READ, compartir lectura/escritura/borrado, OPEN_EXISTING,
        # FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED
        h = k.CreateFileW(lp(path), 0x80000000, 7, None, 3, 0x60000000, None)
        if not h or h == ct.c_void_p(-1).value:
            raise ct.WinError(ct.get_last_error())
        try:
            self.io = _Overlapped(w, depth)
        except BaseException:
            k.CloseHandle(h)
            raise
        self.h, self.w, self.chunk = h, w, chunk

    def readinto_at(self, off, buf, n, stop=None):
        """Lee n bytes desde 'off' al principio de 'buf' (escribible, alineado
        y con sitio para n redondeado a 4 KB). Devuelve los bytes leidos (menos
        de n solo si el archivo se acaba antes)."""
        w = self.w
        ct, k = w["ct"], w["k"]
        base = ct.addressof(ct.c_char.from_buffer(buf))
        want = -(-n // DIRECT_ALIGN) * DIRECT_ALIGN
        if off % DIRECT_ALIGN or base % DIRECT_ALIGN or want > len(buf):
            raise OSError(errno.EINVAL, "lectura directa sin alinear")
        jobs = [(off + d, base + d, min(self.chunk, want - d))
                for d in range(0, want, self.chunk)]
        got = 0
        for r, (_p, _b, m) in zip(self.io.run(self.h, k.ReadFile, jobs, stop, eof_ok=True), jobs):
            got += r
            if r < m:                           # fin del archivo
                break
        return min(got, n)

    def close(self):
        h, self.h = self.h, None
        if h:
            self.w["k"].CloseHandle(h)
            self.io.close()


def _direct_unsupported(e):
    """True si el error dice que el destino no admite escritura directa
    (funcion/parametro no valido, no soportado): se sigue con la cache."""
    return getattr(e, "winerror", None) in (1, 50, 87, 1784)


def _direct_wanted(dfs, path, big=False):
    """Escritura sin la cache de Windows: en recursos de red siempre, y en
    disco local para los archivos grandes (medido, el doble
    de rapido hasta tener los datos en el disco; con la cache se copian
    primero a memoria y luego otra vez al disco). En archivos pequenos no:
    alli cada escritura tendria que esperar al disco."""
    if os.name != "nt" or getattr(dfs, "remote", False) or DIRECT_IO == "off" \
            or _DIRECT_BROKEN.is_set():
        return False
    if DIRECT_IO == "force":
        return True
    try:
        return bool(big or dfs.is_network(path))
    except OSError:
        return False


# ---------------------------------------------------------------- sistemas de archivos
# El motor de bloques trabaja sobre un "sistema de archivos" con la misma
# interfaz para local (incluye rutas UNC y montajes), SMB (smbprotocol) y
# SFTP (paramiko): asi smb:// y sftp:// tienen bloques en paralelo, diario,
# reanudacion por bloques, --delta y --mirror igual que una carpeta local.
# / The block engine runs on a filesystem object with the same interface for
# local paths (UNC/mounts included), SMB and SFTP.

class FStat:
    """stat minimo comun (tamano, fechas en ns, modo)."""
    __slots__ = ("st_size", "st_mtime_ns", "st_atime_ns", "st_mode")

    def __init__(self, size, mtime_ns, atime_ns=None, mode=0):
        self.st_size = size
        self.st_mtime_ns = mtime_ns
        self.st_atime_ns = mtime_ns if atime_ns is None else atime_ns
        self.st_mode = mode


_EPOCH = None


def _dt_ns(dt):
    """datetime (UTC, con o sin zona) -> ns desde 1970 sin perder precision."""
    global _EPOCH
    import datetime as _dtmod
    if _EPOCH is None:
        _EPOCH = _dtmod.datetime(1970, 1, 1, tzinfo=_dtmod.timezone.utc)
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_dtmod.timezone.utc)
    d = dt - _EPOCH
    return (d.days * 86400 + d.seconds) * 1_000_000_000 + d.microseconds * 1000


def _is_reparse_dir(entry):
    """Windows: carpeta que es una union (junction) o punto de reanalisis;
    igual que un enlace simbolico, no se recorre (evita bucles y salir del
    arbol)."""
    try:
        if getattr(entry, "is_junction", None) and entry.is_junction():
            return True
        attrs = getattr(entry.stat(follow_symlinks=False),
                        "st_file_attributes", 0)
        return bool(attrs & 0x400)          # FILE_ATTRIBUTE_REPARSE_POINT
    except OSError:
        return False


class LocalFS:
    """Disco local, rutas UNC (\\\\servidor\\recurso) y montajes de red."""
    remote = False
    scheme = "local"
    case_insensitive = os.name == "nt"

    # --- rutas
    def join(self, a, *p):
        return os.path.join(a, *p)

    def dirname(self, p):
        return os.path.dirname(p)

    def basename(self, p):
        return os.path.basename(p)

    def key(self, p):
        return os.path.normcase(os.path.normpath(p))

    def display(self, p):
        return p

    def is_network(self, p):
        return is_network_path(p)

    # --- metadatos
    def stat(self, p):
        return os.stat(lp(p))

    def exists(self, p):
        return os.path.exists(lp(p))

    def isfile(self, p):
        return os.path.isfile(lp(p))

    def isdir(self, p):
        return os.path.isdir(lp(p))

    def islink(self, p):
        return os.path.islink(lp(p))

    def getsize(self, p):
        return os.path.getsize(lp(p))

    def free_space(self, p):
        try:
            if os.name == "nt":
                import nt                               # (ya cargado por os)
                return nt._getdiskusage(lp(p))[1]       # (lo que usa shutil)
            st = os.statvfs(lp(p))
            return st.f_bavail * st.f_frsize
        except OSError:
            return None

    # --- contenido
    def open(self, p, mode="rb"):
        return open(lp(p), mode)

    def create_excl(self, p):
        fd = os.open(lp(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY
                     | getattr(os, "O_BINARY", 0), 0o644)
        return os.fdopen(fd, "wb")

    def sync(self, f):
        f.flush()
        os.fsync(f.fileno())

    def truncate(self, p, size):
        with open(lp(p), "r+b") as f:
            f.truncate(size)

    def utime(self, p, atime_ns, mtime_ns):
        os.utime(lp(p), ns=(atime_ns, mtime_ns))

    # --- estructura
    def replace(self, a, b):
        os.replace(lp(a), lp(b))

    def move(self, a, b):
        try:
            os.replace(lp(a), lp(b))
        except OSError as e:
            if e.errno != errno.EXDEV:
                raise
            shutil.move(lp(a), lp(b))   # otro volumen (montaje anidado)

    def remove(self, p):
        os.remove(lp(p))

    def rmdir(self, p):
        os.rmdir(lp(p))

    def rmtree(self, p):
        shutil.rmtree(lp_force(p))

    def makedirs(self, p):
        os.makedirs(lp(p), exist_ok=True)

    def listdir(self, p):
        return os.listdir(lp(p))

    def scandir(self, p):
        """[(nombre, tipo, es_enlace, tamano, mtime_ns)] con tipo 'dir' |
        'file' | 'other'. Los enlaces a carpetas (y uniones de Windows) son
        'other': no se recorren. Los enlaces a archivos son 'file' (se copia
        el destino del enlace). FIFO, dispositivos y enlaces rotos: 'other'.
        En Windows el tamano y la fecha vienen gratis con el listado."""
        out = []
        with os.scandir(lp_force(p)) as it:
            for e in it:
                size = mtime = None
                try:
                    link = e.is_symlink()
                    if e.is_dir(follow_symlinks=False):
                        kind = "other" if _is_reparse_dir(e) else "dir"
                    elif e.is_file():
                        kind = "file"
                        st = e.stat()
                        size, mtime = st.st_size, st.st_mtime_ns
                    else:
                        kind = "other"
                except OSError:
                    link, kind = False, "other"
                out.append((e.name, kind, link, size, mtime))
        return out


LOCAL = LocalFS()


WALK_AHEAD = 8          # carpetas listandose a la vez en un recurso de red


def fs_walk(fs, top, onerror=None):
    """Equivalente a os.walk(top, topdown=True, followlinks=False) sobre
    cualquier sistema de archivos. Un error al listar la carpeta raiz se
    propaga; en una subcarpeta, si se da onerror(ruta, error) se le avisa y
    se sigue con las demas (si no, se propaga). Las carpetas se pueden podar
    modificando la lista 'dirs' in situ. Devuelve (ruta, carpetas, archivos,
    otros, meta) con meta = {archivo: (tamano, mtime_ns)} (None si no se
    sabe) y 'otros' = enlaces a carpetas, uniones, FIFO, enlaces rotos (no
    se copian).
    En un recurso de red del sistema (UNC, unidad de red, montaje) cada
    listado es al menos un viaje de ida y vuelta: las WALK_AHEAD carpetas
    que van a salir despues se listan ya, a la vez. El orden, la poda y los
    errores no cambian."""
    pool = (_Pool(WALK_AHEAD) if fs is LOCAL and WALK_AHEAD > 1
            and is_network_path(top) else None)
    ahead = {}                                  # ruta -> Future de su listado
    try:
        yield from _fs_walk(fs, top, onerror, pool, ahead)
    finally:
        if pool is not None:
            for f in ahead.values():
                f.cancel()
            pool.shutdown(wait=False, cancel_futures=True)


def _fs_walk(fs, top, onerror, pool, ahead):
    stack = [top]
    while stack:
        cur = stack.pop()
        if pool is not None:
            for p in stack[-WALK_AHEAD:]:
                if p not in ahead:
                    ahead[p] = pool.submit(fs.scandir, p)
        dirs, files, others, meta = [], [], [], {}
        try:
            listing = through_cuts(lambda: ahead.pop(cur).result() if cur in ahead
                                   else list(fs.scandir(cur)), "leyendo carpetas")
        except (PermissionError, NotADirectoryError, FileNotFoundError) as e:
            if onerror is None or cur == top:
                raise
            onerror(cur, e)
            continue
        except OSError as e:
            if onerror is None or cur == top or not _permanent_listing_error(e):
                raise
            onerror(cur, e)
            continue
        remote = getattr(fs, "remote", False)
        for name, kind, _link, size, mtime in listing:
            if remote and not _safe_name(name):
                log(f"  aviso: se ignora un nombre no valido que envio el servidor "
                    f"({name!r}): podria escribir fuera del destino")
                continue
            if kind == "dir":
                dirs.append(name)
            elif kind == "file":
                files.append(name)
                meta[name] = (size, mtime)
            else:
                others.append(name)
        dirs.sort()
        files.sort()
        yield cur, dirs, files, others, meta
        for d in reversed(dirs):
            stack.append(fs.join(cur, d))


def _permanent_listing_error(e):
    """Error al listar una carpeta que no se arregla reintentando (permisos,
    nombre no valido...); los cortes de red si se reintentan."""
    return (getattr(e, "winerror", None) in (5, 123, 1920)
            or e.errno in (errno.EACCES, errno.EPERM, errno.ENOTDIR, errno.EINVAL))


# Carpetas del sistema que un usuario normal no puede leer y que no tienen
# datos suyos: si no se pueden listar se omiten sin dar error.
_SYSTEM_DIRS_CF = {"system volume information", "$recycle.bin", "lost+found",
                   "config.msi", "recovery"}


def rel_posix(fs, path, root):
    """Ruta relativa con '/' (en Windows local se cambia la barra invertida;
    en Linux/macOS una barra invertida es parte del nombre)."""
    r = fs_relpath(fs, path, root)
    if not getattr(fs, "remote", False) and os.sep != "/":
        r = r.replace(os.sep, "/")
    return r


def fs_relpath(fs, path, root):
    """Ruta relativa con el separador del sistema de archivos ('' = raiz)."""
    if not getattr(fs, "remote", False):
        r = os.path.relpath(path, root)
        return "" if r == "." else r
    if not root:
        return path.strip("/")
    root = root.rstrip("/")
    if path.rstrip("/") == root:
        return ""
    if not path.startswith(root + "/"):
        raise ValueError(f"{path} no esta dentro de {root}")
    return path[len(root) + 1:]


def rel_to_fs(fs, rel):
    """Ruta relativa (con / o con el separador local) -> separador de fs."""
    if not getattr(fs, "remote", False):
        return rel.replace("/", os.sep)
    return rel.replace("\\", "/")


_NETPATH = {"t": -1e9, "rows": None, "drives": {}}
_NETPATH_LOCK = threading.Lock()
_NETPATH_TTL = 30.0


def _netpath_cache(key, read):
    """Lo que dice el sistema sobre unidades y montajes cambia muy poco y se
    pregunta por cada archivo copiado: se guarda 30 s (en macOS leer los
    montajes es lanzar 'mount'; en Linux, leer /proc/mounts)."""
    now = time.monotonic()
    with _NETPATH_LOCK:
        if now - _NETPATH["t"] >= _NETPATH_TTL:
            _NETPATH["t"], _NETPATH["rows"] = now, None
            _NETPATH["drives"] = {}
        got = _NETPATH["drives"].get(key) if key != "rows" else _NETPATH["rows"]
    if got is not None:
        return got
    got = read()
    with _NETPATH_LOCK:
        if key == "rows":
            _NETPATH["rows"] = got
        else:
            _NETPATH["drives"][key] = got
    return got


def _mount_rows():
    """[(punto de montaje, tipo)] de este sistema (Linux/macOS/BSD)."""
    if os.path.exists("/proc/mounts"):
        with open("/proc/mounts", encoding="utf-8", errors="replace") as f:
            return [ln.split()[1:3] for ln in f if len(ln.split()) > 2]
    out = subprocess.run(["mount"], capture_output=True, text=True,
                         timeout=10).stdout       # macOS / BSD
    rows = []
    for ln in out.splitlines():
        m = re.match(r".+? on (.+?) \(([^,)]+)", ln)
        if m:
            rows.append([m.group(1), m.group(2)])
    return rows


def is_network_path(path):
    """Mejor esfuerzo: True si path esta en un recurso de red (UNC o un
    montaje cifs/smb/nfs/sshfs...). Sirve para ajustar los hilos."""
    try:
        ap = os.path.abspath(path)
    except (OSError, ValueError):
        return False
    if os.name == "nt":
        if ap.startswith("\\\\"):
            return True
        try:
            import ctypes
            drive = os.path.splitdrive(ap)[0].upper() + "\\"
            return _netpath_cache(
                drive, lambda: ctypes.windll.kernel32.GetDriveTypeW(drive)) == 4  # REMOTE
        except (AttributeError, OSError, ValueError):
            return False
    net = ("cifs", "smb", "smbfs", "smb3", "nfs", "nfs4", "afs", "sshfs",
           "fuse.sshfs", "webdav", "davfs", "fuse.rclone", "9p")
    best, best_type = "", ""
    try:
        rows = _netpath_cache("rows", _mount_rows)
    except (OSError, subprocess.SubprocessError):
        return False
    for mp, typ in rows:
        mp = mp.replace("\\040", " ")
        if (ap == mp or ap.startswith(mp.rstrip("/") + "/")) and len(mp) > len(best):
            best, best_type = mp, typ
    return best_type.lower() in net


def read_exact(f, n):
    """Lee exactamente n bytes salvo fin de archivo (los clientes de red
    pueden devolver lecturas parciales)."""
    parts, got = [], 0
    while got < n:
        b = f.read(n - got)
        if not b:
            break
        parts.append(b)
        got += len(b)
    return parts[0] if len(parts) == 1 else b"".join(parts)


def file_fingerprints(path, size, fs=None):
    """Huella del archivo: hash de los primeros y ultimos FP_SIZE bytes.
    Al reanudar se compara con la guardada en el diario para saber si el
    origen sigue siendo el MISMO archivo y no ha cambiado.
    / Source fingerprint: hash of the first and last FP_SIZE bytes; checked on
    resume to prove the source is still the same file."""
    fs = fs or LOCAL
    n = min(FP_SIZE, size)
    with fs.open(path, "rb") as f:
        head = read_exact(f, n)
        if size > FP_SIZE:
            f.seek(size - FP_SIZE)
            tail = read_exact(f, FP_SIZE)
        else:
            tail = head
    return (_h_blake2b(head), _h_blake2b(tail))


def is_gone(name):
    """Un resto al que remove_free ya cambio el nombre para borrarlo."""
    return name.endswith(GONE) and re.search(
        r"(\.cpypart(\.\w+)*|\.copyresume\.lock)\.[0-9a-f]{8}\.borrar$", name)


def remove_free(path, fs):
    """Borra un resto de una copia cortada y deja libre su nombre. Si el equipo
    se apago, el servidor SMB sigue horas con el abierto y no lo borra hasta
    cerrarlo (y nadie puede crear otro igual): antes se le cambia el nombre."""
    if not path.endswith(GONE) and (
            is_network_path(path) if fs is LOCAL else isinstance(fs, SMBVFS)):
        new = path + "." + os.urandom(4).hex() + GONE
        fs.replace(path, new)
        path = new
    fs.remove(path)


def remove_quiet(path, fs=None, free=False):
    fs = fs or LOCAL
    try:
        if free:
            remove_free(path, fs)
        else:
            fs.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        log(f"  aviso: no se pudo borrar {fs.display(path)}: {e}")


def remove_leftovers(dst, fs=None, keep_part=False):
    """Borra el parcial y el diario de un archivo. keep_part=True conserva el
    .cpypart (en --delta es la base: contiene el destino anterior y no se
    debe tirar). El bloqueo .cpypart.lock NO se toca: solo lo suelta quien
    lo tiene (antes se borraba aqui y dos copias podian escribir a la vez)."""
    suffixes = (STATE,) if keep_part else (PART, STATE)
    for suffix in suffixes + LEGACY:
        remove_quiet(dst + suffix, fs, free=True)


# Errores que suelen ser transitorios en redes, VPN y recursos SMB/NFS.
_TRANSIENT_ERRNOS = {
    getattr(errno, name) for name in (
        "EIO", "EINTR", "EAGAIN", "EBUSY", "ETIMEDOUT", "ECONNRESET",
        "ECONNABORTED", "ECONNREFUSED", "ENETDOWN", "ENETUNREACH",
        "ENETRESET", "EHOSTUNREACH", "EHOSTDOWN", "EPIPE", "ESTALE",
        # montaje de red caido (CIFS/NFS/SSHFS): "transport endpoint is not
        # connected", "remote I/O error"
        "ENOTCONN", "EREMOTEIO",
        # el archivo abierto deja de valer al caer la conexion (en Windows,
        # el error 6 de un recurso de red llega a Python como EBADF)
        "EBADF",
        # USB arrancado / montaje caido: el destino desaparece y puede volver:
        "ENOENT", "ENODEV", "ENXIO",
    ) if hasattr(errno, name)
}
# Windows, red: 6 = el archivo abierto ya no vale (se cayo la conexion o la
# VPN), 51/53/67 = no se encuentra la ruta/recurso de red, 54 = red ocupada,
# 55 = el recurso de red ya no esta disponible, 57/58 = error de red, 59 =
# error de red inesperado, 64 = el nombre de red ya no existe, 71 = el
# servidor no acepta mas conexiones ahora, 121 = tiempo de espera agotado,
# 240 = sesion cancelada, 1203/1222/1231/1232/1236/2250 = sin red o
# conexion perdida, 100xx = sockets. 21 = dispositivo no listo, 1117 =
# error E/S de dispositivo (USB).
_TRANSIENT_WINERRORS = {6, 21, 51, 53, 54, 55, 57, 58, 59, 64, 67, 71, 121, 240,
                        1117, 1203, 1222, 1231, 1232, 1236, 2250,
                        10050, 10051, 10052, 10053, 10054, 10060, 10061, 10065}


def is_transient_io_error(exc):
    """Distingue cortes recuperables de errores permanentes (permisos/espacio)."""
    if isinstance(exc, RemoteError):
        return exc.transient
    if isinstance(exc, (socket.timeout, TimeoutError, ConnectionError)):
        return True
    return (getattr(exc, "errno", None) in _TRANSIENT_ERRNOS
            or getattr(exc, "winerror", None) in _TRANSIENT_WINERRORS)


def net_down():
    """True si algun lado de red de la copia no responde ahora mismo (VPN o
    NAS caidos). Si todos responden, lo que falla es ese archivo."""
    return any(down() for down in NET_DOWN)


_IO_BACK = {}        # que se hacia -> veces que volvio tras un corte
_WAITING = {}        # hilo -> desde cuando espera a que vuelva la red


def retry_io(fn, stop, what):
    """Reintenta fallos de red/USB (y cortes de protocolos remotos); propaga
    enseguida errores permanentes. Cuando a un hilo le vuelve la conexion,
    los que esperaban para lo mismo (what) lo intentan ya, sin acabar su
    espera (hasta 30 s).

    Se corta al llegar a MAX_RETRIES intentos (--max-retries) o cuando la
    racha de fallos supera RETRY_MAX_SEC (--max-retry-min); asi un sector
    danado no cuelga el script. Los fallos mientras un lado de red no
    responde (net_down) no cuentan: se espera lo que haga falta y, cuando
    vuelve, la cuenta empieza de cero.
    """
    try:
        return _retry_io(fn, stop, what)
    finally:
        _WAITING.pop(threading.get_ident(), None)


def _retry_io(fn, stop, what):
    attempt = base = 0              # base: intentos hasta la ultima vez sin red
    first_fail = since = None
    while True:
        if STOP.is_set():
            raise Interrupted()             # Ctrl+C: no se empieza ni se reintenta nada
        try:
            result = fn()
            if attempt:
                _IO_BACK[what] = _IO_BACK.get(what, 0) + 1
                log(f"  {what}: la conexion ha vuelto (tras {attempt} reintentos, "
                    f"{human_time(time.monotonic() - first_fail)})", console=_tell("vuelve", 10))
            return result
        except (OSError, RemoteError) as e:
            if STOP.is_set():
                raise Interrupted() from None
            if (stop.is_set() or not is_transient_io_error(e)
                    or getattr(e, "_retry_exhausted", False)):
                raise  # permanente, cancelado, o ya agotado por un retry_io interior
            now = time.monotonic()
            if first_fail is None:
                first_fail = since = now
                if NET_DOWN:
                    NET_CUT.set()
            if attempt and net_down():
                base, since = attempt, now
                _WAITING[threading.get_ident()] = first_fail
            elapsed = now - since
            if MAX_RETRIES and attempt - base >= MAX_RETRIES:
                log(f"  ! {what}: {e} -> se abandona tras {attempt} "
                    f"reintentos (--max-retries)")
                e._retry_exhausted = True
                raise
            if RETRY_MAX_SEC and elapsed >= RETRY_MAX_SEC:
                log(f"  ! {what}: {e} -> se abandona tras "
                    f"{human_time(now - first_fail)} de reintentos")
                e._retry_exhausted = True
                raise
            delay = min(30, 2 ** min(attempt, 5))
            if RETRY_MAX_SEC:
                delay = max(1, min(delay, RETRY_MAX_SEC - elapsed))
            attempt += 1
            total = f"/{MAX_RETRIES}" if MAX_RETRIES and not NET_DOWN else ""
            # en la consola, los primeros y luego uno de cada 5 (un corte de
            # varios minutos con varios hilos no llena la pantalla); en el
            # --log, todos
            log(f"  ! {what}: {e} -> reintento {attempt}{total} "
                f"en {human_time(delay)}",
                console=(attempt <= 2 or attempt % 5 == 0) and _tell("corte", 30))
            # espera que se corta al momento con Ctrl+C (STOP) o si la tarea
            # se cancela (stop)
            until = time.monotonic() + delay
            back = _IO_BACK.get(what)
            while time.monotonic() < until and _IO_BACK.get(what) == back:
                if STOP.is_set():
                    raise Interrupted() from None
                if stop.wait(min(0.2, max(0.0, until - time.monotonic()))):
                    raise


def through_cuts(fn, what):
    """fn() en una copia por red, para lo que decide que hay que copiar: un
    corte no puede pasar por "no esta" o "es distinto" (se copiaria otra vez
    entero). Mientras un lado no responda se espera a que vuelva; si responden
    los dos, se repite una sola vez y el error sigue su camino."""
    if not NET_DOWN:
        return fn()
    again = False

    def go():
        nonlocal again
        try:
            return fn()
        except (OSError, RemoteError) as e:
            up = not net_down()
            e._retry_exhausted = again and up
            again = up
            raise
    return retry_io(go, threading.Event(), what)


def no_server(e):
    """True si este "no existe" es que no se encuentra el servidor o el
    recurso (red caida, NAS arrancando), no que falte ese archivo."""
    return getattr(e, "winerror", None) in (53, 67)


def is_there(fs, path, folder_too=False):
    """Los datos del archivo (stat) o None si no esta. "No existe" solo vale si
    su carpeta se ve: con la red caida (o el NAS arrancando) Windows y el
    servidor tambien lo dicen, y eso aqui es un error (se reintenta), no una
    respuesta. folder_too: puede faltar tambien su carpeta (basta con que la
    red responda)."""
    try:
        return fs.stat(path)
    except FileNotFoundError as e:
        if no_server(e) or not fs.isdir(fs.dirname(path)) and (
                not folder_too or net_down()):
            raise
        return None


def read_if_there(fs, path, n=-1):
    """Los primeros n bytes del archivo (todo, por defecto) o None si de
    verdad no esta (como is_there)."""
    try:
        with fs.open(path, "rb") as f:
            return f.read(n)
    except FileNotFoundError:
        # open() no dice si era la red: se confirma
        if is_there(fs, path) is not None:
            raise
        return None


def rename_sure(fs, a, b, size, mtime_ns, stop, what):
    """Renombra a -> b con reintentos. Si un corte se lleva la respuesta de un
    renombrado que el servidor SI hizo, al repetirlo 'a' ya no existe: si b
    mide y tiene la fecha que debe, esta hecho."""
    tried = False

    def go():
        nonlocal tried
        first, tried = not tried, True
        try:
            fs.replace(a, b)
        except FileNotFoundError:
            if first:
                raise
            st = fs.stat(b)
            if st.st_size != size or not mtimes_equal(st.st_mtime_ns, mtime_ns):
                raise
    retry_io(go, stop, what)


# ---------------------------------------------------------------- limitador de banda
class RateLimiter:
    """Limita bytes/segundo EN TOTALIDAD entre todos los hilos (--bwlimit)."""

    def __init__(self, bytes_per_sec):
        self.bps = bytes_per_sec
        self.lock = threading.Lock()
        self.next_t = 0.0

    def consume(self, n):
        if self.bps <= 0 or n <= 0:
            return
        with self.lock:
            now = time.monotonic()
            start = max(now, self.next_t)
            self.next_t = start + n / self.bps
        wait = start - now
        if wait > 0:
            time.sleep(wait)


def throttle(n):
    """Cobra n bytes al limitador de --bwlimit (si esta activo)."""
    if RATE is not None:
        RATE.consume(n)


def parse_bwlimit(text):
    """'500' (KB/s) | '500K' | '5M' | '1G' | '500B' (bytes/s) | '0' -> bytes
    por segundo. 0 = sin limite."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([KkMmGg]?)([Bb]?)(?:/[Ss])?\s*",
                     text or "")
    if not m:
        raise ValueError(f"limite de ancho de banda no valido: {text!r} "
                         f"(prueba con 500, 500K, 5M... / invalid bandwidth: try 500, 500K, 5M)")
    v = float(m.group(1))
    unit = m.group(2).upper()
    if not unit and m.group(3):
        return int(v)                      # '500B' = 500 bytes/s
    mult = {"": 1024, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[unit]
    return int(v * mult)


def bwlimit_type(text):
    try:
        return parse_bwlimit(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


# ---------------------------------------------------------------- SHA-256

def sha256_prefetch(path, size, bs, threads, stop, progress, is_src=False,
                    fs=None):
    """SHA-256 leyendo varios bloques por adelantado (lecturas en paralelo).

    El hash es secuencial, pero las lecturas van en paralelo y se solapan con
    el calculo, llenando el enlace (local o red). Cada bloque se reintenta por
    separado ante cortes de red/USB. is_src=True: si el archivo desaparece se
    levanta SourceGone (y SourceChanged si encoge) en vez de reintentar. El
    tamano de lectura se limita a 4..16 MB por bloque para no disparar la
    memoria con --block-mb grande.
    """
    fs = fs or LOCAL
    bs = min(max(bs, 4 * 1024 * 1024), 16 * 1024 * 1024)
    h = hashlib.sha256()
    nblocks = (size + bs - 1) // bs
    label = "leyendo origen" if is_src else "leyendo destino"

    def read_block(i):
        want = min(bs, size - i * bs)
        if STOP.is_set():
            raise Interrupted()
        if stop.is_set():
            raise Cancelled()

        def rd():
            try:
                with fs.open(path, "rb") as f:
                    f.seek(i * bs)
                    data = read_exact(f, want)
            except FileNotFoundError:
                if is_src and _source_really_gone(fs, path):
                    raise SourceGone() from None
                raise
            if is_src and len(data) != want:
                raise SourceChanged()
            throttle(len(data))
            return data
        return retry_io(rd, stop, label)

    if threads <= 1 or nblocks <= 1:
        # un solo bloque o un solo hilo: sin hilos (menos overhead)
        for i in range(nblocks):
            data = read_block(i)
            h.update(data)
            progress["bytes"] += len(data)
        return h.hexdigest()

    with _Pool(max_workers=threads) as ex:
        window, nxt = deque(), 0
        try:
            while nxt < nblocks or window:
                while nxt < nblocks and len(window) < threads * 2:
                    window.append(ex.submit(read_block, nxt))
                    nxt += 1
                if STOP.is_set():
                    raise Interrupted()
                if stop.is_set():
                    raise Cancelled()
                data = window.popleft().result()
                h.update(data)
                progress["bytes"] += len(data)
        except BaseException:
            stop.set()
            for fut in window:
                fut.cancel()
            raise
    return h.hexdigest()


# ---------------------------------------------------------------- diario de bloques
# Formato de <destino>.cpypart.state (texto, una linea por evento):
#   {"v": 2, "size": ..., "mtime_ns": ..., "block_size": ...}   <- cabecera
#   <indice> <hash> <crc32>   bloque confirmado (CRC protege la linea; hash
#                             "-" si la copia no calcula huellas)
#   ! <indice> <crc32>        bloque invalidado (hay que recopiarlo)
# Se aceptan tambien lineas antiguas de 2 campos sin CRC (versiones previas).
# El diario se escribe y se lee en binario (UTF-8, fin de linea \n) para que
# sea identico en local, SMB y SFTP.


def journal_line(idx, h):
    """Linea del diario con CRC32: '<indice> <hash> <crc>'. Una linea danada se
    detecta al reanudar y ese bloque se vuelve a copiar."""
    base = f"{idx} {h}"
    return base + " " + format(zlib.crc32(base.encode()) & 0xFFFFFFFF, "08x") + "\n"


def journal_invalidate(idx):
    base = f"! {idx}"
    return base + " " + format(zlib.crc32(base.encode()) & 0xFFFFFFFF, "08x") + "\n"


def state_create(dst, size, mtime_ns, bs, head=None, tail=None, fs=None,
                 extra=None):
    fs = fs or LOCAL
    header = {"v": STATE_VERSION, "size": size, "mtime_ns": mtime_ns, "block_size": bs}
    if head is not None:
        header["head"] = head      # huella del origen al crear el diario
        header["tail"] = tail
    if extra:
        header.update(extra)
    with fs.open(dst + STATE, "wb") as f:
        # (sin forzarla a disco: lo hace la primera anotacion, y hasta
        # entonces no hay bloques que perder)
        f.write((json.dumps(header) + "\n").encode("utf-8"))


def state_append(dst, text, fs=None, sync=True):
    fs = fs or LOCAL
    with fs.open(dst + STATE, "ab") as f:
        f.write(text.encode("utf-8"))
        if sync:
            fs.sync(f)


def state_header(dst, fs=None):
    """Cabecera del diario (dict) o None."""
    raw = read_if_there(fs or LOCAL, dst + STATE, 65536)
    try:
        h = json.loads(raw.partition(b"\n")[0].decode("utf-8")) if raw else None
    except (ValueError, UnicodeDecodeError):
        return None
    return h if isinstance(h, dict) else None


def state_load(dst, size, mtime_ns, bs, nblocks, fp=None, fs=None):
    """Devuelve (done, motivo). done = {indice: hash} en orden de confirmacion, o
    None si hay que empezar de cero (y motivo explica por que).
    fp = (huella_inicial, huella_final) del origen AHORA; si el diario guardo
    sus huellas y no coinciden, el origen cambio y no se puede reanudar."""
    fs = fs or LOCAL
    # (un error al leerlo no es "no hay": empezar de cero tiraria lo copiado)
    raw = read_if_there(fs, dst + STATE)
    if raw is None:
        return None, "no hay archivo de estado"
    lines = raw.decode("utf-8", errors="replace").splitlines(keepends=True)
    if len(lines) > 1 and not lines[-1].endswith("\n"):
        # Ultima linea cortada por un apagado brusco: se recorta el diario a
        # la ultima linea completa; si no, la siguiente anotacion se pegaria
        # a la basura y el diario entero dejaria de valer (CRC).
        try:
            fs.truncate(dst + STATE, raw.rfind(b"\n") + 1)
        except OSError:
            pass
        lines = lines[:-1]
    try:
        h = json.loads(lines[0]) if lines else None
        if not isinstance(h, dict):
            raise ValueError
    except ValueError:
        return None, "el archivo de estado esta vacio o danado"
    if h.get("v") != STATE_VERSION:
        return None, "estado de una version anterior del script"
    if h.get("size") != size:
        return None, "el tamano del origen ha cambiado desde que se guardo el estado"
    if h.get("mtime_ns") != mtime_ns:
        # Cualquier cambio de fecha = probable cambio de contenido.
        return None, ("el archivo de origen ha cambiado desde que se "
                      "guardo el estado (fecha distinta)")
    head_old, tail_old = h.get("head"), h.get("tail")
    if fp is not None and head_old is not None and tail_old is not None:
        # La fecha es la misma: la huella de contenido descubre cambios
        # con la fecha forjada o restaurada (p. ej. copia -p o touch -r).
        if fp[0] != head_old or fp[1] != tail_old:
            return None, ("el contenido del origen ha cambiado "
                          "(huella inicial/final distinta)")
    if h.get("block_size") != bs:
        old = (h.get("block_size") or 0) // 1048576
        return None, f"distinto tamano de bloque (antes {old} MB, ahora {bs // 1048576} MB)"
    if not is_there(fs, dst + PART):
        return None, "falta el archivo parcial en el destino"
    done = {}
    for line in lines[1:]:
        if not line.endswith("\n"):  # ultima linea cortada por un corte brusco
            break
        p = line.split()
        if len(p) == 3:  # linea con CRC32 (formato nuevo)
            base = f"{p[0]} {p[1]}"
            try:
                crc_ok = ((zlib.crc32(base.encode()) & 0xFFFFFFFF)
                          == int(p[2], 16))
            except ValueError:
                crc_ok = False
            if not crc_ok:
                if "!" in line:
                    return None, "el diario de bloques esta danado (CRC)"
                continue                 # ese bloque se vuelve a copiar
            p = p[:2]
        try:
            if len(p) == 2 and p[0] == "!":
                done.pop(int(p[1]), None)
            elif len(p) == 2:
                i = int(p[0])
                if 0 <= i < nblocks:
                    done.pop(i, None)
                    done[i] = p[1]
        except ValueError:
            continue
    if hash_name_of(h) not in BLOCK_HASHES:
        # sin huellas, o hechas con una libreria que aqui no esta: los bloques
        # valen igual (los que se comprueban, contra el origen)
        done = dict.fromkeys(done, NO_HASH)
    return done, ""


def journal_bs(dst, bs, fs):
    """El tamano de bloque de la copia a medias de dst; si no la hay, bs
    (cambiar --block-mb no obliga a empezarla de cero)."""
    old = (state_header(dst, fs) or {}).get("block_size")
    return old if isinstance(old, int) and 0 < old <= 1 << 30 and not old % (1 << 20) else bs


_SPACE = {}
_SPACE_LOCK = threading.Lock()


def check_space(path, needed, fs=None):
    """Hay sitio para 'needed' bytes? El espacio libre se pregunta como mucho
    cada 30 s por carpeta (en red cada pregunta es un viaje) y entre medias se
    descuenta lo que se va reservando."""
    fs = fs or LOCAL
    key = (id(fs), path)
    now = time.time()
    with _SPACE_LOCK:
        got = _SPACE.get(key)
        if got and now - got[0] < 30 and got[1] - needed >= 0:
            _SPACE[key] = (got[0], got[1] - needed)
            return
    free = fs.free_space(path)
    if free is None:
        return  # no se puede saber; se descubrira al escribir
    with _SPACE_LOCK:
        _SPACE[key] = (now, free - needed)
    if free < needed:
        raise RuntimeError(f"no hay espacio suficiente en el destino "
                           f"(libre {human(free)}, necesario {human(needed)})")


# ------------------------------------------- huellas de bloques (manifiesto)
# Con --sync/--delta, tras copiar un archivo grande se guarda en
# DESTINO/.copyresume/blocks/ la huella de cada bloque (una copia normal no
# las calcula). En la siguiente --sync/--delta, si el archivo del
# destino no ha cambiado desde entonces (mismo tamano y fecha), se sabe que
# bloques hay que reescribir leyendo SOLO el origen: no hace falta releer el
# destino por la red. / Block-hash manifest: lets --delta find the changed
# blocks by reading only the source.

def manifest_path(dfs, dst_root, rel):
    # la barra invertida solo es separador en Windows (en Linux es parte del
    # nombre: "a\\b.txt" no es "a/b.txt")
    key = (rel.replace("\\", "/") if os.name == "nt" else rel).strip("/")
    if getattr(dfs, "case_insensitive", False):
        key = key.casefold()
    name = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:40] + ".json"
    return dfs.join(dst_root, MANIFEST_DIR, "blocks", name)


def manifest_load(dfs, mpath, dst_st, bs, out=None):
    """Hashes por bloque si el manifiesto describe EXACTAMENTE el archivo
    actual del destino (tamano, fecha y tamano de bloque) y su algoritmo de
    huella esta disponible aqui; si no, None.
    out (dict): recibe "fp", la huella del primer y ultimo MB guardada, y
    "hash", el algoritmo de las huellas de bloque."""
    if not mpath:
        return None
    try:
        raw = dfs.basename(mpath) in _manifest_names(dfs, dfs.dirname(mpath)) \
            and read_if_there(dfs, mpath)
        data = json.loads(raw.decode("utf-8")) if raw else None
    except (ValueError, UnicodeDecodeError):
        return None
    if (not isinstance(data, dict) or data.get("v") != 1
            or data.get("size") != dst_st.st_size
            or data.get("mtime_ns") != dst_st.st_mtime_ns
            or data.get("block_size") != bs
            or hash_name_of(data) not in BLOCK_HASHES):
        return None
    hashes = data.get("hashes")
    if (not isinstance(hashes, list)
            or len(hashes) != (dst_st.st_size + bs - 1) // bs
            or not all(isinstance(x, str) for x in hashes)):
        return None
    if out is not None:
        fp = data.get("fp")
        out["fp"] = (tuple(fp) if isinstance(fp, list) and len(fp) == 2
                     and all(isinstance(x, str) for x in fp) else None)
        out["hash"] = hash_name_of(data)
    return hashes


def manifest_head(dfs, mpath):
    """Los datos de un manifiesto sin sus huellas (que van al final y en un
    archivo de TB son varios MB)."""
    with dfs.open(mpath, "rb") as f:
        raw = f.read(64 * 1024)
    return json.loads(raw.split(b', "hashes": [')[0].decode("utf-8") + "}")


def manifest_save(dfs, mpath, rel, st, bs, hashes, fp=None, hname=None):
    dfs.makedirs(dfs.dirname(mpath))
    tmp = mpath + ".tmp"
    with dfs.open(tmp, "wb") as f:
        f.write(json.dumps({"v": 1, "rel": rel.replace("\\", "/"),
                            "size": st.st_size,
                            "mtime_ns": st.st_mtime_ns,
                            "block_size": bs,
                            "hash": hname or BLOCK_HASH_NAME,
                            # huella del primer y ultimo MB: comprobar
                            # que el destino sigue siendo este cuesta
                            # leer 2 MB (y no 2 bloques enteros)
                            "fp": list(fp) if fp else None,
                            "hashes": hashes}).encode("utf-8"))
        # sin fsync: si un corte de luz lo deja a medias, al cargarlo no
        # cuadra (JSON, tamano, fecha, bloques de prueba) y se ignora;
        # un fsync por archivo cuesta un viaje mas al NAS
    dfs.replace(tmp, mpath)
    with _MANIFEST_LOCK:
        seen = _MANIFEST_SEEN.get((id(dfs), dfs.key(dfs.dirname(mpath))))
        if seen is not None:
            seen.add(dfs.basename(mpath))


_MANIFEST_SEEN = {}
_MANIFEST_LOCK = threading.Lock()


def prune_manifests(dfs, dst_root, rels):
    """Borra las huellas de bloques que ya no sirven: la de un archivo que no
    esta en el destino (borrado a mano, p. ej.) y los .tmp de una ejecucion
    que murio a medias. rels: los archivos del origen y del escaneo del
    destino; solo se lee una huella si su nombre no es de ninguno de ellos, y
    se borra solo si su archivo de verdad no existe (carpetas excluidas,
    nombres con otras mayusculas...). Devuelve cuantas se borraron."""
    folder = dfs.join(dst_root, MANIFEST_DIR, "blocks")
    try:
        names = dfs.listdir(folder)
    except (OSError, RemoteError):
        return 0
    known = {dfs.basename(manifest_path(dfs, dst_root, r)) for r in rels}
    removed = 0
    for name in names:
        if name in known or not name.endswith((".json", ".json.tmp")):
            continue
        path = dfs.join(folder, name)
        try:
            if name.endswith(".json"):
                with dfs.open(path, "rb") as f:
                    rel = json.loads(f.read().decode("utf-8")).get("rel")
                if not isinstance(rel, str) or not rel.strip("/") or is_there(
                        dfs, dfs.join(dst_root, *rel.strip("/").split("/")), True):
                    continue
            dfs.remove(path)
            removed += 1
        except (OSError, RemoteError, ValueError, UnicodeDecodeError, AttributeError):
            pass
    if removed:
        with _MANIFEST_LOCK:
            _MANIFEST_SEEN.pop((id(dfs), dfs.key(folder)), None)
        with contextlib.suppress(OSError, RemoteError):
            if not dfs.listdir(folder):
                dfs.rmdir(folder)
                dfs.rmdir(dfs.dirname(folder))   # .copyresume, si quedo vacia
    return removed


def manifest_drop(dfs, mpath):
    """Borra la huella de bloques de un archivo, si la hay. La carpeta de
    huellas se lista UNA vez (en red, intentar borrar lo que no existe es un
    viaje de ida y vuelta por archivo)."""
    if not mpath:
        return
    names, name = _manifest_names(dfs, dfs.dirname(mpath)), dfs.basename(mpath)
    if name not in names:
        return
    try:
        dfs.remove(mpath)
    except (OSError, RemoteError):
        pass
    with _MANIFEST_LOCK:
        names.discard(name)


def manifest_drop_of(dfs, dst_root, rel):
    """manifest_drop de la huella de rel, sin calcular su nombre si la
    carpeta de huellas esta vacia o no existe (lo normal sin --sync)."""
    if _manifest_names(dfs, dfs.join(dst_root, MANIFEST_DIR, "blocks")):
        manifest_drop(dfs, manifest_path(dfs, dst_root, rel))


def _manifest_names(dfs, folder):
    """Los nombres de la carpeta de huellas, listada una vez por ejecucion."""
    key = (id(dfs), dfs.key(folder))
    with _MANIFEST_LOCK:
        names = _MANIFEST_SEEN.get(key)
    if names is None:
        try:
            names = set(through_cuts(lambda: dfs.listdir(folder) if is_there(
                dfs, folder, True) else (), "leyendo las huellas"))
        except (OSError, RemoteError):
            names = set()
        with _MANIFEST_LOCK:
            names = _MANIFEST_SEEN.setdefault(key, names)
    return names


# ---------------------------------------------------------------- copia

def copy_file(src, dst, rel, args, sfs=None, dfs=None, manifest=None,
              delta=None, pcount=None, gate=None, on_tail=None, tick=None,
              fresh=False, new=False):
    """Copia un archivo por bloques (en paralelo) con diario y reanudacion.

    sfs/dfs: sistemas de archivos de origen y destino (local, SMB o SFTP).
    manifest: ruta (en dfs) de las huellas de bloques de este archivo.
    delta: None = segun --delta; True/False lo fuerza (plan automatico).
    pcount: {"n": bytes ya contados en el progreso global} (lo usa quien
    llama para descontarlos si reintenta o falla).
    gate: semaforo compartido con otros archivos grandes (bloques a la vez
    entre todos); on_tail: se llama cuando ya ha empezado el ultimo bloque
    pendiente (quien llama puede ir preparando el archivo siguiente).
    tick: indicador de este archivo en la linea de estado (si no, se crea).
    fresh: el escaneo del destino ya vio que no hay parcial, diario ni restos
    de este archivo (no se pregunta ni se intenta borrar nada: en red cada
    intento es un viaje de ida y vuelta).
    new: el escaneo del destino ya vio que este archivo no existe alli.
    Devuelve {"written": bytes escritos, "reused": bytes no reescritos}."""
    sfs = sfs or LOCAL
    dfs = dfs or LOCAL
    own_tick = tick is None
    if own_tick:
        tick = Ticker(label=rel)
    try:
        return _copy_file(src, dst, rel, args, sfs, dfs, manifest, delta,
                          pcount, gate, on_tail, tick, fresh, new)
    finally:
        if own_tick:
            tick.end()


def _copy_file(src, dst, rel, args, sfs, dfs, manifest, delta, pcount, gate,
               on_tail, tick, fresh=False, new=False):
    if pcount is None:
        pcount = {"n": 0}

    def gp(n, present=False):
        PROGRESS.add(n, present)
        pcount["n"] += n

    def note(msg):
        log(f"  {rel}: {msg}")
    try:
        st = sfs.stat(src)
    except FileNotFoundError:
        if _source_really_gone(sfs, src):
            raise SourceGone() from None
        raise
    size, mtime_ns = st.st_size, st.st_mtime_ns
    bs = args.block_mb * 1024 * 1024
    if not fresh and size > 1 << 20:
        bs = journal_bs(dst, bs, dfs)
    nblocks = (size + bs - 1) // bs
    # Archivo pequeno NUEVO (el escaneo dice que no existe): se escribe con su
    # nombre, sin .cpypart ni renombrado, como la copia del propio sistema
    # (renombrar costaba mas que escribirlo: medido, 2,5-5 ms por archivo en
    # disco local con el antivirus; en red, un viaje de ida y vuelta). Si la
    # copia falla o se para, se borra; si ni eso se puede, queda con la fecha
    # de ahora (no la del origen) y la siguiente ejecucion lo recopia.
    # Sustituir un archivo que ya existe va siempre por .cpypart y renombrado
    # atomico: el anterior nunca se pierde. Por eso se crea en EXCLUSIVA: si
    # ya hay algo con ese nombre que el escaneo no vio, se sigue por el camino
    # seguro. Con --update no: uno a medias con la fecha de ahora pareceria
    # mas nuevo que el origen.
    in_place = (new and fresh and nblocks <= 1
                and not getattr(args, "update", False)
                and not isinstance(dfs, StreamFS))     # (sin creacion exclusiva)
    part = dst if in_place else dst + PART
    use_state = nblocks > 1          # un solo bloque: no hace falta diario
    if delta is None:
        delta = bool(getattr(args, "delta", False))
    if nblocks <= 1:
        delta = False                # un bloque: copiarlo cuesta lo mismo y
        #                              el destino anterior sigue intacto
        if _native_small_ok(sfs, dfs, args):
            if _native_small(src, dst, in_place, size, mtime_ns, sfs, dfs):
                # lo mismo que al final del motor: restos de otras versiones
                # (solo si el escaneo no dijo ya que no los hay) y su huella
                if not fresh:
                    for suffix in (STATE,) + LEGACY:
                        remove_quiet(dst + suffix, dfs)
                if manifest:
                    manifest_drop(dfs, manifest)
                gp(size)
                return {"written": size, "reused": 0}
            in_place, part = False, dst + PART   # ya habia uno: camino seguro
    wchunk = getattr(dfs, "WRITE_CHUNK", WRITE_CHUNK)
    src_net = bool(getattr(sfs, "remote", False))
    # Menos viajes al destino (en una VPN cada uno cuesta): cada hilo deja
    # abiertos sus archivos mientras dura la copia, el diario se anota por
    # grupos y, en recursos de red de Windows, se escribe sin la cache
    keep_src = getattr(sfs, "KEEP_OPEN", True)
    keep_dst = getattr(dfs, "KEEP_OPEN", True)
    # origen del sistema (discos, UNC, montajes): cada bloque se lee dentro de
    # un bufer reutilizable y se escribe desde el, sea cual sea el destino (un
    # bytes nuevo por MB y despues juntarlos en el bloque gastaba mucha CPU:
    # memoria nueva en cada bloque de cada hilo)
    pooled = keep_src and type(sfs) is LocalFS
    # y, en Windows, los archivos grandes (de disco local o de una ruta UNC) se
    # leen sin la cache, con varias peticiones en camino a la vez. Medido con
    # 1 GB desde una ruta UNC (mediana de 4): con la cache, 11,5 s; sin ella,
    # 7,4 s (la consola de Windows sin cache, 6,7 s)
    direct_src = (pooled and os.name == "nt" and DIRECT_IO != "off"
                  and (nblocks > 1 or DIRECT_IO == "force"))
    use_direct = _direct_wanted(dfs, part, big=nblocks > 1)
    try:
        dst_net = bool(getattr(dfs, "remote", False) or dfs.is_network(part))
    except OSError:
        dst_net = False
    dchunk = DIRECT_CHUNK if dst_net else DIRECT_WCHUNK_LOCAL
    # Disco local (y, en Windows, rutas UNC): los bloques se escriben EN
    # ORDEN (sin la cache de Windows, con varias peticiones en camino a la vez
    # dentro de cada bloque). Si uno se adelanta mas alla de lo ya
    # escrito, NTFS (el de este equipo o el del servidor) rellena antes con
    # ceros el hueco y luego se vuelve a escribir encima: el disco escribiria
    # parte del archivo dos veces (medido: 1 GB desordenado, 1,45 GB
    # escritos). Hacia una ruta UNC, en orden iba de 10,8 s a 9,0 s. En Linux
    # (WSL1), 1 GB de 7,2 s a 4,8 s. En un montaje CIFS/NFS, no: alli varias
    # escrituras a la vez no esperan cada una su viaje de ida y vuelta.
    ordered = type(dfs) is LocalFS and (os.name == "nt" or not dst_net)
    turn = {"order": [], "pos": 0, "fin": set()}
    # y si el origen es del mismo tipo, tambien se lee en orden, un bloque
    # detras de otro: un flujo de lectura y otro de escritura a la vez
    # (varios hilos leyendo bloques distintos hacian saltar al
    # disco y el primer bloque tardaba en llegar)
    rordered = ordered and pooled and (os.name == "nt" or not is_network_path(src))
    rturn = {"pos": 0, "fin": set()}
    # (ordered) y la plaza en el semaforo compartido (gate) tambien se coge en
    # orden: si la cogieran antes bloques posteriores, que luego esperan su
    # turno, el mas atrasado podria quedarse sin plaza y nadie avanzaria
    gturn = {"pos": 0, "fin": set()}
    tcond = threading.Condition()
    stop = threading.Event()
    lock = threading.Lock()          # protege done, prog y stats
    slock = threading.Lock()         # serializa las escrituras del diario
    prog = {"bytes": 0}
    stats = {"written": 0, "reused": 0}
    cmp = {"ema": 1.0, "n": 0, "skip": False, "said": False, "read": False,
           # lectura del destino al comparar frente a escritura (por hilo)
           "rn": 0, "rbytes": 0, "rtime": 0.0, "wn": 0, "wbytes": 0, "wtime": 0.0,
           "decided": False, "noread": False}
    base = {"hashes": None}          # manifiesto del destino anterior
    # algoritmo de huella de ESTE archivo: el de esta ejecucion, o el del
    # diario (al reanudar) o el del manifiesto (delta) con el que se compara.
    # None: sin huellas. Solo se calculan si se van a usar: para comparar
    # (delta), para guardarlas (manifiesto, con --sync/--delta) o para
    # --verify-final. Si no, al reanudar los ultimos bloques del destino se
    # comparan con los mismos bytes del origen (BLAKE3 eran ~0,4 s de CPU
    # por GB; blake2b, ~1,6 s)
    hsel = {"name": BLOCK_HASH_NAME if nblocks > 1 and (
        delta or manifest or args.verify_final) else None}

    def bhash(data):
        return BLOCK_HASHES[hsel["name"]](data)

    def gone(e):
        """FileNotFoundError del origen: SourceGone solo si de verdad ya no
        existe (su carpeta se ve y el archivo no). Un corte de red/USB
        (WinError 53/67, montaje caido) se reintenta: no se tira el trabajo."""
        if _source_really_gone(sfs, src):
            return SourceGone()
        return e

    def src_fingerprints():
        try:
            return file_fingerprints(src, size, sfs)
        except FileNotFoundError as e:
            raise gone(e) from None

    tick.weight = size
    tick("preparando: leyendo la huella del origen")
    fp = retry_io(src_fingerprints, stop, "leyendo huella del origen") \
        if use_state else None

    def blen(i):
        return min(bs, size - i * bs)

    def check_source():
        try:
            with SIDES.timed("src"):
                s = sfs.stat(src)
        except FileNotFoundError as e:
            raise gone(e) from None
        if s.st_size != size or s.st_mtime_ns != mtime_ns:
            raise SourceChanged()

    # ---- archivos abiertos de cada hilo (se cierran al terminar la tanda)
    tls = threading.local()
    opened = []
    olock = threading.Lock()
    hgen = {"n": 0}
    first_dst = {}       # sin KEEP_OPEN: la apertura que creo el archivo pequeno

    def handle(kind):
        """Archivo abierto de este hilo: 'src' (origen), 'srcd' (origen sin
        cache), 'dst' (parcial, 'r+b': nunca lo crea; si el destino
        desaparecio da error y se reintenta), 'dstr' (parcial para leer) o
        'direct' (escritura sin cache)."""
        got = getattr(tls, kind, None)
        if got is not None and got[0] == hgen["n"]:
            return got[1]
        if kind == "src":
            h = sfs.open(src, "rb")
        elif kind == "srcd":
            h = _DirectReader(src, DIRECT_CHUNK_LOCAL, DIRECT_DEPTH)
        elif kind == "dst":
            h = dfs.open(part, "r+b")
        elif kind == "dstr":
            h = dfs.open(part, "rb")
        else:
            h = _DirectWriter(part, dchunk, DIRECT_DEPTH_NET if dst_net else DIRECT_WDEPTH)
        setattr(tls, kind, (hgen["n"], h))
        with olock:
            opened.append(h)
        return h

    def drop(kind):
        got = getattr(tls, kind, None)
        setattr(tls, kind, None)
        if got is not None:
            with contextlib.suppress(Exception):
                got[1].close()

    def close_handles():
        with olock:
            hs = opened[:]
            opened.clear()
            hgen["n"] += 1
        for h in hs:
            with contextlib.suppress(Exception):
                h.close()

    def read_src(off, n):
        with SIDES.timed("src", n):
            return _read_src(off, n)

    def _read_src_direct(off, n):
        """El bloque, leido sin la cache; None si el origen no lo admite
        (desde entonces, con la cache)."""
        buf = _buf_take(bs)
        try:
            mv = memoryview(buf)
            got = handle("srcd").readinto_at(off, mv, n, stop)
        except OSError as e:
            drop("srcd")
            _buf_give(buf)
            if not _direct_unsupported(e):
                raise
            _DIRECT_READ_BROKEN.set()
            return None
        except BaseException:
            drop("srcd")
            _buf_give(buf)
            raise
        if got != n:                            # el origen es mas corto
            _buf_give(buf)
            raise SourceChanged()
        return mv[:n]

    def _read_src(off, n):
        buf = None
        try:
            data = None
            if direct_src and not _DIRECT_READ_BROKEN.is_set():
                data = _read_src_direct(off, n)
            if data is not None:
                pass
            elif keep_src:
                f = handle("src")
                try:
                    f.seek(off)
                    if pooled:
                        buf = _buf_take(bs)
                        mv = memoryview(buf)
                        data = mv[:readinto_stoppable(f, mv[:n], stop)]
                    else:
                        data = read_exact_stoppable(f, n, stop)
                except BaseException:
                    drop("src")
                    if buf is not None:
                        _buf_give(buf)
                    raise
            else:
                with sfs.open(src, "rb") as f:
                    f.seek(off)
                    data = read_exact_stoppable(f, n, stop)
        except FileNotFoundError as e:
            raise gone(e) from None
        if len(data) != n:
            if buf is not None:
                _buf_give(buf)
            raise SourceChanged()
        if src_net:
            throttle(len(data))
        return data

    def write_dst(off, data):
        with SIDES.timed("dst", len(data)):
            _write_dst(off, data)

    def _write_dst(off, data):
        """Escribe el bloque (sin forzarlo a disco: eso lo hace commit()
        para varios bloques a la vez, antes de anotarlos en el diario)."""
        wrote = 0
        mv = memoryview(data)

        def count(n):
            nonlocal wrote
            wrote += n
            throttle(n)
            with lock:
                prog["bytes"] += n
                gp(n)
        try:
            n_dir = 0
            if use_direct and not _DIRECT_BROKEN.is_set() and off % DIRECT_ALIGN == 0:
                n_dir = len(mv) - len(mv) % DIRECT_ALIGN
            if n_dir:
                try:
                    # (al parar, bloque a medias: se recopia al seguir)
                    handle("direct").write_at(off, data, 0, n_dir, stop, count)
                except OSError as e:
                    drop("direct")
                    if not _direct_unsupported(e):
                        raise
                    # este destino no la admite: con la cache de Windows desde ahora
                    if not _DIRECT_BROKEN.is_set():
                        _DIRECT_BROKEN.set()
                        note("aviso: el destino no admite escritura directa; se "
                             "escribe con la cache de Windows")
                    with lock:
                        prog["bytes"] -= wrote
                        gp(-wrote)
                    wrote = n_dir = 0
            if n_dir < len(mv):
                if keep_dst:
                    d = handle("dst")
                else:
                    d = first_dst.pop("h", None) or dfs.open(part, "r+b")
                try:
                    d.seek(off + n_dir)
                    for k in range(n_dir, len(mv), wchunk):
                        if STOP.is_set() or stop.is_set():
                            raise Interrupted()
                        chunk = mv[k:k + wchunk]
                        d.write(chunk)
                        count(len(chunk))
                    d.flush()
                except BaseException:
                    if keep_dst:
                        drop("dst")
                    raise
                finally:
                    if not keep_dst:
                        d.close()
        except BaseException:
            with lock:
                prog["bytes"] -= wrote
                gp(-wrote)
            raise

    # ---- diario por grupos: los bloques escritos se fuerzan a disco juntos y
    # despues se anotan (si se corta antes, esos pocos se vuelven a copiar)
    commit_q = []
    commit_at = {"t": time.time(), "every": None if dfs is LOCAL else COMMIT_MIN}
    clock = threading.Lock()
    cuts = {"n": 0}                 # fallos de red al escribir en el destino

    def ncuts():
        return cuts["n"] + getattr(dfs, "drops", 0)

    def dst_io(fn):
        try:
            return fn()
        except (OSError, RemoteError) as e:
            if dst_net and is_transient_io_error(e):
                with lock:
                    cuts["n"] += 1
            raise

    def drop_unsure():
        """Tras un corte, lo escrito antes de forzarlo a disco puede no estar
        (si lo que paso es que el NAS se reinicio, se perdio de su memoria):
        esos bloques se vuelven a copiar. Con 'lock' cogido."""
        now = ncuts()
        bad = [x for x in commit_q if x[2] and x[2][0] != now]
        if bad and hasattr(dfs, "up_since"):
            t = dfs.up_since()
            bad = [x for x in bad if x[2][1] < t]
        for x in bad:
            commit_q.remove(x)
            if done.pop(x[0], None) is not None:
                prog["bytes"] -= blen(x[0])
                gp(-blen(x[0]))

    def flush_part():
        t0 = time.perf_counter()
        with SIDES.timed("dst"), dfs.open(part, "r+b") as d:
            dfs.sync(d)
        cost = (time.perf_counter() - t0) * (50 if dfs is LOCAL else 10)
        commit_at["every"] = min(COMMIT_SEC, max(COMMIT_MIN, cost))

    def commit(force=False, final=False):
        """final: ultimo intento al parar (Ctrl+C): sin reintentos. Si otro
        hilo ya esta anotando, este no espera (sigue copiando)."""
        if not clock.acquire(blocking=force):
            return
        try:
            with lock:
                if not commit_q:
                    return
                past = time.time() - commit_at["t"]
                # la primera vez, en local: ya a los 5 s si la copia va a menos
                # de 50 MB/s (al disco le sobra tiempo)
                every = commit_at["every"] or (
                    COMMIT_MIN if len(commit_q) * bs < past * 50e6 else COMMIT_SEC)
                if not (force or len(commit_q) >= COMMIT_BLOCKS or past >= every):
                    return
                items = list(commit_q)
            if use_state:
                try:
                    if final:
                        flush_part()
                    else:
                        retry_io(lambda: dst_io(flush_part), stop, "guardando en disco")
                    with lock:
                        drop_unsure()
                        items = [x for x in items if x in commit_q]
                        # completo: el diario se borra enseguida (los datos
                        # si se fuerzan; a el no hace falta)
                        sync = len(done) < nblocks
                    text = "".join(journal_line(i, h) for i, h, _cut in items)
                    if final:
                        journal(text)
                    else:
                        retry_io(lambda: journal(text, sync), stop, "guardando estado")
                except (OSError, RemoteError):
                    if final:
                        return                  # se vuelven a copiar al seguir
                    raise
            with lock:
                del commit_q[:len(items)]
                commit_at["t"] = time.time()
        finally:
            clock.release()

    def read_dst(i):
        with dfs.open(part, "rb") as d:
            d.seek(i * bs)
            data = read_exact_stoppable(d, blen(i), stop)
        throttle(len(data))
        return data

    def journal(text, sync=True):
        if use_state:
            with slock, SIDES.timed("dst"):
                state_append(dst, text, dfs, sync)

    def same_as_base(i, off, n, h, data):
        """True si el bloque i del destino anterior ya es igual al origen
        (data: el bloque leido del origen; h: su huella)."""
        hashes = base["hashes"]
        if hashes is not None:
            return i < len(hashes) and hashes[i] == h
        with lock:
            # leer el destino no compensa (ver gain_check): se escribe sin mirar
            if cmp["noread"]:
                return False
            # Delta adaptativo: si casi todos los bloques comparados difieren,
            # deja de leer el destino (solo sondea 1 de cada 16).
            if cmp["skip"] and i % 16:
                return False
            # para saber si comparar compensa hace falta saber lo que cuesta
            # escribir: si todo lo comparado era igual, un par de bloques se
            # escriben sin comparar (escribir siempre es correcto)
            if not cmp["decided"] and cmp["rn"] >= 4 and cmp["wn"] < 2:
                return False

        def compare_part_block():
            """(igual, bytes leidos). Primero solo los primeros 64 KB: si ya
            difieren, el bloque es distinto sin leer sus 16 MB del destino."""
            d = handle("dstr") if keep_dst else dfs.open(part, "rb")
            try:
                d.seek(off)
                k = min(n, DELTA_PEEK)
                head = read_exact(d, k)
                if len(head) != k or head != data[:k]:
                    return False, len(head)
                rest = read_exact_stoppable(d, n - k, stop) if n > k else b""
            except BaseException:
                if keep_dst:
                    drop("dstr")
                raise
            finally:
                if not keep_dst:
                    d.close()
            got = k + len(rest)
            return got == n and rest == data[k:], got
        t_cmp = time.perf_counter()
        with SIDES.timed("dst"):
            same, nread = retry_io(compare_part_block, stop, "leyendo destino")
        t_cmp = time.perf_counter() - t_cmp
        if nread:
            throttle(nread)
            cmp["read"] = True
        with lock:
            if nread >= n // 2:              # se leyo el bloque (no solo 64 KB)
                cmp["rn"] += 1
                cmp["rbytes"] += nread
                cmp["rtime"] += t_cmp
            cmp["n"] += 1
            cmp["ema"] = 0.8 * cmp["ema"] + 0.2 * (1.0 if same else 0.0)
            skip = cmp["n"] >= 8 and cmp["ema"] < 0.15
            if skip and not cmp["said"]:
                cmp["said"] = True
                note("delta: casi todos los bloques cambian; se deja de "
                    "releer el destino y se escriben directamente")
            cmp["skip"] = skip
        gain_check()
        return same

    def gain_check():
        """Delta sin huellas: comparar un bloque igual cuesta leerlo entero del
        destino, y uno distinto, leerlo Y escribirlo. Si leer no es claramente
        mas rapido que escribir (en una VPN suele costar lo mismo), comparar
        no ahorra tiempo: se escribe directamente lo que queda."""
        with lock:
            if cmp["decided"] or cmp["rn"] < 4 or cmp["wn"] < 2:
                return
            cmp["decided"] = True
            rr = cmp["rbytes"] / max(cmp["rtime"], 1e-6)
            wr = cmp["wbytes"] / max(cmp["wtime"], 1e-6)
            if rr >= wr * DELTA_READ_GAIN:
                return
            cmp["noread"] = True
        note(f"delta: leer el destino ({human(rr)}/s) no es mas rapido que "
             f"escribir en el ({human(wr)}/s); se escriben los bloques "
             f"directamente, sin comparar (las huellas se guardan al terminar)")

    started = {"n": 0, "of": 0}
    created = {"v": False}               # parcial creado vacio en esta pasada

    def do_block(i):
        if stop.is_set() or STOP.is_set():
            return
        if gate is not None:
            # bloques a la vez ENTRE todos los archivos grandes en marcha
            try:
                if ordered:
                    wait_in(gturn, i)
                while not gate.acquire(timeout=0.2):
                    if stop.is_set() or STOP.is_set():
                        return
            finally:
                if ordered:
                    pass_in(gturn, i)
        try:
            if on_tail is not None:
                with lock:
                    started["n"] += 1
                    last = started["n"] >= started["of"]
                if last:
                    on_tail()           # ya no quedan bloques por empezar
            block(i)
        finally:
            if gate is not None:
                gate.release()

    # (recien consultado al empezar: el primer bloque no lo vuelve a mirar)
    srcchk = {"t": time.time()}

    def wait_in(t, i):
        """Espera a que los bloques anteriores a i hayan pasado por el turno t
        (turn: escritos; rturn: leidos; gturn: con plaza en el semaforo)."""
        with tcond:
            while True:
                o, p = turn["order"], t["pos"]
                if p >= len(o) or o[p] >= i:
                    return
                if stop.is_set() or STOP.is_set():
                    raise Interrupted()
                tcond.wait(0.5)

    def pass_in(t, i):
        """El bloque i ya paso por el turno t (o ya no lo necesita: fallido,
        igual que el destino... el orden es solo por velocidad)."""
        with tcond:
            if i in t["fin"]:
                return
            t["fin"].add(i)
            o = turn["order"]
            while t["pos"] < len(o) and o[t["pos"]] in t["fin"]:
                t["pos"] += 1
            tcond.notify_all()

    def block(i):
        try:
            _block(i)
        finally:
            if rordered:
                pass_in(rturn, i)
            if ordered:
                pass_in(turn, i)

    def _block(i):
        # el origen se comprueba cada pocos segundos (y siempre al final,
        # antes de dar el archivo por bueno), no en cada bloque
        if time.time() - srcchk["t"] >= SRC_CHECK_SEC:
            retry_io(check_source, stop, "comprobando origen")
            srcchk["t"] = time.time()
        off, n = i * bs, blen(i)
        if rordered:
            wait_in(rturn, i)
        try:
            data = retry_io(lambda: read_src(off, n), stop, "leyendo origen")
        finally:
            if rordered:
                pass_in(rturn, i)
        try:
            _use_block(i, off, n, data)
        finally:
            if isinstance(data, memoryview) and isinstance(data.obj, mmap.mmap):
                _buf_give(data.obj)          # el bufer vuelve a la reserva

    def _use_block(i, off, n, data):
        # La huella hace falta ANTES de escribir solo en --delta (para saber
        # si el bloque cambio). Si no, se calcula DESPUES de escribirlo y de
        # pasar el turno: asi el bloque siguiente se escribe mientras tanto y
        # el disco no espera a la CPU (con la CPU ocupada por otros programas,
        # calcularla antes dejaba 1 GB en 22,6 s; sin huellas, 14,5 s)
        h = bhash(data) if delta else None
        if delta and same_as_base(i, off, n, h, data):
            # Bloque identico: no se toca, solo se anota en el diario.
            with lock:
                done[i] = h
                prog["bytes"] += n
                stats["reused"] += n
                gp(n)
                commit_q.append((i, h, None))    # (no se ha escrito nada)
            commit()
            return
        if ordered:
            wait_in(turn, i)
        t_w = time.perf_counter()
        cut = None

        def write():
            nonlocal cut
            cut = ncuts(), time.monotonic()
            dst_io(lambda: write_dst(off, data))
        retry_io(write, stop, "escribiendo destino")
        t_w = time.perf_counter() - t_w
        if ordered:
            pass_in(turn, i)
        if h is None:
            h = bhash(data) if hsel["name"] else NO_HASH
        with lock:
            done[i] = h
            stats["written"] += n
            commit_q.append((i, h, cut))
            cmp["wn"] += 1
            cmp["wbytes"] += n
            cmp["wtime"] += t_w
        if delta:
            gain_check()
        commit()

    def read_src_block(i):
        try:
            with sfs.open(src, "rb") as f:
                f.seek(i * bs)
                data = read_exact_stoppable(f, blen(i), stop)
        except FileNotFoundError as e:
            raise gone(e) from None
        if len(data) != blen(i):
            raise SourceChanged()
        if src_net:
            throttle(len(data))
        return data

    def verify(idxs):
        """Relee del destino esos bloques y devuelve los que no coinciden con
        su huella o, si no la tienen, con los mismos bytes del origen."""
        def chk(i):
            data = retry_io(lambda: read_dst(i), stop, "verificando destino")
            if done[i] == NO_HASH:
                return i, data != retry_io(lambda: read_src_block(i), stop,
                                           "leyendo origen")
            return i, bhash(data) != done[i]
        bad = []
        what = f"verificando {len(idxs)} bloques ya copiados (releyendo el destino)"
        tick(f"{what}: 0/{len(idxs)}")
        with _Pool(max_workers=args.threads) as ex:
            for k, (i, is_bad) in enumerate(ex.map(chk, idxs), 1):
                if is_bad:
                    bad.append(i)
                tick(f"{what}: {k}/{len(idxs)}")
        return bad

    def invalidate(bad):
        if bad and base["hashes"] is not None:
            with lock:
                base["hashes"] = None
            manifest_drop(dfs, manifest)
        with lock:
            commit_q[:] = [x for x in commit_q if x[0] not in bad]
        for i in bad:
            retry_io(lambda i=i: journal(journal_invalidate(i)), stop,
                     "guardando estado")
            if done.pop(i, None) is not None:
                gp(-blen(i))

    def run_pending():
        pending = [i for i in range(nblocks) if i not in done]
        if not pending:
            return
        with tcond:
            turn["order"], turn["pos"], turn["fin"] = pending, 0, set()
            for t in (rturn, gturn):
                t["pos"], t["fin"] = 0, set()
        base_bytes = sum(blen(i) for i in done)
        prog["bytes"] = 0
        started["n"], started["of"] = 0, len(pending)
        tick(f"{100.0 * base_bytes / max(size, 1):.1f}% de {human(size)}, empezando...")
        if nblocks <= 1:
            # Un solo bloque (archivo pequeno): en este mismo hilo, sin crear
            # hilos para el (en smb:// cada hilo nuevo era otra conexion)
            try:
                do_block(pending[0])
            finally:
                close_handles()
            commit(force=True, final=STOP.is_set())
            return
        samples = deque([(time.time(), 0)])
        ex = _Pool(max_workers=args.threads)
        futures = {ex.submit(do_block, i) for i in pending}
        all_futs = list(futures)
        try:
            while futures:
                finished, futures = wait(futures, timeout=1, return_when=FIRST_COMPLETED)
                for fut in finished:
                    fut.result()
                now = time.time()
                with lock:
                    copied = prog["bytes"]
                samples.append((now, copied))
                while len(samples) > 2 and now - samples[0][0] > 30:
                    samples.popleft()
                t0, b0 = samples[0]
                # un bloque reintentado resta lo que llevaba: nunca negativo
                speed = max(0.0, (copied - b0) / (now - t0)) if now > t0 else 0.0
                remaining = max(0, size - base_bytes - copied)
                eta = f", quedan {human_time(remaining / speed)}" if speed > 1024 else ""
                # delta sin huellas: cada bloque se compara leyendolo del
                # destino antes de contar (en una red lenta tarda en moverse)
                with lock:
                    comparing = (delta and base["hashes"] is None and not cmp["noread"]
                                 and not cmp["skip"] and cmp["read"])
                what = "comparando con el destino, " if comparing else ""
                tick(f"{what}{100.0 * (base_bytes + copied) / max(size, 1):.1f}% de "
                     f"{human(size)}", f", {speed / 1048576:.1f} MB/s", eta)
            tick(f"100.0% de {human(size)}")
        except BaseException as e:
            stop.set()
            for f in all_futs:
                f.cancel()
            if isinstance(e, KeyboardInterrupt):
                # Ctrl+C: los bloques en curso paran en cuanto terminan su MB
                announce_stop()
                wait_stopped(all_futs, max_wait=60)
            else:
                # antes de que quien llama borre restos, que nadie siga escribiendo
                wait(all_futs)
            # los archivos abiertos se cierran con los hilos aun vivos: en
            # smb:// cada hilo tiene su conexion y al terminar el hilo se cierra
            close_handles()
            ex.shutdown(wait=not isinstance(e, KeyboardInterrupt), cancel_futures=True)
            if STOP.is_set():
                commit(force=True, final=True)   # Ctrl+C: no perder lo ya escrito
            raise
        close_handles()                          # (con los hilos aun vivos)
        ex.shutdown()
        # lo escrito que aun no estaba anotado: a disco y al diario (al parar
        # con Ctrl+C tambien, en un solo intento, para no perder lo copiado)
        commit(force=True, final=STOP.is_set())

    # ---- preparar: reanudar o empezar de cero
    # El archivo parcial NO se preasigna a su tamano final: en recursos SMB eso puede
    # tardar muchisimo. Los bloques se escriben en su posicion y el archivo crece.
    if use_state and not fresh:
        tick("preparando: leyendo su diario en el destino")
        done, why = state_load(dst, size, mtime_ns, bs, nblocks, fp=fp, fs=dfs)
    else:
        done, why = None, ("no hay archivo de estado" if use_state else "")
    if done is None:
        had_part = not fresh and is_there(dfs, part) is not None
        if use_state and (had_part or why != "no hay archivo de estado"):
            note(f"empezando desde cero: {why}")
        # En --delta, un .cpypart que quedo de una ejecucion anterior (y sin
        # destino publicado) ES la base: contiene el archivo anterior, a medio
        # actualizar. No se tira: se vuelve a comparar contra el origen.
        old_st = is_there(dfs, dst) if delta else None
        reuse_part = delta and had_part and old_st is None
        if not fresh:
            remove_leftovers(dst, dfs, keep_part=reuse_part)
        state_extra = {"delta": True} if delta else None
        why_not = _delta_unsafe(dfs, dst) if (delta and not reuse_part) else None
        if why_not:
            note(f"delta: {why_not}; se copia completo (el original no se toca)")
            delta = False
            state_extra = None
        if reuse_part:
            note("delta: se reutiliza el parcial anterior como base")
        elif old_st is not None and delta and statmod.S_ISREG(old_st.st_mode):
            # Reutilizar el archivo viejo como base: solo se reescribiran
            # los bloques distintos (renombrado atomico, sin copia extra).
            tick("preparando: comprobando las huellas de bloques del destino")
            try:
                mextra = {}
                hashes = manifest_load(dfs, manifest, old_st, bs, out=mextra)
                if hashes is not None and not _manifest_spot_check(
                        dfs, dst, hashes, bs, old_st.st_size, mextra.get("fp"),
                        hname=mextra.get("hash")):
                    hashes = None
                base["hashes"] = hashes
                if hashes is not None:
                    hsel["name"] = mextra["hash"]
                rename_sure(dfs, dst, part, old_st.st_size, old_st.st_mtime_ns, stop,
                            "preparando el archivo anterior")
                if hashes is not None:
                    state_extra["base"] = "manifest"
                    note("delta: huellas de bloques del destino validas; se "
                        "compara leyendo solo el origen")
                else:
                    note("delta: se reutiliza el destino existente; solo se "
                        "reescribiran los bloques distintos")
            except OSError as e:
                if is_transient_io_error(e):
                    raise                # un corte: se repite (no se copia entero)
                base["hashes"] = None
                delta = False
                state_extra = None
                note(f"aviso: no se pudo reutilizar el destino ({e}); "
                    f"se copia completo")
                check_space(dfs.dirname(dst), size, dfs)
                with dfs.open(part, "wb"):
                    pass
        else:
            # archivo NUEVO en el destino: con --sync no hay nada con que
            # comparar (si no, se leerian por la red trozos de lo que se va
            # escribiendo y diria "comparando" sin motivo)
            delta = False
            state_extra = None
            check_space(dfs.dirname(dst), size, dfs)
            if nblocks <= 1:
                # archivo pequeno: se escribe en la misma apertura que lo crea
                # (el bloque se copia en este mismo hilo; un viaje menos; en
                # SFTP, dos: la escritura se confirma al cerrar esa apertura)
                h = None
                if in_place:
                    try:
                        h = dfs.create_excl(part)
                    except FileExistsError:
                        # Ya hay algo con ese nombre que el escaneo no vio: en
                        # un sistema que no distingue mayusculas (macOS,
                        # exFAT, un montaje SMB) 'Foto.jpg' para 'foto.jpg',
                        # otra forma Unicode del mismo nombre, o lo acaban de
                        # crear. Nunca se escribe encima: parcial y renombrado.
                        in_place, part = False, dst + PART
                if h is None:
                    h = dfs.open(part, "wb")
                with olock:
                    opened.append(h)
                if keep_dst:
                    tls.dst = (hgen["n"], h)
                else:
                    first_dst["h"] = h
            else:
                with dfs.open(part, "wb"):
                    pass
            created["v"] = True
        if use_state:
            state_create(dst, size, mtime_ns, bs,
                         fp[0] if fp else None, fp[1] if fp else None,
                         fs=dfs, extra=dict(state_extra or {},
                                            hash=hsel["name"] or NO_HASH))
        done = {}
    else:
        hdr = state_header(dst, dfs) or {}
        # el del diario (state_load ya vio que esta aqui), o sin huellas
        hsel["name"] = hash_name_of(hdr) if hash_name_of(hdr) in BLOCK_HASHES else None
        if delta and not (hdr.get("delta") and hsel["name"]):
            # el parcial es de un archivo que era nuevo (o de una copia sin
            # huellas): no hay version anterior con la que comparar
            delta = False
        if delta and hdr.get("base") == "manifest":
            # La base sigue siendo el destino anterior descrito por su
            # manifiesto (el manifiesto solo se reescribe al terminar).
            try:
                md = json.loads((read_if_there(dfs, manifest) or b"{}").decode("utf-8"))
                mh = md.get("hashes")
                if isinstance(mh, list) and hash_name_of(md) == hsel["name"]:
                    base["hashes"] = mh
            except (ValueError, UnicodeDecodeError, TypeError, AttributeError):
                base["hashes"] = None
        psize = retry_io(lambda: dfs.getsize(part), stop, "leyendo destino")
        lost = [i for i in done if i * bs + blen(i) > psize]
        if lost:
            note(f"{len(lost)} bloques anotados no estan en el destino, se recopian")
            invalidate(lost)
        if done:
            note(f"reanudando: {len(done)} de {nblocks} bloques ya estaban copiados "
                 f"({human(sum(blen(i) for i in done))})")
        gp(sum(blen(i) for i in done), present=True)
        recent = list(done)
        idxs = recent if args.verify_all else (
            recent[-args.verify_tail:] if args.verify_tail else [])
        bad = verify(idxs) if idxs else []
        if bad:
            note(f"{len(bad)} bloques no coincidian, se recopian")
            invalidate(bad)

    src_sha = None

    def hash_check():
        """SHA-256 del origen y del .cpypart: A LA VEZ y cada lado con varios hilos."""
        nonlocal src_sha
        note("verificando SHA-256 (origen y destino en paralelo; puede tardar)...")
        res = sha256_both(src, sfs, part, dfs, size, bs, args.threads, stop,
                          lambda a, b: tick(f"comprobando SHA-256: origen {a:5.1f}%  "
                                            f"destino {b:5.1f}%"),
                          src_done=src_sha is not None)
        stop.clear()
        # el error real primero (el otro lado solo se cancelo por el)
        errs = [res[k] for k in ("src_err", "dst_err") if k in res]
        real = [e for e in errs if not isinstance(e, Cancelled)]
        if real:
            raise real[0]
        if errs:
            raise errs[0]
        if src_sha is None:
            src_sha = res["src"]
        retry_io(check_source, stop, "comprobando origen")
        if res["dst"] == src_sha:
            note(f"SHA-256 correcto: {src_sha}")
            return True
        note(f"! SHA-256 distinto (origen {src_sha[:16]}..., destino {res['dst'][:16]}...)")
        return False

    def fix_size():
        # un parcial creado vacio en esta pasada y escrito entero ya mide lo
        # que tiene que medir (preguntarlo es un viaje mas por archivo)
        if created["v"] and fresh:
            return
        if dfs.getsize(part) != size:
            dfs.truncate(part, size)

    try:
        # ---- copiar y verificar
        for _ in range(3):
            run_pending()
            while len(done) < nblocks and not STOP.is_set():
                run_pending()               # los que un corte dejo en duda
            if STOP.is_set():
                raise Interrupted()
            # El tamano se ajusta ANTES de verificar: si el destino anterior (delta)
            # era mas grande, la cola sobrante no debe contar en el SHA-256.
            retry_io(fix_size, stop, "ajustando tamano")
            if args.verify_final:
                note("verificando bloques en destino...")
                bad = verify(sorted(done))
                if bad:
                    note(f"{len(bad)} bloques no coinciden, se recopian")
                    invalidate(bad)
                    continue
            if args.verify_sha256:
                if hash_check():
                    break
                # localizar que bloques estan mal comparando con los hashes guardados
                bad = verify(sorted(done))
                if not bad:
                    raise RuntimeError(
                        "el SHA-256 no coincide pero ningun bloque difiere de lo leido "
                        "del origen; comprueba que el origen no cambie durante la copia")
                note(f"{len(bad)} bloques corruptos en destino, se recopian")
                invalidate(bad)
                continue
            break
        else:
            raise RuntimeError("la verificacion sigue fallando tras 3 intentos; revisa el destino")

        retry_io(check_source, stop, "comprobando origen")
        try:
            retry_io(lambda: dfs.utime(part, st.st_atime_ns, mtime_ns), stop,
                     "poniendo la fecha")
        except OSError as e:
            if is_transient_io_error(e):
                raise                # sin red: el parcial completo se conserva
            note(f"aviso: no se pudo fijar la fecha en destino ({e}); "
                f"la proxima ejecucion podria recopiar este archivo")
        tick("terminando: dejando el archivo en su sitio")
        if part != dst:
            rename_sure(dfs, part, dst, size, mtime_ns, stop, "publicando archivo")
    except BaseException:
        if in_place and created["v"]:
            # archivo nuevo escrito con su nombre: no se deja a medias
            close_handles()
            with contextlib.suppress(Exception):
                dfs.remove(dst)
        raise

    missing = not dst_net

    def wrap_up():
        nonlocal missing
        if manifest:
            if (nblocks > 1 and len(done) == nblocks and hsel["name"]
                    and NO_HASH not in done.values()):
                manifest_save(dfs, manifest, rel, dfs.stat(dst), bs,
                              [done[i] for i in range(nblocks)], fp=fp,
                              hname=hsel["name"])
            else:
                manifest_drop(dfs, manifest)
        # el diario (si lo hubo) se va; los nombres de versiones anteriores
        # solo si el escaneo no dijo ya que no existen
        for suffix in () if fresh else LEGACY if use_state else (STATE,) + LEGACY:
            with contextlib.suppress(FileNotFoundError):
                remove_free(dst + suffix, dfs)
        if use_state:
            try:
                if fresh:
                    dfs.remove(dst + STATE)
                else:
                    remove_free(dst + STATE, dfs)
            except FileNotFoundError:
                # sin red, Windows tambien dice "no existe": se confirma
                if not missing:
                    missing = True
                    raise
    try:
        retry_io(wrap_up, stop, "guardando las huellas")
    except (OSError, RemoteError) as e:          # el archivo ya esta en su sitio
        note(f"aviso: no se pudo borrar su diario o guardar sus huellas de bloques ({e}); "
             f"la proxima --sync releera el destino para comparar")
    return stats


def _source_really_gone(sfs, src):
    """True solo si la carpeta del origen es accesible y el archivo no esta
    (en red, mirado dos veces: sin conexion tambien parece que no esta, y
    darlo por desaparecido tira lo copiado a medias)."""
    try:
        for again in range(2 if sfs.is_network(src) else 1):
            if again and STOP.wait(1) or is_there(sfs, src) is not None:
                return False
        return True
    except (OSError, RemoteError):
        return False


def _delta_unsafe(dfs, dst):
    """Motivo para NO reutilizar el destino en --delta (o None): si es un
    enlace simbolico o tiene enlaces duros, escribir en el cambiaria
    tambien otros archivos (copias de rsnapshot/cp -al, etc.)."""
    if getattr(dfs, "remote", False):
        return None
    try:
        st = os.lstat(lp(dst))
    except OSError:
        return None
    if statmod.S_ISLNK(st.st_mode):
        return "el destino es un enlace simbolico"
    if st.st_nlink > 1:
        return f"el destino tiene {st.st_nlink} enlaces duros"
    return None


def _manifest_spot_check(dfs, path, hashes, bs, size, fp=None, hname=None):
    """Antes de fiarse del manifiesto, comprueba que el destino real sigue
    siendo ese archivo: con su huella guardada, leyendo su primer y ultimo
    MB; en manifiestos anteriores, su primer y su ultimo bloque."""
    if fp:
        return file_fingerprints(path, size, dfs) == tuple(fp)
    n = len(hashes)
    for i in sorted({0, n - 1}):
        want = min(bs, size - i * bs)
        with dfs.open(path, "rb") as f:
            f.seek(i * bs)
            data = read_exact(f, want)
        if len(data) != want or block_hasher(hname)(data) != hashes[i]:
            return False
    return True


def ask_replace(rel):
    """Pregunta antes de sustituir (--ask). Devuelve:
    'yes' sustituir este | 'no' omitir este | 'always' sustituir todos |
    'skip' no sustituir ninguno mas. Sin consola ni respuestas (EOF): 'skip'.
    / Ask before replacing (--ask). No console/answers (EOF): replace nothing."""
    # mientras se pregunta, la linea de estado no se pinta encima
    with _LOG_LOCK:
        UI.paused = True
        UI.clear()
    try:
        print(f"El destino existe y va a sustituirse: {rel}", flush=True)
        print("  [s]ustituir  [n]o (este)  [a]lways (sustituir siempre)  "
              "[t]odo (no sustituir ninguno mas) > ", end="", flush=True)
        try:
            ans = input().strip().lower()
        except EOFError:
            # sin consola ni respuestas: NO se sustituye nada mas (lo prudente)
            print()
            return "skip"
    finally:
        UI.paused = False
    if ans in ("n", "no"):
        return "no"
    if ans in ("t", "todo", "skip"):
        return "skip"
    if ans in ("a", "always", "siempre"):
        return "always"
    return "yes"


def name_collisions(rels, args):
    """True (y los muestra) si hay nombres que solo distinguen mayusculas y
    minusculas y no se uso --ignore-name-collisions. En Windows y en recursos
    SMB/NFS esos dos nombres son el MISMO archivo: sin avisar, uno taparia al
    otro. / Names differing only by case: on Windows/SMB they are the SAME
    file, one would overwrite the other."""
    if args.ignore_name_collisions:
        return False
    seen = {}
    dups = []
    for r in rels:
        # lower() (no casefold): NTFS/SMB comparan letra a letra, asi que
        # "Masse" y "Maße" son nombres DISTINTOS y pueden convivir.
        k = r.replace(os.sep, "/").lower()
        if k in seen and seen[k] != r:
            dups.append((seen[k], r))
        else:
            seen[k] = r
    if not dups:
        return False
    log("ERROR: nombres que solo distinguen mayusculas/minusculas "
        "(colisionan en Windows y SMB):")
    for a, b in dups[:20]:
        log(f"  - {a}  <->  {b}")
    if len(dups) > 20:
        log(f"  ... y {len(dups) - 20} mas")
    log("En esos destinos uno taparia al otro. Renombra los archivos en el "
        "origen o, si el destino distingue mayusculas (Linux), usa "
        "--ignore-name-collisions.")
    return True


# ------------------------------------- archivos en uso (VSS / snapshots APFS)
# Por defecto (--snapshot auto) un archivo BLOQUEADO por otro programa
# (Windows: error 32/33, p. ej. un correo abierto o el disco de una maquina
# virtual encendida) se copia automaticamente desde una instantanea VSS del
# volumen, creada una sola vez por ejecucion. Requiere ejecutar como
# administrador. --snapshot always lee TODO el origen desde la instantanea
# (imagen coherente de un instante); --snapshot never lo desactiva.
_SHADOWS = {}    # Windows: unidad -> (dispositivo, id de sombra)
_SNAP_LOCK = threading.Lock()
def _vss_registry_path():
    # (al usarse: tempfile.gettempdir() crea y borra un archivo de prueba, y
    # eso en cada arranque costaba tiempo con el antivirus)
    return os.path.join(tempfile.gettempdir(), "copyresume-vss.json")


def is_locked_error(e, path=None):
    """True si el error es 'archivo en uso / bloqueado por otro proceso'.
    open() de Python convierte el error 32 de Windows en un simple EACCES
    (sin winerror): en ese caso se le pregunta a Windows directamente."""
    if getattr(e, "winerror", None) in (32, 33):
        return True
    if os.name != "nt" or not path or not isinstance(e, PermissionError):
        return False
    return _win_open_error(path) in (32, 33)


def _win_open_error(path):
    """Codigo de error de Windows al abrir path para leer (0 = se puede)."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        h = k32.CreateFileW(lp(os.path.abspath(path)), 0x80000000, 0x7, None, 3,
                            0x80, None)
        if h in (None, wintypes.HANDLE(-1).value):
            return ctypes.get_last_error()
        k32.CloseHandle(h)
        return 0
    except (AttributeError, OSError, ValueError):
        return -1


def _is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _vss_registry(update=None):
    """Lista de instantaneas creadas por CopyResume (para borrar las que
    quedaron de una ejecucion que murio sin limpiar)."""
    try:
        with open(_vss_registry_path(), encoding="utf-8") as f:
            items = json.load(f)
        if not isinstance(items, list):
            items = []
    except (OSError, ValueError):
        items = []
    if update is not None:
        items = update(items)
        try:
            if items:
                with open(_vss_registry_path(), "w", encoding="utf-8") as f:
                    json.dump(items, f)
            else:                        # ninguna pendiente: no se deja el archivo
                os.remove(_vss_registry_path())
        except OSError:
            pass
    return items


def _vss_delete(sid):
    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "Get-CimInstance Win32_ShadowCopy | Where-Object { $_.ID -eq '%s' }"
             " | Remove-CimInstance" % sid.replace("'", "")],
            capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        pass


def _vss_cleanup_stale():
    """Borra instantaneas de ejecuciones anteriores que murieron (apagado,
    proceso matado) y que si no ocuparian espacio en el disco para siempre."""
    host = _hostname()
    stale = [it for it in _vss_registry()
             if isinstance(it, dict) and it.get("host") == host
             and _lock_owner_alive(it) is False]
    for it in stale:
        _vss_delete(str(it.get("id", "")))
    if stale:
        ids = {it.get("id") for it in stale}
        _vss_registry(lambda items: [x for x in items
                                     if not (isinstance(x, dict) and x.get("id") in ids)])
        log(f"  se borraron {len(stale)} instantaneas VSS que quedaron de "
            f"ejecuciones anteriores")


def _vss_create(src):
    """Windows: crea (una vez por unidad) una copia de sombra VSS del volumen
    de src y devuelve (dispositivo, id). Usa PowerShell/WMI (sin librerias
    externas). Requiere administrador. Se borra al terminar."""
    ap = unlp(os.path.abspath(unlp(src)))
    drive = os.path.splitdrive(ap)[0].upper()
    if not drive or drive.startswith("\\\\"):
        raise RuntimeError("VSS solo funciona con discos locales, no con "
                           "rutas de red")
    with _SNAP_LOCK:
        if drive in _SHADOWS:
            return _SHADOWS[drive]
        if not _is_admin():
            raise RuntimeError(
                "el archivo esta en uso y para copiarlo con una instantanea "
                "VSS hay que ejecutar CopyResume como administrador")
        if not _SHADOWS:
            _vss_cleanup_stale()
        log(f"  creando instantanea VSS de {drive}\\ (archivos en uso)...")
        script = (
            "$ErrorActionPreference='Stop';"
            "$r=([WmiClass]'Win32_ShadowCopy').Create('%s\\','ClientAccessible');"
            "if($r.ReturnValue -ne 0){exit $r.ReturnValue};"
            "$s=Get-CimInstance Win32_ShadowCopy | Where-Object { $_.ID -eq $r.ShadowID };"
            "Write-Output ($r.ShadowID + '|' + $s.DeviceObject)"
        ) % drive
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=600)
        out = (p.stdout or "").strip().splitlines()
        if p.returncode != 0 or not out or "|" not in out[-1]:
            raise RuntimeError(
                "VSS no pudo crear la instantanea: "
                + (p.stderr or p.stdout or f"codigo {p.returncode}").strip()[:300])
        sid, device = out[-1].split("|", 1)
        sid, device = sid.strip(), device.strip()
        _SHADOWS[drive] = (device, sid)
        me = {"id": sid, "host": _hostname(), "pid": os.getpid(),
              "proc_start": _my_start_time()}
        _vss_registry(lambda items: items + [me])
        if len(_SHADOWS) == 1:
            atexit.register(_vss_delete_all)
        return _SHADOWS[drive]


def _vss_delete_all():
    for _device, sid in list(_SHADOWS.values()):
        _vss_delete(sid)
    ids = {sid for _d, sid in _SHADOWS.values()}
    _vss_registry(lambda items: [x for x in items
                                 if not (isinstance(x, dict) and x.get("id") in ids)])
    _SHADOWS.clear()


_APFS = {}       # macOS: volumen -> punto de montaje de la instantanea


def _apfs_create(src):
    """macOS: crea una instantanea APFS local (tmutil), la monta de solo
    lectura (mount_apfs, requiere administrador) y devuelve la ruta de src
    dentro de ella. Se desmonta y se borra al terminar."""
    abs_src = os.path.abspath(src)
    vol = _mount_of(abs_src) or "/"
    rel = os.path.relpath(abs_src, vol)
    if vol == "/" and os.path.isdir("/System/Volumes/Data"):
        vol = "/System/Volumes/Data"   # los datos del usuario (firmlinks)
    with _SNAP_LOCK:
        if vol not in _APFS:
            r = subprocess.run(["tmutil", "localsnapshot"],
                               capture_output=True, text=True, timeout=300)
            m = re.search(r"(\d{4}-\d{2}-\d{2}-\d{6})", r.stdout or "")
            if r.returncode != 0 or not m:
                raise RuntimeError(
                    "tmutil no pudo crear la instantanea APFS (ejecuta como "
                    f"administrador): {(r.stderr or r.stdout).strip()[:300]}")
            date = m.group(1)
            mnt = tempfile.mkdtemp(prefix="copyresume-apfs-")
            name = f"com.apple.TimeMachine.{date}.local"
            r = subprocess.run(["mount_apfs", "-o", "nobrowse,rdonly", "-s",
                                name, vol, mnt],
                               capture_output=True, text=True, timeout=300)
            if r.returncode != 0:
                subprocess.run(["tmutil", "deletelocalsnapshots", date],
                               capture_output=True)
                raise RuntimeError(
                    f"no se pudo montar la instantanea {name} (sudo?): "
                    f"{(r.stderr or r.stdout).strip()[:300]}")

            def _clean(mnt=mnt, date=date):
                subprocess.run(["umount", mnt], capture_output=True)
                subprocess.run(["tmutil", "deletelocalsnapshots", date],
                               capture_output=True)
                try:
                    os.rmdir(mnt)
                except OSError:
                    pass
            atexit.register(_clean)
            _APFS[vol] = mnt
    mapped = os.path.join(_APFS[vol], rel)
    if not os.path.exists(mapped):
        raise RuntimeError(f"la instantanea APFS no contiene {src}")
    return mapped


_SNAP_FAILED = {}


def snapshot_path(src, fallback=False):
    """Ruta de src dentro de una instantanea del volumen (VSS o APFS).
    fallback=True (--snapshot always): si la instantanea no se puede crear,
    se avisa UNA vez y se lee el archivo directamente."""
    if fallback:
        if PLATFORM in _SNAP_FAILED:
            return src
        try:
            return snapshot_path(src)
        except RuntimeError as e:
            with _SNAP_LOCK:
                if PLATFORM not in _SNAP_FAILED:
                    _SNAP_FAILED[PLATFORM] = str(e)
                    log(f"  aviso: no se pudo crear la instantanea ({e}); se copia "
                        f"directamente del origen")
            return src
    if PLATFORM == "windows":
        device, _sid = _vss_create(src)
        ap = unlp(os.path.abspath(unlp(src)))
        mapped = device.rstrip("\\") + ap[2:]       # quita la letra C:
        if not os.path.exists(lp(mapped)):
            raise RuntimeError(f"la instantanea VSS no contiene {src}")
        return mapped
    if PLATFORM == "macos":
        return _apfs_create(src)
    raise RuntimeError("en este sistema los archivos en uso se leen "
                       "directamente; no hace falta instantanea")


# ---------------------------------------------------------------- filtros y limpieza

class Filters:
    """--include / --exclude. Sin distinguir mayusculas / case-insensitive.

    ES: Dos tipos de patron (ver la cabecera del script para ejemplos):
        - Comodines (* ? [abc]). Sin "/" se comparan con el NOMBRE del archivo o
          carpeta en cualquier nivel; con "/" con la RUTA relativa al origen.
        - "re:<regex>": expresion regular buscada (re.search) en la RUTA
          relativa con "/". Las carpetas se comparan con "/" final.
        --exclude gana siempre; --include solo filtra archivos, no carpetas.
    EN: Two pattern types (see the script header for examples):
        - Wildcards (* ? [abc]). Without "/" they match the file or folder NAME
          at any depth; with "/" they match the path relative to the source.
        - "re:<regex>": regular expression searched (re.search) in the relative
          path using "/". Folders are matched with a trailing "/".
        --exclude always wins; --include filters files only, not folders.
    """

    def __init__(self, includes, excludes):
        self.inc_raw = list(includes or [])
        self.exc_raw = list(excludes or [])
        self.inc = [self._compile(p) for p in self.inc_raw]
        self.exc = [self._compile(p) for p in self.exc_raw]
        self.inc_hits = [0] * len(self.inc)
        self.exc_hits = [0] * len(self.exc)
        self._dir_cache = {}

    def unused(self):
        """Patrones que no han coincidido con nada (para avisar: un patron
        mal escrito no protege nada del espejo)."""
        # las listas de aciertos se crean con la misma longitud que las de
        # patrones (zip(strict=) no existe en Python 3.9)
        return ([f"--include {r}" for r, n in zip(self.inc_raw, self.inc_hits)  # noqa: B905
                 if not n]
                + [f"--exclude {r}" for r, n in zip(self.exc_raw, self.exc_hits)  # noqa: B905
                   if not n])

    @staticmethod
    def _compile(raw):
        """Devuelve ("re", patron) o ("glob", patron, literal, anclado,
        solo_carpetas, coincide_nombre). Lanza ValueError si la regex no es
        valida.
        Comodines: "/x" ancla a la raiz del origen, "x/" solo
        afecta a carpetas, "./x" = "x", y [ ] tambien vale como texto literal
        ("Fotos [2019]")."""
        p = raw.strip()
        if p[:len(REGEX_PREFIX)].lower() == REGEX_PREFIX:
            expr = p[len(REGEX_PREFIX):]
            if not expr:
                raise ValueError(f"patron vacio / empty pattern: {raw!r}")
            try:
                # Las barras invertidas NO se tocan: en una regex son escapes.
                return ("re", re.compile(expr, re.IGNORECASE))
            except re.error as e:
                raise ValueError(f"expresion regular no valida / invalid regex "
                                 f"{raw!r}: {e}") from None
        # Comodines: "\\*.txt" (cmd/PowerShell) = "*.txt"; "docs\\temp" = "docs/temp".
        out = []
        i = 0
        while i < len(p):
            c = p[i]
            if (c == "\\" and i + 1 < len(p) and p[i + 1] in "*?["
                    and p[:i].strip("\\") == ""):
                # solo al principio: barra de escape del shell (\*.txt) -> se ignora;
                # en medio (docs\*.pdf) es separador de ruta de Windows.
                out.append(p[i + 1])
                i += 2
            elif c == "\\":
                out.append("/")        # separador de ruta de Windows
                i += 1
            else:
                out.append(c)
                i += 1
        g = re.sub(r"/+", "/", "".join(out)).lower()
        dir_only = g.endswith("/") and len(g) > 1
        anchored = g.startswith("/")
        while g.startswith("./"):
            g = g[2:]
        g = g.strip("/")
        if not g:
            raise ValueError(f"patron vacio / empty pattern: {raw!r}")
        # sin '/' ni ancla se compara solo el nombre: el patron, compilado ya
        # (lo mismo que fnmatchcase en cada archivo, sin repetirlo)
        name_match = None
        if not (anchored or "/" in g):
            import fnmatch
            name_match = re.compile(fnmatch.translate(g)).match
        return ("glob", g, g, anchored, dir_only, name_match)

    @staticmethod
    def _match(pat, rel, is_dir):
        """rel: ruta relativa con "/" y en su capitalizacion original."""
        if pat[0] == "re":
            return pat[1].search(rel + "/" if is_dir else rel) is not None
        _k, p, lit, _anchored, dir_only, name_match = pat
        if dir_only and not is_dir:
            return False
        low = rel.lower()
        if name_match is None:
            # con '/' o ancla: '*' y '?' no cruzan carpetas ('docs/*.log'
            # no entra en docs/2024/); '**' si
            rx = _path_glob_re(p)
            return (rx.fullmatch(low) is not None or low == lit
                    or rx.match(low + "/") is not None and _glob_prefix(rx, low)
                    or low.startswith(lit + "/"))
        name = low.rsplit("/", 1)[-1]
        return name_match(name) is not None or name == lit

    def _hit(self, pats, hits, rel, is_dir):
        for k, p in enumerate(pats):
            if self._match(p, rel, is_dir):
                hits[k] += 1
                return True
        return False

    def dir_excluded(self, rel_dir):
        rel_dir = rel_dir.replace(os.sep, "/").strip("/")
        if not rel_dir:
            return False
        r = self._dir_cache.get(rel_dir)
        if r is None:
            r = self._hit(self.exc, self.exc_hits, rel_dir, True)
            if len(self._dir_cache) < 100000:
                self._dir_cache[rel_dir] = r
        return r

    def excluded(self, rel):
        """Excluido por --exclude (el o una carpeta suya), sin mirar --include."""
        rel = rel.replace(os.sep, "/")
        parts = rel.split("/")
        if any(self.dir_excluded("/".join(parts[:k])) for k in range(1, len(parts))):
            return True
        return self._hit(self.exc, self.exc_hits, rel, False)

    def file_ok(self, rel):
        rel = rel.replace(os.sep, "/")
        parts = rel.split("/")
        for k in range(1, len(parts)):  # carpetas ancestro excluidas
            if self.dir_excluded("/".join(parts[:k])):
                return False
        if self._hit(self.exc, self.exc_hits, rel, False):
            return False
        if self.inc:
            if self._hit(self.inc, self.inc_hits, rel, False):
                return True
            # --include de una CARPETA incluye todo lo que contiene
            return any(self._hit(self.inc, self.inc_hits, "/".join(parts[:k]), True)
                       for k in range(1, len(parts)))
        return True


def makedirs_dest(dfs, path, root):
    """makedirs en el destino. Si un ARCHIVO ocupa el sitio de una de las
    carpetas, error permanente claro (en Windows saldria 'no se encuentra la
    ruta', que se reintentaria como un corte)."""
    try:
        dfs.makedirs(path)
    except OSError:
        p = path
        while p and len(p) > len(root):
            try:
                st = dfs.stat(p)
            except FileNotFoundError:
                up = dfs.dirname(p)
                if up == p:             # raiz de un recurso: no hay mas arriba
                    break
                p = up
                continue
            except OSError:
                break
            if not statmod.S_ISDIR(st.st_mode):
                raise NotADirectoryError(
                    errno.ENOTDIR, "en el destino hay un ARCHIVO donde el origen tiene "
                    f"una carpeta: {dfs.display(p)}") from None
            break
        raise


_GLOB_CACHE = {}


def _path_glob_re(p):
    """Comodines de ruta: '*' y '?' sin cruzar '/', '**' cualquier cosa."""
    rx = _GLOB_CACHE.get(p)
    if rx is None:
        out, i = [], 0
        while i < len(p):
            c = p[i]
            if p[i:i + 3] == "**/":
                out.append("(?:.*/)?")      # cero o mas carpetas
                i += 3
            elif c == "*" and p[i:i + 2] == "**":
                out.append(".*")
                i += 2
            elif c == "*":
                out.append("[^/]*")
                i += 1
            elif c == "?":
                out.append("[^/]")
                i += 1
            elif c == "[":
                j = p.find("]", i + 1)
                if j == -1:
                    out.append(re.escape(c))
                    i += 1
                else:
                    body = p[i + 1:j]
                    if body.startswith("!"):
                        body = "^" + body[1:]
                    out.append("[" + body.replace("\\", "\\\\") + "]")
                    i = j + 1
            else:
                out.append(re.escape(c))
                i += 1
        rx = re.compile("".join(out), re.DOTALL)
        if len(_GLOB_CACHE) < 10000:
            _GLOB_CACHE[p] = rx
    return rx


def _glob_prefix(rx, low):
    """El patron coincide con una carpeta que CONTIENE 'low' (p. ej.
    'docs/tmp' con 'docs/tmp/a.txt')."""
    parts = low.split("/")
    return any(rx.fullmatch("/".join(parts[:k])) for k in range(1, len(parts)))


def _rel_key(fs, rel):
    """Clave de comparacion de una ruta relativa en el destino."""
    rel = rel_to_fs(fs, rel)
    if getattr(fs, "remote", False):
        k = rel.strip("/")
        return k.casefold() if getattr(fs, "case_insensitive", False) else k
    return os.path.normcase(os.path.normpath(rel))


def _same_entry(fs, a, b):
    """True si a y b son el MISMO archivo/carpeta en disco (p. ej. 'Foto.jpg'
    y 'foto.jpg' en un sistema que no distingue mayusculas: macOS, exFAT, un
    recurso SMB montado...)."""
    if getattr(fs, "remote", False):
        return False
    try:
        sa, sb = os.stat(lp(a)), os.stat(lp(b))
    except OSError:
        return False
    return (sa.st_ino, sa.st_dev) == (sb.st_ino, sb.st_dev) and sa.st_ino != 0


_INTERNAL_CF = {n.casefold() for n in INTERNAL_NAMES}


def _leftover_owned(dfs, path, suffix):
    """True si el resto lleva la marca de CopyResume (cabecera del diario o
    bloqueo en JSON). Un '.cpypart' sin diario no se puede atribuir: puede
    ser un archivo del usuario y NO se borra como resto."""
    if suffix in (STATE,) + LEGACY:
        h = _read_json_head(dfs, path)
        return isinstance(h, dict) and ("v" in h or "size" in h)
    if suffix == PART_LOCK:
        info = _lock_read(dfs, path)
        return bool(info) and "pid" in info and "host" in info
    if suffix == PART:
        h = _read_json_head(dfs, path[:-len(PART)] + STATE)
        return isinstance(h, dict) and h.get("v") == STATE_VERSION
    return False


def _read_json_head(dfs, path):
    """La cabecera de un diario, o None si no lo es o no se deja leer. Un
    corte es un error: "sin cabecera" decide que se borra."""
    try:
        raw = through_cuts(lambda: read_if_there(dfs, path, 65536), "leyendo un diario")
        return json.loads(raw.partition(b"\n")[0].decode("utf-8")) if raw else None
    except (ValueError, UnicodeDecodeError):
        return None
    except OSError as e:
        if is_transient_io_error(e):
            raise
        return None


def scan_destination(dst_root, flt, expected_files, want_orphans=True,
                     want_extras=True, dfs=None, protected=(), skip_paths=(),
                     partials=None, locks=None):
    """UNA sola pasada por el destino: restos huerfanos (.cpypart*), sobrantes
    del espejo, carpetas (para eliminarlas despues, de abajo arriba) y el
    tamano/fecha de cada archivo (asi no hay que consultar uno a uno si ya
    esta al dia: en red ahorra un viaje de ida y vuelta por archivo).

    Devuelve (orphans, extras, dirpaths, dmeta). orphans/extras/dirpaths son
    listas de (ruta, relativa); dmeta = {clave_relativa: (tamano, mtime_ns)}.
    No sigue enlaces ni uniones, ni entra en .mirror-trash, .copyresume, las
    carpetas excluidas por los filtros o las rutas protegidas (enlaces del
    origen que no se copian). Los archivos excluidos se conservan.
    Un resto solo se borra si lleva la marca de CopyResume y su archivo ya no
    esta en el origen; el parcial de --delta (contiene el destino anterior)
    no se borra nunca: con --mirror va a la cuarentena como cualquier sobrante.
    Los bloqueos de otras copias en subcarpetas (.copyresume.lock) se anotan
    en 'locks' [(ruta, relativa)] y no se tocan.
    """
    dfs = dfs or LOCAL
    expected_f = {_rel_key(dfs, p) for p in expected_files}
    expected_cf = {k.casefold(): rel for k, rel in
                   ((_rel_key(dfs, p), p) for p in expected_files)}
    prot = [_rel_key(dfs, p) for p in protected]
    skip_keys = {dfs.key(p) for p in skip_paths}
    sepc = "/" if getattr(dfs, "remote", False) else os.sep

    def is_protected(key):
        return any(key == p or key.startswith(p + sepc) for p in prot)

    orphans, extras, dirpaths, dmeta = [], [], [], {}
    for dirpath, dirs, files, _others, meta in fs_walk(dfs, dst_root):
        rel_dir = fs_relpath(dfs, dirpath, dst_root)
        keep = []
        for d in dirs:
            if not rel_dir and d.casefold() in _INTERNAL_CF:
                continue
            rel_d = dfs.join(rel_dir, d) if rel_dir else d
            if flt.dir_excluded(rel_d.replace("\\", "/")):
                continue
            if is_protected(_rel_key(dfs, rel_d)):
                continue
            keep.append(d)
        dirs[:] = keep
        if rel_dir:
            dirpaths.append((dirpath, rel_dir))
        for name in files:
            if not rel_dir and name.casefold() in _INTERNAL_CF:
                continue
            path = dfs.join(dirpath, name)
            if name == LOCK_FILE:
                # bloqueo de una copia que trabaja (o trabajo) en esa carpeta:
                # nunca se copia, compara ni borra
                if locks is not None:
                    locks.append((path, dfs.join(rel_dir, name)))
                continue
            if dfs.key(path) in skip_keys:
                continue
            rel = dfs.join(rel_dir, name) if rel_dir else name
            key = _rel_key(dfs, rel)
            if is_protected(key):
                continue
            if is_gone(name):
                if want_orphans:
                    orphans.append((path, rel))
                continue
            dmeta[key] = meta.get(name, (None, None))
            suffix = next((s for s in LEGACY + (STATE, PART_LOCK, PART)
                           if name.endswith(s)), None)
            if suffix and key not in expected_f:
                base = name[:-len(suffix)]
                rel_base = (dfs.join(rel_dir, base) if rel_dir else base) if base else ""
                base_gone = bool(base) and _rel_key(dfs, rel_base) not in expected_f
                if not base_gone:
                    # resto de un archivo que sigue en el origen; un candado por
                    # archivo de una copia que ya termino se limpia (ya no se
                    # crean cuando el destino se escanea)
                    # (y un diario sin su parcial: el archivo se termino y un
                    # corte no dejo borrarlo)
                    if (want_orphans and _leftover_owned(dfs, path, suffix)
                            if suffix == STATE and base + PART not in files
                            else suffix == PART_LOCK and want_orphans
                            and _leftover_owned(dfs, path, suffix)
                            and not _lock_is_live(dfs, path)):
                        orphans.append((path, rel))
                    continue
                if suffix == STATE and partials is not None:
                    # copia a medias de un archivo que ya no esta en ese
                    # sitio del origen: quiza se ha movido (move_partials)
                    partials.append((path, rel_base))
                hdr = _read_json_head(dfs, path[:-len(suffix)] + STATE)
                is_delta = (suffix in (PART, STATE) and isinstance(hdr, dict)
                            and bool(hdr.get("delta")))
                if not is_delta and _leftover_owned(dfs, path, suffix):
                    if suffix == PART_LOCK and _lock_is_live(dfs, path):
                        continue      # otra copia trabajando ahora
                    if want_orphans:
                        orphans.append((path, rel))
                    continue
                # Sin marca (posible archivo del usuario) o base de --delta
                # (contiene el destino anterior): NO se borra; con --mirror
                # es un sobrante mas y va a la cuarentena (recuperable).
            if not want_extras or key in expected_f or not flt.file_ok(rel):
                continue
            twin = expected_cf.get(key.casefold())
            if twin is not None and _same_entry(
                    dfs, path, dfs.join(dst_root, rel_to_fs(dfs, twin))):
                continue        # mismo archivo con otra capitalizacion
            extras.append((path, rel))
    return orphans, extras, dirpaths, dmeta


def apply_orphans(orphans, dfs=None):
    """Borra restos (.cpypart*) cuyo origen ya no existe o esta fuera de filtros."""
    removed = 0
    for path, rel in orphans:
        remove_quiet(path, dfs, free=True)
        log(f"  borrado resto huerfano: {rel}")
        removed += 1
    return removed


def mirror_trash_root(dst_root, dfs=None):
    # DENTRO del destino: asi siempre esta en el mismo volumen/recurso que los
    # archivos a retirar y el movimiento es un simple rename (antes era una carpeta
    # hermana, que caia fuera del montaje si DESTINO era el punto de montaje).
    dfs = dfs or LOCAL
    if getattr(dfs, "remote", False):
        return dfs.join(dst_root, TRASH_DIR)
    return os.path.join(os.path.abspath(dst_root), TRASH_DIR)


def _legacy_trash_root(dst_root):
    # Ubicacion usada por versiones anteriores (carpeta hermana del destino).
    return os.path.abspath(dst_root.rstrip("\\/") + ".mirror-trash")


_RUN_DIR_RE = re.compile(r"^\d{8}-\d{6}(-[0-9a-f]{4,})?$")


def _run_dir_time(name):
    """Fecha de la cuarentena a partir de su nombre (AAAAMMDD-HHMMSS-xxxx)."""
    if not _RUN_DIR_RE.match(name):
        return None
    try:
        return time.mktime(time.strptime(name[:15], "%Y%m%d-%H%M%S"))
    except ValueError:
        return None


def purge_expired_trash(dst_root, retention_days, dry_run=False, dfs=None):
    """Elimina cuarentenas cuya antiguedad supera el periodo de retencion.
    Solo toca carpetas con el nombre que crea CopyResume
    (AAAAMMDD-HHMMSS-xxxx): nunca borra nada que haya puesto el usuario."""
    dfs = dfs or LOCAL
    removed = 0
    roots = [mirror_trash_root(dst_root, dfs)]
    if not getattr(dfs, "remote", False):
        roots.append(_legacy_trash_root(dst_root))
    for trash in roots:
        if dfs.isdir(trash):
            removed += _purge_trash_dir(trash, retention_days, dry_run, dfs)
    return removed


def _purge_trash_dir(trash, retention_days, dry_run, dfs=None):
    dfs = dfs or LOCAL
    cutoff = time.time() - retention_days * 86400
    removed = 0
    try:
        names = sorted(dfs.listdir(trash))
    except OSError as e:
        log(f"  aviso: no se pudo leer la cuarentena {dfs.display(trash)}: {e}")
        return 0
    for name in names:
        age_ref = _run_dir_time(name)
        if age_ref is None or age_ref > cutoff:
            continue                     # no es nuestra o aun no caduca
        path = dfs.join(trash, name)
        if dry_run:
            log(f"PURGAR CUARENTENA  {name}")
            removed += 1
            continue
        try:
            if dfs.isdir(path) and not dfs.islink(path):
                dfs.rmtree(path)
            else:
                dfs.remove(path)
            removed += 1
            log(f"  cuarentena caducada eliminada: {name}")
        except OSError as e:
            log(f"  aviso: no se pudo purgar {dfs.display(path)}: {e}")
    return removed


def apply_mirror(dst_root, extras, dirpaths, expected_dirs, flt,
                 delete_delay_days=7, dry_run=False, dfs=None):
    """Mueve sobrantes a cuarentena y elimina carpetas vacias sobrantes, a
    partir de los datos de scan_destination (el destino NO se vuelve a recorrer
    para los archivos).

    Los archivos excluidos por --exclude/--include se conservan. Los directorios
    esperados incluyen tambien los vacios del origen. No sigue enlaces simbolicos.
    Devuelve (archivos_retirados, carpetas_eliminadas, errores).
    """
    dfs = dfs or LOCAL
    expected_d = {_rel_key(dfs, p) for p in expected_dirs}
    expected_dcf = {k.casefold(): rel for k, rel in
                    ((_rel_key(dfs, p), p) for p in expected_dirs)}
    errors = 0
    moved = 0
    if dry_run:
        for _path, rel in extras:
            action = "ELIMINAR" if delete_delay_days == 0 else "CUARENTENA"
            log(f"{action:12} {rel}")
        moved = len(extras)
    else:
        run_dir = None
        if extras and delete_delay_days > 0:
            trash = mirror_trash_root(dst_root, dfs)
            run_dir = dfs.join(trash, time.strftime("%Y%m%d-%H%M%S") + "-"
                               + os.urandom(4).hex())
            try:
                dfs.makedirs(run_dir)
            except OSError as e:
                log(f"  ERROR: no se pudo crear la cuarentena {dfs.display(run_dir)}: {e}; "
                    f"no se retira ningun sobrante")
                return 0, 0, len(extras)
        made = set()
        for path, rel in extras:
            try:
                if delete_delay_days > 0:
                    target = dfs.join(run_dir, rel_to_fs(dfs, rel))
                    parent = dfs.dirname(target)
                    if parent not in made:
                        through_cuts(lambda: dfs.makedirs(parent), "aplicando el espejo")
                        made.add(parent)
                    # mismo volumen: rename atomico
                    through_cuts(lambda: dfs.move(path, target), "aplicando el espejo")
                    log(f"  a cuarentena ({delete_delay_days} dias): {rel}")
                else:
                    through_cuts(lambda: dfs.remove(path), "aplicando el espejo")
                    log(f"  eliminado del destino (mirror): {rel}")
                moved += 1
                # su huella de bloques ya no describe nada: fuera
                manifest_drop_of(dfs, dst_root, rel)
            except OSError as e:
                if isinstance(e, FileNotFoundError) and not no_server(e):
                    continue                    # ya no esta
                errors += 1
                log(f"  ERROR: no se pudo retirar {rel}: {e}")
        if run_dir:  # quitar carpetas vacias que hayan quedado en la cuarentena
            try:
                tree = [w[0] for w in fs_walk(dfs, run_dir)]
            except OSError:
                tree = []
            for dp in reversed(tree):
                try:
                    dfs.rmdir(dp)
                except OSError:
                    pass

    # Carpetas sobrantes, de abajo arriba (dirpaths ya salieron del escaneo:
    # ordenar por profundidad garantiza que las hijas se eliminan antes).
    removed_dirs = 0
    extra_keys = {_rel_key(dfs, rel) for _path, rel in extras}
    planned_dirs = set()
    sep = "/" if getattr(dfs, "remote", False) else os.sep
    ordered = sorted(dirpaths, key=lambda t: t[1].count(sep), reverse=True)
    for dirpath, rel in ordered:
        if dfs.islink(dirpath):
            continue
        rel_norm = rel.replace("\\", "/")
        parts = rel_norm.split("/")
        if parts[0] in (TRASH_DIR, MANIFEST_DIR):
            continue
        key = _rel_key(dfs, rel)
        if key in expected_d:
            continue
        twin = expected_dcf.get(key.casefold())
        if twin is not None and _same_entry(
                dfs, dirpath, dfs.join(dst_root, rel_to_fs(dfs, twin))):
            continue
        if any(flt.dir_excluded("/".join(parts[:i]))
               for i in range(1, len(parts) + 1)):
            continue
        if dry_run:
            try:
                removable = True
                for name, kind, link, _s, _m in dfs.scandir(dirpath):
                    child_rel = dfs.join(rel, name)
                    if link:
                        removable = False
                        break
                    if kind == "dir":
                        if _rel_key(dfs, child_rel) not in planned_dirs:
                            removable = False
                            break
                    elif _rel_key(dfs, child_rel) not in extra_keys:
                        removable = False
                        break
                if removable:
                    log(f"ELIMINAR CARPETA  {rel_norm}")
                    planned_dirs.add(key)
                    removed_dirs += 1
            except OSError:
                pass
        else:
            try:
                through_cuts(lambda: dfs.rmdir(dirpath), "aplicando el espejo")
                log(f"  carpeta sobrante eliminada: {rel_norm}")
                removed_dirs += 1
            except OSError as e:
                # (no vacia, en uso o ya borrada: se queda como esta)
                if NET_DOWN and is_transient_io_error(e) and (
                        no_server(e) or not isinstance(e, FileNotFoundError)):
                    errors += 1
                    log(f"  ERROR: no se pudo retirar la carpeta {rel_norm}: {e}")

    if not dry_run and delete_delay_days > 0:
        purge_expired_trash(dst_root, delete_delay_days, dfs=dfs)
    return moved, removed_dirs, errors


_FAT_LIKE = {"v": None}   # el destino guarda fechas de 2 en 2 s (FAT)?


def set_dest_mtime_hint(mtimes):
    """Con las fechas que se ven en el destino se sabe si es de tipo FAT: si
    TODAS son de segundos pares (con suficientes muestras) lo es; si no, una
    fecha de segundo par es solo casualidad (1 s de precision, no 2)."""
    vals = [m for m in mtimes if m is not None]
    if len(vals) >= 5:
        _FAT_LIKE["v"] = all(m % 2_000_000_000 == 0 for m in vals)


def _mtime_granularity(ns):
    """Resolucion aparente de una fecha: 2 s (FAT), 1 s (ext3, HFS+, SFTP,
    algunos NAS), 10 ms (exFAT), 1 ms, o 1 us (NTFS/ext4/APFS/SMB)."""
    for g in (2_000_000_000, 1_000_000_000, 10_000_000, 1_000_000):
        if ns % g == 0:
            if g == 2_000_000_000 and _FAT_LIKE["v"] is False:
                return 1_000_000_000
            return g
    return 1000


def mtimes_equal(a, b):
    """Misma fecha teniendo en cuenta la resolucion del sistema MAS tosco de
    los dos (antes se toleraban 2 s siempre: una reescritura del mismo
    tamano 1,9 s despues pasaba por 'al dia')."""
    if a is None or b is None:
        return False
    g = max(_mtime_granularity(a), _mtime_granularity(b))
    return abs(a - b) < g + 1000


def dest_newer(dst_mtime, src_mtime):
    """--update: el destino es mas reciente de verdad (no por redondeo)."""
    if dst_mtime is None or src_mtime is None:
        return False
    g = max(_mtime_granularity(dst_mtime), _mtime_granularity(src_mtime))
    return dst_mtime - src_mtime >= g + 1000


def meta_up_to_date(args, ssize, smtime, dsize, dmtime):
    """Decision con tamano/fecha ya conocidos: True, False o None (no se
    sabe: hay que consultar el destino)."""
    if dsize is None:
        return None
    if args is not None and getattr(args, "update", False) and dest_newer(dmtime, smtime):
        return True   # destino mas reciente: no se toca
    if ssize is None or dsize != ssize:
        return False
    if args is not None and getattr(args, "size_only", False):
        return True
    if smtime is None or dmtime is None:
        return None
    return mtimes_equal(smtime, dmtime)


def up_to_date(src_path, src_stat, dst, args=None, rel=None, sfs=None,
               dfs=None, dmeta=None):
    """True si DESTINO ya coincide con ORIGEN (tamano y fecha; y SHA-256 si
    se pide). dmeta = (tamano, mtime_ns) del destino si ya se conocen (del
    escaneo): asi no se consulta el destino archivo a archivo."""
    sfs = sfs or LOCAL
    dfs = dfs or LOCAL
    if dmeta is not None and dmeta[0] is not None and dmeta[1] is not None:
        dsize, dmtime = dmeta
    else:
        d = through_cuts(lambda: is_there(dfs, dst, True), "mirando el destino")
        if d is None:
            return False
        dsize, dmtime = d.st_size, d.st_mtime_ns
    if (args is not None and getattr(args, "update", False)
            and dest_newer(dmtime, src_stat.st_mtime_ns)):
        return True   # destino mas reciente: no se toca
    if not meta_up_to_date(args, src_stat.st_size, src_stat.st_mtime_ns,
                           dsize, dmtime):
        return False
    if args is not None and args.verify_existing_sha256:
        return same_sha256(src_path, dst, dsize, args, rel or dst,
                           sfs=sfs, dfs=dfs)
    return True


def sha256_both(src, sfs, dst, dfs, size, bs, threads, stop, show, src_done=False):
    """SHA-256 de origen y destino A LA VEZ, cada lado con varios hilos de
    lectura por adelantado (src_done: el del origen ya se sabe). show(%
    origen, % destino) cada medio segundo. Devuelve un dict con "src" y
    "dst", o "src_err"/"dst_err" si un lado fallo (el otro se cancela)."""
    res = {}
    progs = {"src": {"bytes": 0}, "dst": {"bytes": 0}}

    def side(key, path, fs):
        try:
            res[key] = sha256_prefetch(path, size, bs, threads, stop, progs[key],
                                       is_src=key == "src", fs=fs)
        except BaseException as e:
            res[key + "_err"] = e

    ts = [threading.Thread(target=side, args=a, daemon=True)
          for a in ([] if src_done else [("src", src, sfs)]) + [("dst", dst, dfs)]]
    for t in ts:
        t.start()
    try:
        while any(t.is_alive() for t in ts):
            for t in ts:
                t.join(0.5)
            if "src_err" in res or "dst_err" in res:
                stop.set()
                break
            show(100.0 if src_done else 100.0 * progs["src"]["bytes"] / max(size, 1),
                 100.0 * progs["dst"]["bytes"] / max(size, 1))
    except BaseException:
        stop.set()
        raise
    for t in ts:
        t.join()
    return res


def same_sha256(src_path, dst, size, args, rel, sfs=None, dfs=None):
    """SHA-256 de origen y destino calculados A LA VEZ y cada lado con varios
    hilos de lectura por adelantado; reintentos ante cortes de red/USB."""
    sfs = sfs or LOCAL
    dfs = dfs or LOCAL
    if size >= 64 * 1024 * 1024:
        log(f"  comparando SHA-256 de {rel} ({human(size)})...")
    tick = Ticker(label=rel, weight=size)
    try:
        res = sha256_both(src_path, sfs, dst, dfs, size, args.block_mb * 1024 * 1024,
                          args.threads, threading.Event(),
                          lambda a, b: tick(f"SHA-256: origen {a:5.1f}%  destino {b:5.1f}%"))
    finally:
        tick.end()
    if "src_err" in res and not isinstance(res["src_err"], Cancelled):
        raise res["src_err"]
    if "dst_err" in res and not isinstance(res["dst_err"], Cancelled):
        log(f"  aviso: no se pudo leer {rel} en destino ({res['dst_err']}); se recopiara")
        return False
    if "src" not in res or "dst" not in res:
        return False
    if res["dst"] != res["src"]:
        log(f"  {rel}: mismo tamano y fecha pero distinto contenido; se recopiara")
        return False
    return True


# ---------------------------------------------------------------- bloqueo

def _proc_start_time(pid):
    """Momento (epoch, s) en que arranco el proceso pid, o None si no se
    sabe. Sirve para no confundir un PID reutilizado (tras reiniciar, otro
    programa puede tener el mismo numero) con la copia que creo el bloqueo."""
    try:
        if sys.platform.startswith("linux"):
            with open(f"/proc/{pid}/stat", "rb") as f:
                fields = f.read().rsplit(b")", 1)[1].split()
            ticks = int(fields[19])
            with open("/proc/stat", "rb") as f:
                btime = next(int(ln.split()[1]) for ln in f
                             if ln.startswith(b"btime "))
            return btime + ticks / os.sysconf("SC_CLK_TCK")
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = wintypes.HANDLE
            h = k32.OpenProcess(0x1000, False, pid)
            if not h:
                return None
            try:
                ft = [wintypes.FILETIME() for _ in range(4)]
                if not k32.GetProcessTimes(h, *[ctypes.byref(x) for x in ft]):
                    return None
                v = (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime
                return v / 1e7 - 11644473600.0
            finally:
                k32.CloseHandle(h)
        out = subprocess.run(["ps", "-o", "etimes=", "-p", str(pid)],
                             capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip().isdigit():
            return time.time() - int(out.stdout.strip())
    except (OSError, ValueError, IndexError, StopIteration,
            subprocess.SubprocessError, AttributeError):
        pass
    return None


_MY_START = None


def _my_start_time():
    global _MY_START
    if _MY_START is None:
        _MY_START = _proc_start_time(os.getpid()) or time.time()
    return _MY_START


def _pid_alive(pid):
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5  # acceso denegado: existe
        try:
            code = wintypes.DWORD()
            ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
            return not ok or code.value == 259     # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)   # solo POSIX: la senal 0 no hace nada, solo comprueba
    except ProcessLookupError:
        return False
    except PermissionError:
        return True       # existe, pero es de otro usuario
    except OSError:
        return False
    return True


def _lock_owner_alive(info):
    """None = no se puede saber (otro equipo); True/False si es de este equipo."""
    if info.get("host") != _hostname():
        return None
    pid = info.get("pid")
    if not isinstance(pid, int):
        return None
    if pid == os.getpid():
        return True
    if not _pid_alive(pid):
        return False
    started = info.get("proc_start")
    if isinstance(started, (int, float)):
        real = _proc_start_time(pid)
        if real is not None and abs(real - started) > 5:
            return False      # PID reutilizado por otro programa
    return True


def _lock_payload(extra=None):
    d = {"host": _hostname(), "pid": os.getpid(),
         "proc_start": _my_start_time(),
         "start": time.strftime("%Y-%m-%d %H:%M:%S")}
    if extra:
        d.update(extra)
    return json.dumps(d).encode("utf-8")


def _lock_read(fs, path):
    try:
        with fs.open(path, "rb") as f:
            info = json.loads(f.read().decode("utf-8"))
        return info if isinstance(info, dict) else {}
    except (OSError, ValueError, UnicodeDecodeError):
        return {}


def _lock_is_live(fs, path):
    """True si el bloqueo es de una copia que sigue viva (o de otro equipo)."""
    return _lock_owner_alive(_lock_read(fs, path)) is not False


def _write_new_lock(fs, path, payload):
    """Crea el bloqueo de forma exclusiva; si luego no se puede escribir, se
    borra (un bloqueo vacio bloquearia las siguientes ejecuciones)."""
    f = fs.create_excl(path)
    try:
        with f:
            # sin fsync: otro proceso lo ve igual al cerrarlo, y si un corte
            # de luz lo deja vacio se trata como abandonado
            f.write(payload)
    except BaseException:
        remove_quiet(path, fs)
        raise


def acquire_file_lock(path, rel, force=False, fs=None):
    """Bloqueo POR ARCHIVO (<archivo>.cpypart.lock): aunque dos ejecuciones
    tengan destinos raiz distintos pero apunten al mismo archivo, nunca
    escriben a la vez. Los bloqueos de procesos muertos de ESTE equipo se
    recuperan solos (tambien si el PID lo reutilizo otro programa).
    / Per-file lock: even if two runs have different destination roots but
    target the same file, they never write at the same time. Locks from dead
    processes on THIS machine are recovered automatically."""
    fs = fs or LOCAL
    for _ in range(3):
        try:
            _write_new_lock(fs, path, _lock_payload({"file": rel}))
            return
        except FileExistsError:
            pass
        info, stale = _lock_state(fs, path)
        if stale or force:
            why = "proceso ya terminado" if stale else "--force-unlock"
            log(f"  bloqueo de archivo descartado ({why}): {rel}")
            remove_quiet(path, fs, free=True)
            continue
        raise RuntimeError(
            f"otra copia esta trabajando en este archivo ({_lock_who(info)}); "
            f"espera a que termine o usa --force-unlock")
    raise RuntimeError(f"no se pudo crear el bloqueo del archivo {rel}")


def _lock_state(fs, path):
    """(contenido, abandonado) de un bloqueo que ya existe. Vacio o ilegible
    puede ser otra copia que lo acaba de crear y aun no lo ha escrito (tarda
    milisegundos): se espera hasta 5 s; si sigue vacio, quien lo creo murio
    en ese instante."""
    info = _lock_read(fs, path)
    deadline = time.time() + 5
    while not info and time.time() < deadline:
        time.sleep(0.5)
        info = _lock_read(fs, path)
    if info:
        # (uno nuestro: de la pasada anterior, que acabo sin red para borrarlo)
        return info, _lock_ours(info) or _lock_owner_alive(info) is False
    return info, _lock_age(fs, path) > 5


def _lock_who(info):
    return (f"{info.get('host', '?')} pid {info.get('pid', '?')} "
            f"desde {info.get('start', '?')}") if info else "desconocido"


def _lock_ours(info):
    return info.get("pid") == os.getpid() and info.get("host") == _hostname()


def _other_copy(fs, path):
    """Si en path hay el bloqueo de OTRA copia que sigue viva (o de otro
    equipo, donde no se puede saber), la describe; si no, None (no existe,
    no se puede leer, es nuestro o de una copia que ya termino)."""
    try:
        with fs.open(path, "rb") as f:
            raw = f.read(65536)
    except OSError:
        return None
    try:
        info = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        info = None
    if not isinstance(info, dict) or not info:
        # vacio: otra copia que lo acaba de crear, o una que murio al empezar
        return "desconocido" if _lock_age(fs, path) <= 5 else None
    if _lock_ours(info) or _lock_owner_alive(info) is False:
        return None
    return _lock_who(info)


def _ancestor_copy(fs, root):
    """(carpeta, quien) si otra copia trabaja en una carpeta que CONTIENE
    root; si no, None. Un viaje por nivel, una vez por ejecucion."""
    cur = root
    for _ in range(64):
        parent = fs.dirname(cur)
        if not parent or fs.key(parent) == fs.key(cur):
            return None
        who = _other_copy(fs, fs.join(parent, LOCK_FILE))
        if who:
            return parent, who
        cur = parent
    return None


def _lock_age(fs, path):
    try:
        return time.time() - fs.stat(path).st_mtime_ns / 1e9
    except OSError:
        return 0


class DestLock:
    """Archivo de bloqueo en la raiz del destino (creacion exclusiva O_EXCL).

    Si ya existe y lo creo un proceso de ESTE equipo que ya no esta vivo, se
    considera abandonado y se recupera. Si es de otro equipo no se puede saber:
    se aborta y hay que usar --force-unlock (solo si seguro que no hay otra copia).
    Funciona igual en local, UNC, SMB (smb://) y SFTP: el bloqueo vive en el
    propio destino, asi que tambien protege frente a OTROS equipos.
    """

    def __init__(self, dst_root, force=False, fs=None):
        self.fs = fs or LOCAL
        self.path = self.fs.join(dst_root, LOCK_FILE)
        self.force = force
        self.held = False
        self.token = None

    def _create(self):
        token = os.urandom(16).hex()
        _write_new_lock(self.fs, self.path, _lock_payload({"token": token}))
        self.token = token
        self.held = True

    def acquire(self):
        for _ in range(3):
            try:
                self._create()
                return
            except FileExistsError:
                pass
            info, stale = _lock_state(self.fs, self.path)
            if stale or self.force:
                if stale:
                    who = (f"de una copia que ya termino (equipo {info.get('host', '?')}, "
                           f"iniciada {info.get('start', '?')})" if info
                           else "vacio (de una copia que se corto al empezar)")
                else:
                    who = "por --force-unlock"
                log(f"Bloqueo anterior del destino descartado: {who}")
                remove_quiet(self.path, self.fs, free=True)
                continue
            raise RuntimeError(
                f"ya hay otra copia en marcha sobre este destino ({_lock_who(info)}).\n"
                f"Si estas seguro de que no es asi, borra "
                f"{self.fs.display(self.path)} o usa --force-unlock.")
        raise RuntimeError(f"no se pudo crear el bloqueo {self.fs.display(self.path)}")

    def release(self):
        """Lo borra, si sigue siendo NUESTRO (con --force-unlock otra ejecucion
        pudo quitarlo y crear el suyo). Un corte justo ahora se espera hasta
        un minuto; si no vuelve, la siguiente copia lo descarta."""
        if not self.held:
            return
        self.held = False
        for pause in (1, 4, 10, 15, 30, 0):
            try:
                raw = read_if_there(self.fs, self.path)
                if raw and self.token.encode() in raw:
                    self.fs.remove(self.path)
                return
            except (OSError, RemoteError) as e:
                if not pause or not is_transient_io_error(e) or STOP.wait(pause):
                    log(f"  aviso: no se pudo borrar {self.fs.display(self.path)}: {e}")
                    return


def _location(fs, path):
    """Identificador canonico de una ruta para detectar solapes origen/destino
    aunque se escriban distinto (UNC frente a smb://, mayusculas...)."""
    if getattr(fs, "remote", False):
        return fs.location(path)
    p = os.path.realpath(path)
    if os.name == "nt":
        p = unlp(p)
        if p.startswith("\\\\"):
            return "smb://" + p[2:].replace("\\", "/").casefold().rstrip("/")
        return "file:" + os.path.normcase(p).replace("\\", "/").rstrip("/")
    if sys.platform == "darwin":
        return "file:" + p.casefold().rstrip("/")
    return "file:" + p.rstrip("/")


def ensure_safe_roots(src_root, dst_root, sfs=None, dfs=None):
    """Evita origen=destino y copias recursivas dentro de cualquiera de los dos."""
    a = _location(sfs or LOCAL, src_root)
    b = _location(dfs or LOCAL, dst_root)
    if a == b or a.startswith(b + "/") or b.startswith(a + "/"):
        raise ValueError(
            "origen y destino no pueden ser iguales ni estar uno dentro del otro; "
            "elige dos rutas independientes")


# ------------------------------------------------- protocolos remotos (FTP/FTPS/WebDAV)

_URL_HELP = ("si el usuario, la clave o la ruta llevan caracteres especiales "
             "(: / @ # ? %), codificalos como %XX (p. ej. @ = %40, # = %23) "
             "o pasa la clave con --password/--password-file")


def _no_rest_error():
    err = RemoteError("FTP: el servidor no admite escribir en una posicion (REST)",
                      transient=False)
    err.no_rest = True
    return err


def parse_remote(raw):
    """ftp://[user[:pass]@]host[:port]/ruta   (puerto por omision 21)
       ftps://...  = TLS implicito (por omision 990)
       ftpes://... = TLS explicito (AUTH TLS)
       sftp:// y scp:// = paramiko (EXTERNA; scp:// viaja por SFTP)
       smb:// (alias smb2://, smb3://) = smbprotocol (EXTERNA);
             smb://[DOMINIO;]usuario[:clave]@servidor[:puerto]/RECURSO/ruta
       webdav:// o dav://  = WebDAV sobre http
       webdavs:// o davs:// = WebDAV sobre https
       Devuelve {scheme, user, pw, host, port, path} (path ya decodificado;
       pw = None si la URL no lleva clave). La clave NUNCA aparece en los
       mensajes, ni siquiera en los errores de formato."""
    valid = ("ftp", "ftps", "ftpes", "sftp", "scp", "smb", "smb2", "smb3",
             "webdav", "dav", "webdavs", "davs", "http", "https")
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://", raw or "")
    scheme = m.group(1).lower() if m else ""
    if scheme not in valid:
        raise RemoteError(
            f"esquema desconocido: {scheme or '(ninguno)'}; usa ftp://, ftps://, "
            "ftpes://, sftp://, scp://, smb://, webdav://, dav://, "
            "webdavs:// o davs://")
    try:
        parts = urllib.parse.urlsplit(raw)
        port = parts.port
        host = parts.hostname
    except ValueError:
        raise RemoteError(f"URL no valida: {_URL_HELP}") from None
    if parts.query or parts.fragment:
        raise RemoteError(f"la URL contiene '?' o '#'; {_URL_HELP}")
    if "@" in parts.path:
        raise RemoteError(f"la URL tiene una '@' despues de la primera '/'; {_URL_HELP}")
    if not host:
        raise RemoteError("falta el host en la URL")
    if scheme in ("smb2", "smb3"):
        scheme = "smb"
    return {
        "scheme": scheme if scheme not in ("http", "https") else
                 ("webdavs" if scheme == "https" else "webdav"),
        "user": urllib.parse.unquote(parts.username) if parts.username else None,
        "pw": urllib.parse.unquote(parts.password) if parts.password is not None else None,
        "host": host,
        "port": port,
        "path": urllib.parse.unquote(parts.path) or "/",
    }


class RStat:
    """Metadatos remotos: tamano (None = desconocido), fecha en ns (None),
    etiqueta de version (ETag/MDTM; None) y si es carpeta."""
    __slots__ = ("size", "mtime", "tag", "is_dir")

    def __init__(self, size, mtime=None, tag=None, is_dir=False):
        self.size, self.mtime, self.tag, self.is_dir = size, mtime, tag, is_dir


def _safe_name(name):
    """Un nombre que llega de un SERVIDOR (listado) solo se acepta si es un
    nombre simple: nada de '..', separadores, rutas absolutas ni (en
    Windows) ':' (flujos alternativos NTFS / unidades). Evita que un
    servidor malicioso escriba fuera del destino."""
    if not name or name in (".", "..") or any(c in name for c in "/\\\0"):
        return False
    if os.name == "nt" and ":" in name:
        return False
    return True


def _ftp_mtime(text):
    """'20261202153012' o '20261202153012.123' (UTC) -> ns."""
    m = re.match(r"^(\d{14})(?:\.(\d{1,9}))?$", (text or "").strip())
    if not m:
        return None
    import calendar
    t = calendar.timegm(time.strptime(m.group(1), "%Y%m%d%H%M%S"))
    frac = (m.group(2) or "").ljust(9, "0")[:9]
    return t * 1_000_000_000 + int(frac or 0)


_FTP_CLASSES = None


def _ftp_classes():
    """FTP_TLS que reutiliza la sesion TLS en la conexion de datos (hay
    servidores que la exigen) y su variante de TLS implicito
    (ftps://, puerto 990: el TLS empieza al conectar)."""
    global _FTP_CLASSES
    if _FTP_CLASSES:
        return _FTP_CLASSES
    import ftplib

    class ReuseTLS(ftplib.FTP_TLS):
        def ntransfercmd(self, cmd, rest=None):
            conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
            if self._prot_p:
                conn = self.context.wrap_socket(
                    conn, server_hostname=self.host, session=self.sock.session)
            return conn, size

    class ImplicitTLS(ReuseTLS):
        def connect(self, host="", port=0, timeout=-999, source_address=None):
            if host:
                self.host = host
            if port > 0:
                self.port = port
            if timeout != -999:
                self.timeout = timeout
            sock = socket.create_connection((self.host, self.port), self.timeout)
            self.af = sock.family
            self.sock = self.context.wrap_socket(sock, server_hostname=self.host)
            self.file = self.sock.makefile("r", encoding=self.encoding)
            self.welcome = self.getresp()
            return self.welcome

    _FTP_CLASSES = (ReuseTLS, ImplicitTLS)
    return _FTP_CLASSES


class _Closing:
    """with: close() si el bloque sale bien; si sale con una excepcion,
    _abandon() (por defecto tambien close())."""

    def __enter__(self):
        return self

    def __exit__(self, et, e, tb):
        if et is None:
            self.close()
        else:
            self._abandon()
        return False

    def _abandon(self):
        self.close()


class _SockReader(_Closing):
    """Lectura de una conexion de datos FTP (o de una respuesta HTTP).
    drain: al cerrar antes del final, si quedan como mucho esos bytes se leen
    y se descartan para terminar la transferencia limpiamente (cancelarla
    obliga a esperar la respuesta del servidor, que en algunos tarda)."""

    def __init__(self, recv, on_close, drain=0):
        self._recv, self._on_close = recv, on_close
        self._drain = drain
        self.length = None                  # bytes que quedan, si se saben
        self._buf = b""
        self._eof = False

    def read(self, n):
        while len(self._buf) < n and not self._eof:
            chunk = self._recv(max(n - len(self._buf), 65536))
            if not chunk:
                self._eof = True
                break
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def close(self):
        if self._on_close:
            f, self._on_close = self._on_close, None
            if not self._eof and self._drain:
                left = self._drain
                try:
                    while left > 0:
                        chunk = self._recv(min(left, 1 << 20))
                        if not chunk:
                            self._eof = True
                            self._buf = b""
                            break
                        left -= len(chunk)
                except (OSError, ValueError):
                    pass
            f(self._eof and not self._buf)

    def _abandon(self):
        try:
            self.close()
        except Exception:
            pass


class _SockWriter(_Closing):
    """Escritura en una conexion de datos FTP (o un PUT de WebDAV). Si algo
    falla a mitad (o Ctrl+C) se aborta: se cierra sin esperar respuestas."""

    def __init__(self, send, on_close, on_abort=None):
        self._send, self._on_close, self._on_abort = send, on_close, on_abort

    def write(self, b):
        self._send(b)

    def close(self):
        if self._on_close:
            f, self._on_close = self._on_close, None
            f()

    def abort(self):
        self._on_close = None
        if self._on_abort:
            f, self._on_abort = self._on_abort, None
            try:
                f()
            except Exception:
                pass

    _abandon = abort


class _NetEnd:
    """Lo que comparten FTPEnd y DAVEnd (una conexion en self.conn)."""

    def _drop(self):
        c, self.conn = self.conn, None
        if c is not None:
            try:
                c.close()
            except Exception:
                pass

    def display(self, rel=""):
        return describe_url(self.info).rstrip("/") + ("/" + rel if rel else "")


class FTPEnd(_NetEnd):
    """FTP, FTPS (TLS implicito, ftps://) y FTPES (TLS explicito, ftpes://)
    con la libreria estandar.

    Todas las rutas son absolutas (no dependen del directorio actual del
    servidor). Usa MLSD/MLST cuando el servidor los tiene (tamano y fecha
    en un solo viaje); si no, NLST + SIZE + MDTM. Reanuda con REST (o APPE)
    y comprueba que el servidor no lo ignore. Reconecta solo tras un corte."""

    kind = "ftp"
    remote = True

    def __init__(self, info, timeout=30, create=True, dry=False):
        import ftplib
        self.ftplib = ftplib
        self.info, self.timeout = info, timeout
        self.conn = None
        self.feats = set()
        self._made = set()
        self.rest_ok = True
        self._connect()
        path = info["path"].rstrip("/")
        if not path:
            path = self._op(lambda c: c.pwd()).rstrip("/")
        self.base = path

    # --- conexion
    def _connect(self):
        i, ftplib = self.info, self.ftplib
        port = self.port = i["port"] or (990 if i["scheme"] == "ftps" else 21)
        try:
            if i["scheme"] in ("ftps", "ftpes"):
                import ssl
                ReuseTLS, ImplicitTLS = _ftp_classes()
                ctx = ssl.create_default_context()
                conn = (ImplicitTLS if i["scheme"] == "ftps" else ReuseTLS)(context=ctx)
                conn.connect(i["host"], port, timeout=self.timeout)
                conn.login(i["user"] or "anonymous", i["pw"] or "")
                conn.prot_p()
            else:
                conn = ftplib.FTP()
                conn.connect(i["host"], port, timeout=self.timeout)
                conn.login(i["user"] or "anonymous", i["pw"] or "")
        except ftplib.error_perm as e:
            raise RemoteError(f"FTP: el servidor rechazo el inicio de sesion: {e}") from None
        except (OSError, EOFError, ftplib.Error) as e:
            raise RemoteError(f"FTP: no se pudo conectar a {i['host']}:{port}: {e}",
                              transient=True) from None
        try:
            feat = conn.sendcmd("FEAT")
            self.feats = {ln.strip().split()[0].upper() for ln in feat.splitlines()[1:-1]
                          if ln.strip()}
        except (ftplib.Error, OSError, EOFError):
            self.feats = set()
        if "UTF8" in self.feats:
            try:
                conn.sendcmd("OPTS UTF8 ON")
            except (ftplib.Error, OSError, EOFError):
                pass
        try:
            conn.voidcmd("TYPE I")          # SIZE en binario (hay servidores que lo exigen)
        except (ftplib.Error, OSError, EOFError):
            pass
        self.conn = conn

    def clone(self):
        """Otra conexion al mismo servidor (archivos en paralelo). Las
        carpetas ya creadas se comparten. Falla si el servidor no admite
        otra conexion (limite por usuario o por equipo)."""
        c = copy.copy(self)
        c.conn = None
        c._connect()
        return c

    def _op(self, fn):
        """Ejecuta fn(conexion). Un corte (o una respuesta 4xx temporal)
        reconecta y reintenta UNA vez; si persiste, error transitorio (el
        archivo se reintenta con la politica --max-retries)."""
        ftplib = self.ftplib
        for attempt in (1, 2):
            try:
                if self.conn is None:
                    self._connect()
                return fn(self.conn)
            except ftplib.error_perm:
                raise
            except (ftplib.error_temp, ftplib.error_reply, ftplib.error_proto,
                    OSError, EOFError) as e:
                self._drop()
                if attempt == 2:
                    raise RemoteError(f"FTP: {e}", transient=True) from None

    def _p(self, rel):
        rel = rel.replace("\\", "/").strip("/")
        return f"{self.base}/{rel}" if rel else (self.base or "/")

    # --- metadatos
    def stat(self, rel):
        p = self._p(rel)
        ftplib = self.ftplib
        if "MLST" in self.feats:
            try:
                resp = self._op(lambda c: c.sendcmd(f"MLST {p}"))
            except ftplib.error_perm:
                return None
            for ln in resp.splitlines()[1:-1]:
                facts = self._facts(ln.strip().split(" ", 1)[0])
                t = facts.get("type", "")
                if t in ("dir", "cdir", "pdir"):
                    return RStat(None, is_dir=True)
                size = facts.get("size")
                mt = _ftp_mtime(facts.get("modify"))
                return RStat(int(size) if size and size.isdigit() else None, mt,
                             facts.get("modify"))
            return None
        try:
            size = self._op(lambda c: c.size(p))
        except ftplib.error_perm as e:
            if self._isdir(p):
                return RStat(None, is_dir=True)
            if str(e).startswith("550"):
                return None
            raise RemoteError(f"FTP: SIZE {rel}: {e} (el servidor no implementa SIZE?)") from None
        if size is None:
            return None
        mt = tag = None
        if "MDTM" in self.feats:
            try:
                resp = self._op(lambda c: c.sendcmd(f"MDTM {p}"))
                tag = resp[4:].strip()
                mt = _ftp_mtime(tag)
            except (ftplib.error_perm, RemoteError):
                pass                        # sin fecha: se compara por tamano
        return RStat(size, mt, tag)

    @staticmethod
    def _facts(text):
        out = {}
        for item in text.split(";"):
            if "=" in item:
                k, v = item.split("=", 1)
                out[k.strip().lower()] = v.strip()
        return out

    def _isdir(self, p):
        try:
            self._op(lambda c: c.cwd(p))
            return True
        except (self.ftplib.error_perm, RemoteError):
            return False

    def list_dir(self, rel, strict=False):
        """[(nombre, 'dir'|'file'|'other', tamano, mtime_ns, etiqueta)].
        strict: la carpeta existe (viene de otro listado): si no se puede
        listar es un ERROR, no una carpeta vacia."""
        p = self._p(rel)
        ftplib = self.ftplib
        out = []
        if "MLST" in self.feats:
            try:
                items = self._op(lambda c: list(c.mlsd(p, ["type", "size", "modify"])))
            except ftplib.error_perm as e:
                if strict:
                    raise RemoteError(f"FTP: no se puede listar {rel or '/'}: {e}",
                                      transient=str(e)[:1] == "4") from None
                return []
            for name, facts in items:
                t = (facts.get("type") or "").lower()
                if t in ("cdir", "pdir") or name in (".", ".."):
                    continue
                if t == "dir":
                    out.append((name, "dir", None, None, None))
                elif t == "file":
                    sz = facts.get("size")
                    out.append((name, "file", int(sz) if sz and sz.isdigit() else None,
                                _ftp_mtime(facts.get("modify")), facts.get("modify")))
                else:
                    out.append((name, "other", None, None, None))
            return out
        try:
            names = self._op(lambda c: c.nlst(p))
        except ftplib.error_perm as e:
            if str(e)[:3] in ("550", "450") and not strict:
                return []
            raise RemoteError(f"FTP: NLST {rel or '/'}: {e}",
                              transient=str(e)[:1] == "4") from None
        for raw_name in names:
            n = raw_name.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
            if not n or n in (".", ".."):
                continue
            child = f"{rel}/{n}" if rel else n
            st = self.stat(child)
            if st is None:
                st = self.stat(child)       # un fallo puntual: segunda oportunidad
            if st is None:
                # aparece en el listado pero no se puede consultar: se deja
                # como 'otro' (el espejo no tocara su copia en el destino)
                out.append((n, "other", None, None, None))
                continue
            if st.is_dir:
                out.append((n, "dir", None, None, None))
            else:
                out.append((n, "file", st.size, st.mtime, st.tag))
        return out

    # --- contenido
    def open_read(self, rel, offset=0):
        p = self._p(rel)
        ftplib = self.ftplib

        def start(c):
            # REST SIEMPRE (tambien REST 0): algunos servidores recuerdan la
            # posicion de una transferencia cancelada y la aplican a la
            # siguiente descarga.
            try:
                return c.transfercmd(f"RETR {p}", rest=offset)
            except ftplib.error_perm as e:
                if offset == 0 and str(e)[:3] in ("500", "501", "502", "504"):
                    return c.transfercmd(f"RETR {p}")
                raise
        try:
            sock = self._op(start)
        except ftplib.error_perm as e:
            raise RemoteError(f"FTP: RETR {rel}: {e}") from None
        conn = self.conn

        def done(complete):
            try:
                if hasattr(sock, "unwrap") and complete:
                    try:
                        sock.unwrap()
                    except (OSError, ValueError):
                        pass
                sock.close()
                conn.voidresp()
            except ftplib.error_temp as e:
                # 426/451 "transferencia cancelada" tras cerrar a proposito:
                # la conexion de control sigue bien.
                if complete or not str(e)[:3] in ("426", "451", "450"):
                    self._drop()
                    if complete:
                        raise RemoteError(f"FTP: la descarga de {rel} no termino bien",
                                          transient=True) from None
            except (ftplib.Error, OSError, EOFError):
                self._drop()
                if complete:
                    raise RemoteError(f"FTP: la descarga de {rel} no termino bien",
                                      transient=True) from None
        return _SockReader(sock.recv, done, drain=8 * 1024 * 1024)

    def read_range(self, rel, offset, n):
        with self.open_read(rel, offset) as r:
            return read_exact(r, n)

    def open_write(self, rel, offset=0, total=None, mtime=None, rest=False):
        """STOR desde 'offset'. rest=True: reescribir EN SU SITIO (delta); si
        el servidor no admite REST es un error (nunca se anade al final). Sin
        rest, continuar una subida: si no hay REST se usa APPE, pero solo si
        el parcial mide exactamente 'offset'."""
        p = self._p(rel)
        ftplib = self.ftplib
        if (offset or rest) and not self.rest_ok:
            raise _no_rest_error()
        appe_ok = {"v": None}
        if offset and not rest:
            st = self.stat(rel)
            appe_ok["v"] = st is not None and st.size == offset

        def start(c):
            if offset or rest:
                try:
                    return c.transfercmd(f"STOR {p}", rest=offset)
                except ftplib.error_perm:
                    self.rest_ok = False
                    if rest or not appe_ok["v"]:
                        raise _no_rest_error() from None
                    return c.transfercmd(f"APPE {p}")   # justo al final del parcial
            return c.transfercmd(f"STOR {p}")
        try:
            sock = self._op(start)
        except ftplib.error_perm as e:
            raise RemoteError(f"FTP: STOR {rel}: {e}") from None
        conn = self.conn

        def send(b):
            try:
                sock.sendall(b)
            except OSError as e:
                self._drop()
                raise RemoteError(f"FTP: subida de {rel} cortada: {e}", transient=True) from None

        def abort():
            # Ctrl+C o error a mitad: cerrar sin esperar respuestas (el
            # servidor no contesta mientras la transferencia sigue abierta)
            try:
                sock.close()
            except OSError:
                pass
            self._drop()

        def done():
            try:
                if hasattr(sock, "unwrap"):
                    try:
                        sock.unwrap()
                    except (OSError, ValueError):
                        pass
                sock.close()
                conn.voidresp()
            except (ftplib.Error, OSError, EOFError) as e:
                self._drop()
                raise RemoteError(f"FTP: la subida de {rel} no termino bien: {e}",
                                  transient=True) from None
        return _SockWriter(send, done, abort)

    @property
    def can_resume_write(self):
        return self.rest_ok is not False

    @property
    def dates_reliable(self):
        return "MFMT" in self.feats

    def patch(self, rel, offset, data, total):
        """Reescribe un bloque en su sitio (REST + STOR, tambien REST 0).
        True si el archivo sigue entero; False si el servidor lo recorto
        justo detras del bloque (el que llama sigue subiendo desde ahi).
        Se comprueba que el bloque quedo DONDE debia (se relee su final): un
        servidor que ignore la posicion no puede corromper el archivo."""
        with self.open_write(rel, offset, rest=True) as w:
            w.write(data)
        k = min(len(data), 65536)
        try:
            back = self.read_range(rel, offset + len(data) - k, k)
        except RemoteError:
            back = None
        if back != bytes(data[len(data) - k:]):
            self.rest_ok = False
            err = RemoteError("FTP: el servidor no reescribio el bloque en su sitio "
                              "(REST)", transient=False)
            err.no_rest = True
            raise err
        st = self.stat(rel)
        return st is not None and st.size == total

    def read_small(self, rel):
        buf = []
        try:
            self._op(lambda c: (buf.clear(), c.retrbinary(f"RETR {self._p(rel)}",
                                                          buf.append)))
        except self.ftplib.error_perm:
            return None
        except RemoteError as e:
            if e.transient:              # un corte no es "no esta"
                raise
            return None
        return b"".join(buf)

    def write_small(self, rel, data):
        import io
        try:
            self._op(lambda c: c.storbinary(f"STOR {self._p(rel)}", io.BytesIO(data)))
        except self.ftplib.error_perm as e:
            raise RemoteError(f"FTP: STOR {rel}: {e}") from None

    # --- estructura
    def _rename(self, a, b):
        self._op(lambda c: c.rename(self._p(a), self._p(b)))

    def rename(self, a, b):
        try:
            self._rename(a, b)
        except self.ftplib.error_perm as e:
            raise RemoteError(f"FTP: no se pudo renombrar {a} -> {b}: {e}") from None

    def publish(self, part, rel):
        """Renombra el parcial al nombre final sin dejar un hueco sin archivo:
        si el servidor no sobrescribe al renombrar, el anterior se aparta y
        solo se borra cuando el nuevo ya esta en su sitio."""
        ftplib = self.ftplib
        try:
            self._rename(part, rel)
            return
        except ftplib.error_perm as e:
            if self.stat(rel) is None:
                raise RemoteError(f"FTP: no se pudo publicar {rel}: {e}") from None
        old = rel + ".cpyold"
        self.remove(old)
        self.rename(rel, old)
        try:
            self.rename(part, rel)
        except RemoteError:
            try:
                self.rename(old, rel)
            except RemoteError:
                pass
            raise
        self.remove(old)

    def remove(self, rel, strict=False):
        """Borra un archivo. strict: un fallo es un error (salvo que no
        exista); sin strict se ignora (limpiezas internas)."""
        try:
            self._op(lambda c: c.delete(self._p(rel)))
        except (self.ftplib.error_perm, RemoteError) as e:
            if strict and self.stat(rel) is not None:
                raise RemoteError(f"FTP: no se pudo borrar {rel}: {e}") from None

    def rmtree(self, rel):
        for name, kind, _s, _m, _t in self.list_dir(rel):
            child = f"{rel}/{name}"
            if kind == "dir":
                self.rmtree(child)
            else:
                self.remove(child)
        try:
            self._op(lambda c: c.rmd(self._p(rel)))
        except self.ftplib.error_perm:
            pass

    def makedirs(self, rel):
        rel = rel.replace("\\", "/").strip("/")
        if not rel:
            return
        cur = ""
        for part in rel.split("/"):
            cur = f"{cur}/{part}" if cur else part
            if cur in self._made:
                continue
            p = self._p(cur)
            try:
                self._op(lambda c: c.mkd(p))
            except self.ftplib.error_perm as e:
                if not self._isdir(p):
                    raise RemoteError(f"FTP: no se pudo crear {cur}: {e}") from None
            self._made.add(cur)

    def ensure_base(self):
        """Crea la carpeta de la URL (destino)."""
        cur = ""
        for part in self.base.strip("/").split("/"):
            if not part:
                continue
            cur += "/" + part
            try:
                self._op(lambda c: c.mkd(cur))
            except self.ftplib.error_perm:
                pass

    def set_mtime(self, rel, mtime_ns):
        if "MFMT" not in self.feats or mtime_ns is None:
            return False
        import datetime
        try:
            stamp = (datetime.datetime(1970, 1, 1) + datetime.timedelta(
                seconds=mtime_ns // 1_000_000_000)).strftime("%Y%m%d%H%M%S")
        except (OverflowError, ValueError):
            return False
        try:
            self._op(lambda c: c.sendcmd(f"MFMT {stamp} {self._p(rel)}"))
            return True
        except (self.ftplib.Error, RemoteError):
            return False

    def close(self):
        c, self.conn = self.conn, None
        if c is not None:
            try:
                c.quit()
            except Exception:
                try:
                    c.close()
                except Exception:
                    pass


class DAVEnd(_NetEnd):
    """Cliente WebDAV con http.client (stdlib).

    PROPFIND (tamano, fecha, ETag) para listar y comparar, MKCOL para
    carpetas, PUT + MOVE para publicar, GET con Range para reanudar
    descargas. Subidas reanudables y --delta con la actualizacion parcial
    (PATCH con X-Update-Range o PUT con Content-Range) cuando el servidor la
    admite; si no, la subida de un archivo es entera (limitacion del
    protocolo). La fecha del archivo se conserva si el servidor entiende la
    cabecera X-OC-MTime."""

    kind = "dav"
    remote = True
    _PF = (b'<?xml version="1.0"?><D:propfind xmlns:D="DAV:"><D:prop>'
           b"<D:resourcetype/><D:getcontentlength/><D:getlastmodified/>"
           b"<D:getetag/></D:prop></D:propfind>")

    def __init__(self, info, timeout=30, create=True, dry=False):
        import http.client
        self.http = http.client
        self.info, self.timeout = info, timeout
        self.https = info["scheme"] in ("webdavs", "davs")
        self.port = info["port"] or (443 if self.https else 80)
        h = info["host"]
        self.hosthdr = f"[{h}]" if ":" in h else h
        self.origin = ("https" if self.https else "http") + "://" + self.hosthdr + (
            f":{info['port']}" if info["port"] else "")
        self.base = info["path"].rstrip("/")
        self.conn = None
        self.partial = None            # None = sin comprobar; "sabre"/"range"/""
        self._made = set()

    def _connect(self):
        i = self.info
        if self.https:
            import ssl
            self.conn = self.http.HTTPSConnection(
                i["host"], self.port, timeout=self.timeout,
                context=ssl.create_default_context(), blocksize=1 << 20)
        else:
            self.conn = self.http.HTTPConnection(i["host"], self.port,
                                                 timeout=self.timeout,
                                                 blocksize=1 << 20)

    def clone(self):
        """Otra conexion al mismo servidor (archivos en paralelo); las
        carpetas ya creadas se comparten."""
        c = copy.copy(self)
        c.conn = None
        return c

    def _path(self, rel):
        segs = [s for s in (self.base + "/" + rel.replace("\\", "/")).split("/") if s]
        return "/" + "/".join(urllib.parse.quote(s, safe="") for s in segs)

    def _headers(self, extra=None):
        h = {"Host": self.hosthdr + (f":{self.info['port']}" if self.info["port"] else "")}
        if self.info["user"]:
            tok = base64.b64encode(
                f"{self.info['user']}:{self.info['pw'] or ''}".encode()).decode()
            h["Authorization"] = "Basic " + tok
        if extra:
            h.update(extra)
        return h

    def _request(self, method, rel, body=None, headers=None, raw_path=None,
                 stream=False):
        """(estado, cabeceras, datos | respuesta). Reintenta UNA vez si la
        conexion se cae o el servidor da 408/429/5xx (solo si el cuerpo se
        puede reenviar). Redirecciones: solo al mismo servidor (las
        credenciales nunca van a otro)."""
        path = raw_path or self._path(rel)
        for attempt in (1, 2):
            redirects = 0
            while True:
                try:
                    if self.conn is None:
                        self._connect()
                    self.conn.request(method, path, body=body,
                                      headers=self._headers(headers))
                    r = self.conn.getresponse()
                except (OSError, self.http.HTTPException) as e:
                    self._drop()
                    if attempt == 2 or not isinstance(body, (bytes, type(None))):
                        raise RemoteError(f"WebDAV: {method} {rel}: {e}",
                                          transient=True) from None
                    break
                if r.status in (301, 302, 307, 308) and redirects < 3:
                    loc = r.getheader("Location") or ""
                    r.read()
                    u = urllib.parse.urlsplit(loc)
                    if u.netloc and (u.scheme + "://" + u.netloc).lower() != self.origin.lower():
                        raise RemoteError(f"WebDAV: el servidor redirige a otro sitio "
                                          f"({u.scheme}://{u.hostname}); no se sigue")
                    path = urllib.parse.urlunsplit(("", "", u.path, u.query, ""))
                    redirects += 1
                    continue
                if (r.status in (408, 429, 500, 502, 503, 504) and attempt == 1
                        and isinstance(body, (bytes, type(None)))
                        and method not in ("MOVE",)):
                    r.read()
                    self._drop()
                    time.sleep(1)
                    break
                if stream:
                    return r.status, r, r
                return r.status, r, r.read()
        raise RemoteError(f"WebDAV: {method} {rel}: sin respuesta", transient=True)

    # --- metadatos
    def _props(self, data, want_path):
        import xml.etree.ElementTree as ET
        from email.utils import parsedate_to_datetime
        try:
            root = ET.fromstring(data)
        except ET.ParseError as e:
            raise RemoteError(f"WebDAV: respuesta PROPFIND ilegible: {e}") from None
        out = []
        for resp in root:
            if resp.tag.rsplit("}", 1)[-1].lower() != "response":
                continue
            href = None
            props = {}
            for el in resp.iter():
                tag = el.tag.rsplit("}", 1)[-1].lower()
                if tag == "href" and href is None:
                    href = (el.text or "").strip()
                elif tag == "propstat":
                    status = "".join(x.text or "" for x in el.iter()
                                     if x.tag.rsplit("}", 1)[-1].lower() == "status")
                    if " 200 " not in status + " ":
                        continue
                    for p in el.iter():
                        ptag = p.tag.rsplit("}", 1)[-1].lower()
                        if ptag == "resourcetype":
                            props["dir"] = any(c.tag.rsplit("}", 1)[-1].lower() == "collection"
                                               for c in p)
                        elif ptag in ("getcontentlength", "getlastmodified", "getetag"):
                            props[ptag] = (p.text or "").strip()
            if not href:
                continue
            u = urllib.parse.urlsplit(href)
            if u.netloc and u.hostname and u.hostname.lower() != self.info["host"].lower():
                continue                    # href de otro servidor: se ignora
            path = urllib.parse.unquote(u.path).rstrip("/")
            size = props.get("getcontentlength")
            size = int(size) if size and size.isdigit() else None
            mt = None
            if props.get("getlastmodified"):
                try:
                    mt = _dt_ns(parsedate_to_datetime(props["getlastmodified"]))
                except (TypeError, ValueError, IndexError):
                    mt = None
            st = RStat(size, mt, props.get("getetag") or props.get("getlastmodified"),
                       bool(props.get("dir")))
            out.append((path, st))
        return out

    def stat(self, rel):
        status, _r, data = self._request(
            "PROPFIND", rel, body=self._PF,
            headers={"Depth": "0", "Content-Type": "application/xml"})
        if status == 404:
            return None
        if status != 207:
            raise RemoteError(f"WebDAV: PROPFIND {rel}: HTTP {status}",
                              transient=status >= 500)
        items = self._props(data, None)
        return items[0][1] if items else None

    def list_dir(self, rel, strict=False):
        status, _r, data = self._request(
            "PROPFIND", rel, body=self._PF,
            headers={"Depth": "1", "Content-Type": "application/xml"})
        if status == 404 and not strict:
            return []
        if status != 207:
            raise RemoteError(f"WebDAV: PROPFIND {rel}: HTTP {status}",
                              transient=status >= 500)
        me = urllib.parse.unquote(self._path(rel)).rstrip("/")
        out = []
        for path, st in self._props(data, me):
            if path == me or not path:
                continue
            parent, _sep, name = path.rpartition("/")
            if parent.rstrip("/") != me:
                continue                    # no es hijo directo: se ignora
            if st.is_dir:
                out.append((name, "dir", None, None, None))
            else:
                out.append((name, "file", st.size, st.mtime, st.tag))
        return out

    # --- contenido
    def open_read(self, rel, offset=0):
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        status, r, _ = self._request("GET", rel, headers=headers, stream=True)
        if status == 404:
            r.read()
            raise RemoteError(f"WebDAV: {rel} no existe")
        if status == 416 and offset:
            r.read()                        # pedido desde el final: nada mas
            return _SockReader(lambda n: b"", lambda complete: None)
        skip = 0
        if offset and status == 206:
            cr = r.getheader("Content-Range") or ""
            m = re.match(r"bytes (\d+)-", cr)
            if not m or int(m.group(1)) != offset:
                r.read()
                raise RemoteError(f"WebDAV: rango inesperado en {rel}: {cr!r}")
        elif offset and status == 200:
            skip = offset                   # ignoro Range: se descarta el principio
        elif status != 200:
            r.read()
            raise RemoteError(f"WebDAV: GET {rel}: HTTP {status}",
                              transient=status >= 500)
        cl = r.getheader("Content-Length") or ""
        length = int(cl) - skip if cl.isdigit() else None
        while skip:
            b = r.read(min(skip, 1 << 20))
            if not b:
                break
            skip -= len(b)

        def done(complete):
            if r.isclosed():
                return
            if not complete:
                # lectura cancelada (Ctrl+C, error, otra posicion): se cierra
                # la conexion en vez de descargar el resto del archivo
                try:
                    r.close()
                except Exception:
                    pass
                self._drop()
                return
            try:
                r.read()
            except (OSError, self.http.HTTPException):
                self._drop()
        rd = _SockReader(r.read, done)
        rd.length = length
        return rd

    def read_range(self, rel, offset, n):
        if n <= 0:
            return b""
        st, _r, data = self._request("GET", rel,
                                     headers={"Range": f"bytes={offset}-{offset + n - 1}"})
        if st == 206:
            return data[:n]
        if st == 200:
            return data[offset:offset + n]
        raise RemoteError(f"WebDAV: GET {rel}: HTTP {st}", transient=st >= 500)

    def _partial_mode(self):
        """Actualizacion parcial: 'sabre' (PATCH), 'range' (PUT con
        Content-Range) o '' (no admite: subida entera)."""
        if self.partial is None:
            mode = ""
            try:
                status, r, _ = self._request("OPTIONS", "")
                if "x-sabredav-partialupdate" in (r.getheader("Accept-Patch") or "").lower():
                    mode = "sabre"
            except RemoteError:
                pass
            if not mode:
                mode = "range" if self._probe_range() else ""
            self.partial = mode
        return self.partial

    def _probe_range(self):
        # nombre unico y que no exista: nunca se pisa un archivo del usuario
        probe = f".copyresume-probe-{os.urandom(6).hex()}.tmp"
        try:
            st0, _r, _ = self._request("HEAD", probe)
            if st0 != 404:
                return False
        except RemoteError:
            return False
        try:
            st, _r, _ = self._request("PUT", probe, body=b"ABCD")
            if st not in (200, 201, 204):
                return False
            st, _r, _ = self._request(
                "PUT", probe, body=b"EFGH",
                headers={"Content-Range": "bytes 4-7/8"})
            if st not in (200, 201, 204):
                return False
            st, _r, data = self._request("GET", probe)
            return st == 200 and data == b"ABCDEFGH"
        except RemoteError:
            return False
        finally:
            try:
                self._request("DELETE", probe)
            except RemoteError:
                pass

    @property
    def can_resume_write(self):
        return bool(self._partial_mode())

    def open_write(self, rel, offset=0, total=None, mtime=None):
        """PUT entero (offset 0) o continuacion desde offset (PATCH/rango)."""
        headers = {"Content-Type": "application/octet-stream"}
        method = "PUT"
        length = (total or 0) - offset
        if offset and total is None:
            raise RemoteError("WebDAV: no se puede continuar una subida sin conocer "
                              "el tamano total", transient=False)
        if offset:
            mode = self._partial_mode()
            if mode == "sabre":
                method = "PATCH"
                headers["Content-Type"] = "application/x-sabredav-partialupdate"
                headers["X-Update-Range"] = f"bytes={offset}-{total - 1}"
            elif mode == "range":
                headers["Content-Range"] = f"bytes {offset}-{total - 1}/{total}"
            else:
                raise RemoteError("WebDAV: el servidor no admite subidas parciales")
        elif mtime is not None:
            headers["X-OC-MTime"] = str(mtime // 1_000_000_000)
        chunked = total is None and not offset
        if chunked:
            headers["Transfer-Encoding"] = "chunked"
        else:
            headers["Content-Length"] = str(length)
        if self.conn is None:
            self._connect()
        c = self.conn
        try:
            c.putrequest(method, self._path(rel), skip_host=True,
                         skip_accept_encoding=True)
            for k, v in self._headers(headers).items():
                c.putheader(k, v)
            c.endheaders()
        except (OSError, self.http.HTTPException) as e:
            self._drop()
            raise RemoteError(f"WebDAV: {method} {rel}: {e}", transient=True) from None
        result = {}

        def send(b):
            if chunked and not b:
                return
            try:
                c.send(b"%x\r\n%s\r\n" % (len(b), bytes(b)) if chunked else b)
            except (OSError, self.http.HTTPException) as e:
                self._drop()
                raise RemoteError(f"WebDAV: subida de {rel} cortada: {e}",
                                  transient=True) from None

        def abort():
            self._drop()

        def done():
            try:
                if chunked:
                    c.send(b"0\r\n\r\n")
                r = c.getresponse()
                r.read()
            except (OSError, self.http.HTTPException) as e:
                self._drop()
                raise RemoteError(f"WebDAV: {method} {rel}: {e}", transient=True) from None
            if r.status not in (200, 201, 204):
                raise RemoteError(f"WebDAV: {method} {rel}: HTTP {r.status}",
                                  transient=r.status >= 500)
            result["mtime"] = (r.getheader("X-OC-MTime") or "").lower() == "accepted"
        w = _SockWriter(send, done, abort)
        w.result = result
        return w

    def patch(self, rel, offset, data, total):
        if offset + len(data) > total or not self._partial_mode():
            return False
        if self._partial_mode() == "sabre":
            headers = {"Content-Type": "application/x-sabredav-partialupdate",
                       "X-Update-Range": f"bytes={offset}-{offset + len(data) - 1}"}
            st, _r, _ = self._request("PATCH", rel, body=bytes(data), headers=headers)
        else:
            headers = {"Content-Range": f"bytes {offset}-{offset + len(data) - 1}/{total}"}
            st, _r, _ = self._request("PUT", rel, body=bytes(data), headers=headers)
        if st not in (200, 201, 204):
            raise RemoteError(f"WebDAV: no se pudo reescribir un bloque de {rel}: HTTP {st}",
                              transient=st >= 500)
        return True

    def read_small(self, rel):
        st, _r, data = self._request("GET", rel)
        if st >= 500:                    # un fallo del servidor no es "no esta"
            raise RemoteError(f"WebDAV: GET {rel}: HTTP {st}", transient=True)
        return data if st == 200 else None

    def write_small(self, rel, data):
        st, _r, _ = self._request("PUT", rel, body=data,
                                  headers={"Content-Type": "application/octet-stream"})
        if st not in (200, 201, 204):
            raise RemoteError(f"WebDAV: PUT {rel}: HTTP {st}", transient=st >= 500)

    # --- estructura
    def rename(self, a, b):
        st, _r, _ = self._request(
            "MOVE", a, headers={"Destination": self.origin + self._path(b),
                                "Overwrite": "T"})
        if st in (200, 201, 204):
            return True
        if st == 404 and self.stat(b) is not None and self.stat(a) is None:
            return True                     # el MOVE anterior ya se aplico
        return st

    def publish(self, part, rel):
        r = self.rename(part, rel)
        if r is True:
            return
        log(f"    aviso: MOVE no disponible (HTTP {r}); se publica con GET+PUT")
        st = self.stat(part)
        total = st.size if st else 0
        other = DAVEnd(self.info, self.timeout)
        with other.open_read(part) as src, self.open_write(rel, 0, total) as dst:
            while True:
                b = src.read(1 << 20)
                if not b:
                    break
                dst.write(b)
        other.close()
        self.remove(part)

    def remove(self, rel, strict=False):
        try:
            st, _r, _ = self._request("DELETE", rel)
        except RemoteError:
            if strict:
                raise
            return
        if strict and st not in (200, 202, 204, 404):
            raise RemoteError(f"WebDAV: DELETE {rel}: HTTP {st}", transient=st >= 500)

    def rmtree(self, rel):
        self.remove(rel)

    def makedirs(self, rel):
        rel = rel.replace("\\", "/").strip("/")
        cur = ""
        for part in [x for x in rel.split("/") if x]:
            cur = f"{cur}/{part}" if cur else part
            if cur in self._made:
                continue
            st, _r, _ = self._request("MKCOL", cur)
            if st not in (201, 405, 301):
                if st == 409:
                    raise RemoteError(f"WebDAV: MKCOL {cur}: falta la carpeta padre")
                raise RemoteError(f"WebDAV: MKCOL {cur}: HTTP {st}", transient=st >= 500)
            self._made.add(cur)

    def ensure_base(self):
        cur = ""
        for part in [x for x in self.base.split("/") if x]:
            cur += "/" + urllib.parse.quote(part, safe="")
            st, _r, _ = self._request("MKCOL", "", raw_path=cur)
            if st not in (201, 405, 301):
                raise RemoteError(f"WebDAV: no se pudo crear {urllib.parse.unquote(cur)}: "
                                  f"HTTP {st}")

    def set_mtime(self, rel, mtime_ns):
        return False

    def close(self):
        self._drop()


# ------------------------------------------- credenciales de los remotos

def smb_user(user):
    """Usuario SMB: 'DOMINIO;usuario' (forma estandar de las URL smb://) ->
    'DOMINIO\\usuario'. 'DOMINIO\\usuario' y 'usuario@dominio' se dejan."""
    if user and ";" in user:
        dom, _, u = user.partition(";")
        return f"{dom}\\{u}" if dom else u
    return user


def _read_password_file(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            line = f.readline()
    except OSError as e:
        raise RemoteError(f"no se pudo leer el archivo de clave {path}: {e}") from None
    return line.rstrip("\r\n")


def _stdin_is_console():
    """La entrada es una consola de verdad (en Windows, NUL tambien dice ser
    un terminal y getpass se quedaria esperando sin mostrar nada)."""
    if sys.stdin is None:
        return False
    try:
        if not sys.stdin.isatty():
            return False
    except (OSError, ValueError):
        return False
    if os.name != "nt":
        return True
    try:
        import ctypes
        import msvcrt
        mode = ctypes.c_uint32()
        h = msvcrt.get_osfhandle(sys.stdin.fileno())
        return bool(ctypes.windll.kernel32.GetConsoleMode(h, ctypes.byref(mode)))
    except Exception:
        return False


def resolve_credentials(info, args, side):
    """Completa usuario y clave de una URL remota sin registrarlos nunca.

    Prioridad: la propia URL > --src-*/--dst-* > --user/--password* >
    variables de entorno COPYRESUME_SRC_PASSWORD / COPYRESUME_DST_PASSWORD /
    COPYRESUME_PASSWORD > pregunta por teclado (--ask-password, o SMB con
    usuario y sin clave en una consola interactiva). side = 'src' | 'dst'."""
    info = dict(info)

    def opt(name):
        v = getattr(args, f"{side}_{name}", None)
        return v if v is not None else getattr(args, name, None)

    if not info.get("user"):
        info["user"] = opt("user")
    if info.get("pw") is None:
        # lo propio de este extremo (--src-*/--dst-*) antes que lo general:
        # la clave de un servidor nunca se manda a otro
        pw = None
        for prefix in (f"{side}_", ""):
            pw = getattr(args, f"{prefix}password", None)
            if pw is None and getattr(args, f"{prefix}password_file", None):
                pw = _read_password_file(getattr(args, f"{prefix}password_file"))
            if pw is not None:
                break
        if pw is None:
            pw = (os.environ.get(f"COPYRESUME_{side.upper()}_PASSWORD")
                  or os.environ.get("COPYRESUME_PASSWORD"))
        if pw is None and info.get("user"):
            interactive = _stdin_is_console()
            want = getattr(args, "ask_password", False) or (
                info["scheme"] == "smb" and interactive
                and getattr(args, "smb_auth", "negotiate") != "kerberos")
            if want:
                if not interactive:
                    raise RemoteError(
                        "--ask-password necesita una consola; usa "
                        "--password-file o COPYRESUME_PASSWORD")
                import getpass
                where = "origen" if side == "src" else "destino"
                pw = getpass.getpass(
                    f"Clave de {info['user']} en {info['scheme']}://"
                    f"{info['host']} ({where}): ")
        info["pw"] = pw
    return info


def describe_url(info):
    """URL sin usuario ni clave (para mensajes y registros)."""
    host = info["host"]
    if ":" in host:
        host = f"[{host}]"
    port = f":{info['port']}" if info.get("port") else ""
    return f"{info['scheme']}://{host}{port}{info['path']}"


# ------------------------------------------------- SMB (smbprotocol)

_SMB_NOT_FOUND = ("STATUS_OBJECT_NAME_NOT_FOUND", "STATUS_OBJECT_PATH_NOT_FOUND",
                  "STATUS_NO_SUCH_FILE", "STATUS_NOT_FOUND")
_SMB_DENIED = ("STATUS_ACCESS_DENIED", "STATUS_PRIVILEGE_NOT_HELD",
               "STATUS_CANNOT_DELETE", "STATUS_MEDIA_WRITE_PROTECTED")
_SMB_AUTH = ("STATUS_LOGON_FAILURE", "STATUS_WRONG_PASSWORD",
             "STATUS_PASSWORD_EXPIRED", "STATUS_ACCOUNT_DISABLED",
             "STATUS_ACCOUNT_LOCKED_OUT", "STATUS_ACCOUNT_RESTRICTION",
             "STATUS_INVALID_LOGON_HOURS", "STATUS_PASSWORD_MUST_CHANGE",
             "STATUS_NO_SUCH_USER", "STATUS_ACCOUNT_EXPIRED",
             "STATUS_LOGON_TYPE_NOT_GRANTED", "STATUS_TRUSTED_RELATIONSHIP_FAILURE")
_SMB_TRANSIENT = ("STATUS_NETWORK_NAME_DELETED", "STATUS_USER_SESSION_DELETED",
                  "STATUS_NETWORK_SESSION_EXPIRED", "STATUS_IO_TIMEOUT",
                  "STATUS_INSUFFICIENT_RESOURCES", "STATUS_INSUFF_SERVER_RESOURCES",
                  "STATUS_REQUEST_NOT_ACCEPTED", "STATUS_CONNECTION_DISCONNECTED",
                  "STATUS_CONNECTION_RESET", "STATUS_FILE_CLOSED",
                  "STATUS_DELETE_PENDING", "STATUS_UNEXPECTED_NETWORK_ERROR",
                  "STATUS_NETWORK_UNREACHABLE", "STATUS_HOST_UNREACHABLE",
                  "STATUS_PIPE_BROKEN", "STATUS_PIPE_DISCONNECTED",
                  "STATUS_NETWORK_NAME_DELETED", "STATUS_SMB_BAD_TID",
                  # fallo interno puntual del servidor (Samba con mucha carga):
                  # se reintenta con la politica normal
                  "STATUS_INTERNAL_ERROR",
                  "STATUS_INVALID_HANDLE")


class _RemoteFile(_Closing):
    """Envuelve el archivo de un cliente remoto para traducir sus errores a
    OSError del motor (y detectar cortes de conexion)."""

    def __init__(self, fs, f, path, gen):
        self._fs, self._f, self._path, self._gen = fs, f, path, gen

    def _w(self, fn, *a):
        watch = getattr(self._fs, "_watch_begin", None)
        if watch is not None:
            n = a[0] if a and isinstance(a[0], int) else (
                len(a[0]) if a and isinstance(a[0], (bytes, bytearray, memoryview)) else 0)
            watch(self._gen[0], max(0, n))
        try:
            return fn(*a)
        except Exception as e:
            raise self._fs._translate(e, self._path, self._gen) from None
        finally:
            if watch is not None:
                self._fs._watch_end()

    def read(self, n=-1):
        return self._w(self._f.read, n)

    def readline(self, limit=-1):
        if limit is None or limit < 0:
            return self._w(self._f.readline)
        return self._w(self._f.readline, limit)

    def write(self, b):
        return self._w(self._f.write, b)

    def seek(self, off, whence=0):
        return self._w(self._f.seek, off, whence)

    def tell(self):
        return self._w(self._f.tell)

    def flush(self):
        return self._w(self._f.flush)

    def truncate(self, n=None):
        return self._w(self._f.truncate, n)

    def close(self):
        return self._w(self._f.close)

    def _abandon(self):
        try:
            self._f.close()
        except Exception:
            pass


class _RemoteFS:
    """Lo que comparten smb://, sftp:// y FTP/WebDAV: rutas con / y todo lo
    demas sale de stat()."""
    remote = True
    case_insensitive = False

    def join(self, a, *p):
        return posixpath.join(a, *[x.replace("\\", "/") for x in p])

    def basename(self, p):
        return posixpath.basename(p.rstrip("/"))

    def is_network(self, p):
        return True

    def exists(self, p):
        try:
            self.stat(p)
            return True
        except FileNotFoundError:
            return False

    def isfile(self, p):
        try:
            return statmod.S_ISREG(self.stat(p).st_mode)
        except FileNotFoundError:
            return False

    def isdir(self, p):
        try:
            return statmod.S_ISDIR(self.stat(p).st_mode)
        except FileNotFoundError:
            return False

    def islink(self, p):
        return False

    def getsize(self, p):
        return self.stat(p).st_size

    def free_space(self, p):
        return None


class _SMBCache(dict):
    """Las conexiones SMB de un hilo (en la practica, una). gen sube con cada
    corte. prev: una sesion que se perdio en un corte; el servidor la cierra
    al abrir la nueva (PreviousSessionId, lo mismo que hace Windows). since y
    seen: cuando se conecto y la ultima vez que contesto."""
    gen = prev = since = seen = 0
    ready = False

    def __init__(self, fs):
        super().__init__()
        self.fs = fs

    def __setitem__(self, key, conn):
        old = self.get(key)              # (la libreria reconecta por su cuenta)
        if old:
            self.fs.drops += 1
        prev = next(iter(old.session_table), 0) if old else self.prev
        super().__setitem__(key, conn)
        self.since = self.seen = time.monotonic()
        fs, receive = self.fs, conn.receive

        def receive_seen(*a, **kw):
            # toda espera de una respuesta, vigilada (leer una carpeta no pasa
            # por _call), y cada respuesta renueva el plazo
            me = threading.get_ident()
            rec = fs._busy.get(me)
            if rec is None:
                fs._watch_begin(self)
            try:
                r = receive(*a, **kw)
            finally:
                if rec is None:
                    fs._watch_end()
            self.seen = now = time.monotonic()
            if rec is not None and me in fs._busy:
                fs._busy[me] = max(rec[0], now + fs.io_timeout), rec[1]
            return r
        conn.receive = receive_seen
        if prev:
            send = conn.send

            def send_prev(message, *a, **kw):
                if "previous_session_id" in message.fields:
                    message["previous_session_id"] = prev
                return send(message, *a, **kw)
            conn.send = send_prev


class SMBVFS(_RemoteFS):
    """smb:// (y smb2://, smb3://) con smbprotocol/smbclient, libreria
    EXTERNA y opcional.

    Abre su PROPIA conexion con las credenciales indicadas (URL, opciones,
    variable de entorno o pregunta): no usa la sesion de Windows, ni las
    unidades mapeadas, ni las credenciales guardadas, asi que funciona aunque
    Windows no este autenticado en ese recurso, o lo este con OTRO usuario
    (sin el error 1219 de Windows). En Windows, Linux y macOS por igual.
    Sin usuario: Kerberos/inicio de sesion integrado si el sistema lo tiene.

    Rutas internas: //servidor/RECURSO/carpeta/archivo (con /)."""
    # la raiz de un recurso (smb://nas/copias) es la carpeta que el usuario
    # eligio, como \\nas\copias: --mirror la admite
    SHARE_ROOT_OK = True
    scheme = "smb"
    drops = 0                       # conexiones perdidas
    case_insensitive = True
    WRITE_CHUNK = 4 * 1024 * 1024

    def __init__(self, info, timeout=30, opts=None):
        try:
            import smbclient
            import smbclient.shutil as smbshutil
            import smbprotocol.exceptions as smbexc
            from smbprotocol.header import NtStatus
        except ImportError:
            raise RemoteError(
                "el protocolo smb:// (y smb2://, smb3://) necesita la "
                "libreria 'smbprotocol', que no esta instalada en este "
                "Python. Instala con: python -m pip install smbprotocol "
                "(o python3 -m pip install smbprotocol)") from None
        self.smb, self.smbshutil, self.X = smbclient, smbshutil, smbexc
        self._status_names = {v: k for k, v in vars(NtStatus).items()
                              if k.startswith("STATUS_")}
        opts = opts or {}
        self.info = info
        self.host = info["host"]
        self.port = info["port"] or 445
        path = info["path"].strip("/")
        if not path:
            raise RemoteError(
                "falta el recurso (share) en la URL; usa "
                "smb://usuario@servidor/RECURSO/ruta")
        share, _, rest = path.partition("/")
        self.share = share
        self.root = f"//{self.host}/{share}"
        rest = rest.strip("/")
        self.base = f"{self.root}/{rest}" if rest else self.root
        # Una conexion SMB POR HILO: cada bloque en paralelo viaja por su
        # propio TCP (mas rapido con latencia alta), los creditos SMB no se
        # agotan entre hilos y un corte solo afecta al hilo que lo sufre.
        self._lock = threading.Lock()
        self._tls = threading.local()
        self._conns = []                 # [(hilo, cache)] para cerrarlas
        self._lost = []                  # sesiones perdidas en un corte
        # Vigilancia: smbprotocol espera una respuesta sin limite; si una
        # operacion lleva demasiado sin terminar (servidor colgado, red
        # congelada) se cierra la conexion de ese hilo y se reintenta.
        self.io_timeout = max(4 * (timeout or 30), 120)
        self._busy = {}
        self._wd = None
        self._closed = False
        user = smb_user(info.get("user"))
        self.kw = {"username": user or None,
                   "password": info.get("pw") if user else None,
                   "port": self.port,
                   "connection_timeout": timeout,
                   "auth_protocol": opts.get("auth") or "negotiate"}
        if opts.get("encrypt"):
            self.kw["encrypt"] = True
        _quiet_libs()
        self._connect()
        st = self.stat(self.root)
        if not statmod.S_ISDIR(st.st_mode):
            raise RemoteError(f"SMB: {self.display(self.root)} no es un recurso (carpeta)")

    # --- conexion y errores
    def _state(self):
        """La cache de conexiones de ESTE hilo."""
        t = self._tls
        if getattr(t, "cache", None) is None:
            # Un hilo nuevo se queda la conexion (ya abierta y con la sesion
            # iniciada) de un hilo que termino, en vez de abrir otra: cada
            # archivo tiene sus propios hilos, y abrir conexion e iniciar
            # sesion son varios viajes de ida y vuelta (medido: 300 archivos
            # pequenos abrian 330 conexiones).
            with self._lock:
                keep, spare = [], []
                for th, cache in self._conns:
                    if th() is not None:              # su hilo sigue vivo
                        keep.append((th, cache))
                    elif cache:
                        spare.append((th, cache))     # libre y aun abierta
                t.cache = spare.pop()[1] if spare else _SMBCache(self)
                for _th, cache in spare[SMB_SPARE_CONNS:]:
                    _close_smb_cache(cache)           # demasiadas libres
                keep.extend(spare[:SMB_SPARE_CONNS])
                keep.append((_thread_alive_ref(), t.cache))
                self._conns = keep
        return t.cache

    def _connect(self, cache=None):
        if cache is None:
            cache = self._state()
        if cache.ready:
            return cache
        with self._lock:
            cache.prev = self._lost.pop() if self._lost else 0
        self._watch_begin(cache)
        try:
            self.smb.register_session(self.host, connection_cache=cache, **self.kw)
        except Exception as e:
            if cache.prev:
                with self._lock:
                    self._lost.append(cache.prev)
            err = self._translate(e, self.root, (cache, cache.gen))
            if isinstance(err, PermissionError) or not is_transient_io_error(err):
                raise RemoteError(f"SMB: {getattr(err, 'strerror', None) or err}") from None
            raise err from None
        finally:
            self._watch_end()
        cache.ready, cache.prev = True, 0
        return cache

    def up_since(self):
        """Desde cuando es seguro que el servidor no se ha reiniciado: desde
        que se abrio la conexion de este hilo (que acaba de usarse) o, si
        otra contestaba ya antes y aun despues de eso, desde que se abrio esa."""
        t = self._state().since
        with self._lock:
            for c in sorted((c for _th, c in self._conns), key=lambda c: -c.since):
                if c.since < t <= c.seen:
                    t = c.since
        return t

    def _reset(self, tok):
        """Tira la conexion (cache, gen) tras un corte; la siguiente operacion
        reconecta. Sin esperas: el socket ya esta muerto. El servidor puede no
        saberlo y seguir con esa sesion abierta: se apunta para cerrarla."""
        cache, gen = tok
        with self._lock:
            if gen != cache.gen:
                return
            cache.gen += 1
            cache.ready = False
            self.drops += 1
            NET_CUT.set()
            self._lost += [sid for conn in cache.values() for sid in conn.session_table]
        _close_smb_cache(cache)

    def _status(self, e):
        st = getattr(e, "ntstatus", None)
        if st is None:
            st = getattr(e, "status", None)
        return self._status_names.get(st, "") if st is not None else ""

    def _translate(self, e, path, tok):
        X = self.X
        name = self._status(e)
        where = self.display(path)
        if name in _SMB_NOT_FOUND or name == "STATUS_BAD_NETWORK_NAME":
            err = FileNotFoundError(errno.ENOENT, f"no existe en el servidor: {where}")
            if name not in _SMB_NOT_FOUND:
                # el recurso entero (un NAS que aun arranca): como en una ruta
                # UNC, no es que falte ese archivo
                err.winerror = 67
            return err
        if name == "STATUS_OBJECT_NAME_COLLISION":
            return FileExistsError(errno.EEXIST, f"ya existe: {where}")
        if name == "STATUS_DELETE_PENDING":
            return OSError(errno.EBUSY, f"el servidor aun no ha terminado de borrarlo "
                           f"(lo tiene abierto una sesion anterior): {where}")
        if name == "STATUS_SHARING_VIOLATION":
            return PermissionError(errno.EACCES, f"archivo en uso en el servidor "
                                   f"(otro programa lo tiene abierto): {where}")
        if name in _SMB_AUTH or isinstance(e, X.SMBAuthenticationError) or (
                type(e).__module__.startswith("spnego")):
            return PermissionError(
                errno.EACCES, f"el servidor SMB rechazo las credenciales "
                f"({name or type(e).__name__}); revisa usuario, dominio y clave")
        if name in _SMB_DENIED:
            return PermissionError(errno.EACCES, f"acceso denegado en el servidor: {where}")
        if name in ("STATUS_DISK_FULL", "STATUS_QUOTA_EXCEEDED"):
            return OSError(errno.ENOSPC, f"sin espacio en el servidor: {where}")
        if name == "STATUS_FILE_IS_A_DIRECTORY":
            return IsADirectoryError(errno.EISDIR, f"es una carpeta: {where}")
        if name == "STATUS_NOT_A_DIRECTORY":
            return NotADirectoryError(errno.ENOTDIR, f"no es una carpeta: {where}")
        if name == "STATUS_DIRECTORY_NOT_EMPTY":
            return OSError(errno.ENOTEMPTY, f"carpeta no vacia: {where}")
        if name in ("STATUS_OBJECT_NAME_INVALID", "STATUS_OBJECT_PATH_SYNTAX_BAD"):
            return OSError(errno.EINVAL, f"nombre no valido en el servidor SMB "
                           f"(evita : * ? \" < > | y espacios/puntos finales): {where}")
        transient = (name in _SMB_TRANSIENT
                     or isinstance(e, (X.SMBConnectionClosed, ConnectionError,
                                       socket.timeout, TimeoutError, EOFError))
                     or getattr(e, "winerror", None) in (10038, 10053, 10054, 10058)
                     # EBADF: el socket ya cerrado (conexion caida o cortada
                     # por el vigilante); en Windows es 10038, ya incluido
                     or getattr(e, "errno", None) in (errno.ENOTSOCK, errno.EPIPE,
                                                      errno.ESHUTDOWN, errno.ECONNABORTED,
                                                      errno.EBADF)
                     or (isinstance(e, X.SMBException)
                         and not isinstance(e, (X.SMBResponseException,
                                                X.SMBOSError,
                                                X.SMBAuthenticationError,
                                                X.SMBUnsupportedFeature)))
                     or (isinstance(e, OSError) and not isinstance(e, X.SMBOSError)
                         and is_transient_io_error(e))
                     # al (re)conectar, smbprotocol envuelve el error de red
                     # en un ValueError ("Failed to connect to...")
                     or (isinstance(e, ValueError)
                         and (isinstance(e.__cause__, OSError)
                              or "closed" in str(e).lower())))
        if transient:
            self._reset(tok)
            return OSError(errno.ECONNRESET,
                           f"sin conexion SMB con {self.host} ({e or type(e).__name__})")
        if isinstance(e, OSError) and not isinstance(e, X.SMBOSError) and e.errno:
            return e
        return OSError(errno.EPROTO, f"SMB {where}: {e}")

    def _watch_begin(self, cache, nbytes=0):
        # plazo segun lo que se mueve: una escritura de 4 MB por un enlace
        # muy lento puede tardar mas que el plazo fijo (minimo 16 KB/s)
        allowed = max(self.io_timeout, nbytes / 16384.0)
        rec = (time.monotonic() + allowed, cache)
        with self._lock:
            self._busy[threading.get_ident()] = rec
            if self._wd is None:
                self._wd = threading.Thread(target=self._watchdog, daemon=True)
                self._wd.start()

    def _watch_end(self):
        with self._lock:
            self._busy.pop(threading.get_ident(), None)

    def _watchdog(self):
        while not self._closed:
            time.sleep(2)
            now = time.monotonic()
            with self._lock:
                stuck = [(k, c) for k, (until, c) in self._busy.items()
                         if now > until]
                for k, _c in stuck:
                    self._busy.pop(k, None)
            for _k, cache in stuck:
                for conn in list(cache.values()):
                    # directamente sobre el socket (sin el cerrojo de la
                    # libreria, que tiene cogido el hilo atascado en send):
                    # su espera termina en error y se reintenta
                    sock = getattr(getattr(conn, "transport", None), "_sock", None)
                    try:
                        if sock is not None:
                            sock.shutdown(socket.SHUT_RDWR)
                    except (OSError, ValueError):
                        pass

    def _call(self, fn, path, *a, **kw):
        cache = self._connect()
        tok = cache, cache.gen
        self._watch_begin(cache)
        try:
            return fn(path, *a, connection_cache=cache, **self.kw, **kw)
        except Exception as e:
            raise self._translate(e, path, tok) from None
        finally:
            self._watch_end()

    # --- rutas
    def dirname(self, p):
        d = posixpath.dirname(p.rstrip("/"))
        return d if len(d) >= len(self.root) else self.root

    def key(self, p):
        return p.rstrip("/").casefold()

    def display(self, p):
        return "smb://" + p.lstrip("/")

    def location(self, p):
        return "smb://" + p.lstrip("/").rstrip("/").casefold()

    # --- metadatos
    def stat(self, p):
        st = self._call(self.smb.stat, p)
        return FStat(st.st_size, st.st_mtime_ns, st.st_atime_ns, st.st_mode)

    def free_space(self, p):
        try:
            return self._call(self.smb.stat_volume, p).caller_available_size
        except OSError:
            return None

    # --- contenido
    def open(self, p, mode="rb"):
        f = self._call(self.smb.open_file, p, mode=mode, share_access="rwd")
        return _RemoteFile(self, f, p, (self._tls.cache, self._tls.cache.gen))

    def create_excl(self, p):
        f = self._call(self.smb.open_file, p, mode="xb", share_access="rwd")
        return _RemoteFile(self, f, p, (self._tls.cache, self._tls.cache.gen))

    def sync(self, f):
        """SMB2 FLUSH (flush() solo vacia el bufer de Python; sin esto, un
        NAS que se apaga de golpe pierde lo que tenia en memoria)."""
        f.flush()
        self._watch_begin(f._gen[0], FLUSH_SEC * 16384)
        try:
            f._f.raw.fd.flush()
        except Exception as e:
            if self._status(e) not in ("STATUS_NOT_SUPPORTED", "STATUS_NOT_IMPLEMENTED",
                                       "STATUS_INVALID_DEVICE_REQUEST"):
                raise self._translate(e, f._path, f._gen) from None
        finally:
            self._watch_end()

    def truncate(self, p, size):
        self._call(self.smb.truncate, p, size)

    def utime(self, p, atime_ns, mtime_ns):
        # Una sesion perdida en un corte sigue abierta en el servidor (hasta
        # 2 h y pico) con sus archivos: al cerrarla puede ponerles la fecha de
        # ese momento. Se cierran todas antes de poner la buena.
        while self._lost:
            cache = _SMBCache(self)
            try:
                self._connect(cache)
            finally:
                _close_smb_cache(cache)
        self._call(self.smb.utime, p, ns=(atime_ns, mtime_ns))

    # --- estructura
    def _replace(self, a, b, **kw):
        """Renombra en UNA peticion compuesta (abrir + renombrar + cerrar,
        como ya hace la libreria con las fechas): smbclient.replace hace
        cuatro viajes de ida y vuelta (y se renombra cada archivo copiado).
        En recursos DFS, o si la libreria cambia, se usa la suya."""
        try:
            from smbclient._io import SMBFileTransaction, SMBRawIO, set_info
            from smbprotocol.file_info import FileRenameInformation
            from smbprotocol.open import CreateOptions, FilePipePrinterAccessMask
        except ImportError:
            return self.smb.replace(a, b, **kw)
        pre = self.root.casefold() + "/"
        inside = b.replace("\\", "/")
        if not inside.casefold().startswith(pre) or not inside[len(pre):].strip("/"):
            return self.smb.replace(a, b, **kw)
        raw = SMBRawIO(a, mode="r", share_access="rwd",
                       desired_access=FilePipePrinterAccessMask.DELETE,
                       create_options=CreateOptions.FILE_OPEN_REPARSE_POINT, **kw)
        if raw.fd.tree_connect.is_dfs_share:
            return self.smb.replace(a, b, **kw)
        info = FileRenameInformation()
        info["replace_if_exists"] = True
        info["file_name"] = inside[len(pre):].strip("/").replace("/", "\\")
        with SMBFileTransaction(raw) as t:
            set_info(t, info)

    def replace(self, a, b):
        self._call(self._replace, a, b)

    def move(self, a, b):
        self._call(self._replace, a, b)

    def remove(self, p):
        try:
            self._call(self.smb.remove, p)
        except OSError as e:
            if e.errno != errno.EBUSY:       # (ya se estaba borrando)
                raise

    def rmdir(self, p):
        self._call(self.smb.rmdir, p)

    def rmtree(self, p):
        self._call(self.smbshutil.rmtree, p)

    def makedirs(self, p):
        self._call(self.smb.makedirs, p, exist_ok=True)

    def listdir(self, p):
        return [n for n in self._call(self.smb.listdir, p) if n not in (".", "..")]

    def scandir(self, p):
        out = []
        it = self._call(self.smb.scandir, p)
        tok = self._tls.cache, self._tls.cache.gen
        try:
            for e in it:
                if e.name in (".", ".."):
                    continue
                link = e.is_symlink()
                size = mtime = None
                if link:
                    # enlace a un ARCHIVO: se copia su contenido (como en local
                    # y SFTP); a una carpeta o roto: no se sigue
                    kind = "other"
                    try:
                        st = self.stat(self.join(p, e.name))
                        if statmod.S_ISREG(st.st_mode):
                            kind, size, mtime = "file", st.st_size, st.st_mtime_ns
                    except OSError:
                        pass
                elif e.is_dir(follow_symlinks=False):
                    kind = "dir"
                elif e.is_file(follow_symlinks=False):
                    kind = "file"
                    info = e.smb_info
                    size = info.end_of_file
                    mtime = _dt_ns(info.last_write_time)
                else:
                    kind = "other"
                out.append((e.name, kind, link, size, mtime))
        except Exception as e:      # tambien SMBOSError (se lanza al iterar)
            raise self._translate(e, p, tok) from None
        return out

    def close(self):
        self._closed = True
        with self._lock:
            conns, self._conns = self._conns, []
        for _th, cache in conns:
            _close_smb_cache(cache)


def _close_smb_cache(cache):
    """Cierra sin esperas las conexiones SMB de una cache."""
    for conn in list(cache.values()):
        try:
            conn.transport.close()
        except Exception:
            pass
    cache.clear()


def _quiet_libs():
    """Las librerias de red escriben avisos internos por su cuenta (p. ej.
    'socket aborted by peer'); CopyResume ya informa de los cortes."""
    import logging
    for name in ("smbprotocol", "smbclient", "spnego", "paramiko"):
        logging.getLogger(name).setLevel(logging.CRITICAL)


# ------------------------------------------------- SFTP (paramiko)

class SFTPVFS(_RemoteFS):
    """sftp:// y scp:// con paramiko (libreria EXTERNA y opcional). scp://
    viaja por SFTP con la misma libreria.

    Autenticacion: clave de la URL/opciones, o claves SSH (--ssh-key, agente,
    ~/.ssh/id_*). La huella del servidor se comprueba con ~/.ssh/known_hosts:
    un servidor nuevo se acepta y se anota (como StrictHostKeyChecking=
    accept-new); una huella DISTINTA se rechaza (posible suplantacion).
    Cada hilo usa su propio canal SFTP sobre la misma conexion SSH, y las
    escrituras y lecturas grandes van en tuberia (pipelining): mucho mas
    rapido con latencia alta."""
    scheme = "sftp"
    WRITE_CHUNK = 4 * 1024 * 1024

    def __init__(self, info, timeout=30, opts=None):
        try:
            import paramiko
        except ImportError:
            raise RemoteError(
                "el protocolo necesita la libreria 'paramiko', que no esta "
                "instalada en este Python. Instala con: "
                "python -m pip install paramiko "
                "(o python3 -m pip install paramiko)") from None
        self.paramiko = paramiko
        _quiet_libs()
        self.info = info
        self.opts = opts or {}
        self.timeout = timeout
        self.host = info["host"]
        self.port = info["port"] or 22
        self._lock = threading.RLock()
        self._tls = threading.local()
        self._gen = 0
        self.client = None
        # Canales SFTP: como mucho CH_MAX por conexion SSH (lo normal es que
        # el servidor admita 10, MaxSessions); con mas hilos se abren mas conexiones.
        self._pool = []                  # [[cliente, canales, lleno]]
        self.fsync = None                # tiene fsync? (None: aun no se sabe)
        self._connect()
        raw = info["path"] or "/"
        self.root = "/"
        if raw in ("", "/"):
            self.base = self._sftp().normalize(".")      # carpeta de inicio
        else:
            self.base = raw.rstrip("/") or "/"

    def _connect(self):
        p = self.paramiko
        with self._lock:
            if self.client is not None:
                t = self.client.get_transport()
                if t is not None and t.is_active():
                    return
            client = self._new_client()
            kh = os.path.expanduser("~/.ssh/known_hosts")

            class _AcceptNew(p.MissingHostKeyPolicy):
                def missing_host_key(self, cl, hostname, key):
                    log(f"aviso: primera conexion con {hostname}; se anota su "
                        f"huella {key.get_name()} en {kh}")
                    cl.get_host_keys().add(hostname, key.get_name(), key)
                    try:
                        os.makedirs(os.path.dirname(kh), exist_ok=True)
                        with open(kh, "a", encoding="utf-8") as f:
                            f.write(f"{hostname} {key.get_name()} {key.get_base64()}\n")
                    except OSError:
                        pass

            client.set_missing_host_key_policy(_AcceptNew())
            self._login(client)
            self.client = client
            self._pool = [[client, 0, False]]

    def _new_client(self):
        """Cliente SSH con las huellas conocidas. known_hosts se lee linea a
        linea: una linea danada (de otro servidor) se salta en
        vez de impedir todas las conexiones."""
        p = self.paramiko
        client = p.SSHClient()
        hk = client.get_host_keys()
        for kh in (os.path.expanduser("~/.ssh/known_hosts"),):
            try:
                with open(kh, encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
            except OSError:
                continue
            for ln in lines:
                ln = ln.strip()
                if not ln or ln.startswith("#"):
                    continue
                try:
                    ent = p.hostkeys.HostKeyEntry.from_line(ln)
                except Exception:
                    ent = None
                if ent is None or ent.key is None:
                    continue
                for name in ent.hostnames:
                    hk.add(name, ent.key.get_name(), ent.key)
        return client

    def _login(self, client):
        p = self.paramiko
        pw = self.info.get("pw")
        try:
            client.connect(self.host, port=self.port,
                           username=self.info.get("user") or None,
                           password=pw if pw else None,
                           key_filename=self.opts.get("ssh_key") or None,
                           # con clave de usuario se usa esa (probar antes
                           # todas las claves SSH puede agotar MaxAuthTries)
                           look_for_keys=not pw, allow_agent=not pw,
                           timeout=self.timeout, banner_timeout=self.timeout,
                           auth_timeout=self.timeout)
        except p.BadHostKeyException as e:
            raise RemoteError(
                f"SFTP: la huella del servidor {self.host} NO coincide con "
                f"la de known_hosts (posible suplantacion): {e}") from None
        except (OSError, EOFError, p.SSHException) as e:
            # un corte a mitad del inicio de sesion tambien llega como
            # AuthenticationException ("Authentication timeout", "...EOF")
            if isinstance(e, p.AuthenticationException) and not re.search(
                    r"timeout|EOF", str(e)):
                raise RemoteError(f"SFTP: autenticacion rechazada por "
                                  f"{self.host}: {e}") from None
            raise RemoteError(f"SFTP: no se pudo conectar a "
                              f"{self.host}:{self.port}: {e}", transient=True) from None
        t = client.get_transport()
        if t is not None:
            t.set_keepalive(30)

    CH_MAX = 8

    def _sftp(self):
        tls = self._tls
        if getattr(tls, "gen", None) != self._gen or getattr(tls, "c", None) is None:
            self._connect()
            tls.c = self._open_channel()
            tls.gen = self._gen
        return tls.c

    def _open_channel(self):
        """Un canal SFTP en una conexion con hueco (o en una nueva). Si el
        servidor rechaza otro canal, esa conexion se da por llena (no es un
        corte: no se cierra nada)."""
        p = self.paramiko
        for _ in range(64):
            with self._lock:
                slot = next((s for s in self._pool if not s[2] and s[1] < self.CH_MAX),
                            None)
                if slot is None:
                    client = self._new_client()
                    known = client.get_host_keys()
                    if self.client is not None:       # las ya aceptadas
                        for name, keys in self.client.get_host_keys().items():
                            for ktype, key in keys.items():
                                known.add(name, ktype, key)
                    client.set_missing_host_key_policy(p.RejectPolicy())
                    self._login(client)
                    slot = [client, 0, False]
                    self._pool.append(slot)
                slot[1] += 1
            try:
                c = slot[0].open_sftp()
                try:
                    c.get_channel().settimeout(self.timeout)
                except Exception:
                    pass
                return c
            except p.ChannelException:
                with self._lock:
                    slot[1] -= 1
                    slot[2] = True           # el servidor no admite mas canales
            except Exception:
                with self._lock:
                    slot[1] -= 1
                raise
        raise OSError(errno.ECONNRESET, f"SFTP: {self.host} no admite mas canales")

    def _reset(self, gen):
        with self._lock:
            if gen != self._gen:
                return
            self._gen += 1
            NET_CUT.set()
            pool, self._pool = self._pool, []
            if self.client is not None and all(s[0] is not self.client for s in pool):
                pool.append([self.client, 0, False])
            for s in pool:
                try:
                    s[0].close()
                except Exception:
                    pass
            self.client = None

    def _translate(self, e, path, gen):
        p = self.paramiko
        where = self.display(path)
        if isinstance(e, FileNotFoundError) or getattr(e, "errno", None) == errno.ENOENT:
            return FileNotFoundError(errno.ENOENT, f"no existe en el servidor: {where}")
        if isinstance(e, PermissionError) or getattr(e, "errno", None) == errno.EACCES:
            return PermissionError(errno.EACCES, f"acceso denegado en el servidor: {where}")
        dropped = (isinstance(e, (EOFError, socket.timeout, TimeoutError,
                                  ConnectionError, p.SSHException))
                   or (isinstance(e, OSError) and is_transient_io_error(e))
                   or "closed" in str(e).lower() or "dropped" in str(e).lower())
        if dropped:
            self._reset(gen)
            return OSError(errno.ECONNRESET,
                           f"conexion SFTP con {self.host} perdida ({e or type(e).__name__})")
        return OSError(errno.EPROTO, f"SFTP {where}: {e}")

    def _call(self, name, path, *a):
        gen = self._gen
        try:
            return getattr(self._sftp(), name)(path, *a)
        except RemoteError:
            raise
        except Exception as e:
            raise self._translate(e, path, gen) from None

    # --- rutas
    def dirname(self, p):
        return posixpath.dirname(p.rstrip("/")) or "/"

    def key(self, p):
        return p.rstrip("/")

    def display(self, p):
        return f"sftp://{self.host}{p if p.startswith('/') else '/' + p}"

    def location(self, p):
        return f"sftp://{self.host.lower()}:{self.port}{p.rstrip('/')}"

    # --- metadatos
    def stat(self, p):
        a = self._call("stat", p)
        mt = int((a.st_mtime or 0) * 1_000_000_000)
        at = int((a.st_atime or a.st_mtime or 0) * 1_000_000_000)
        return FStat(a.st_size or 0, mt, at, a.st_mode or 0)

    def islink(self, p):
        try:
            return statmod.S_ISLNK(self._call("lstat", p).st_mode or 0)
        except FileNotFoundError:
            return False

    # Las escrituras van en cadena (pipelined) y solo se confirman todas al
    # cerrar: el motor de bloques abre y cierra el archivo en cada bloque
    # (con los demas protocolos lo deja abierto mientras dura la copia).
    KEEP_OPEN = False

    # --- contenido
    def open(self, p, mode="rb"):
        gen = self._gen
        # "r+b" (los bloques, en trozos de 4 MB): sin el bufer de paramiko, que
        # copia cada escritura en memoria antes de mandarla sin juntar nada
        f = self._call("open", p, mode, 0 if mode == "r+b" else -1)
        if "r" in mode and "+" not in mode:
            return _SFTPReader(self, f, p, gen)
        f.set_pipelined(True)
        return _RemoteFile(self, f, p, gen)

    def create_excl(self, p):
        gen = self._gen
        try:
            # paramiko: "w" da permiso de escritura; "x" = O_EXCL
            f = self._call("open", p, "wx")
        except OSError:
            if self.exists(p):
                raise FileExistsError(errno.EEXIST,
                                      f"ya existe: {self.display(p)}") from None
            raise
        f.set_pipelined(True)          # como open(): se confirma al cerrar
        return _RemoteFile(self, f, p, gen)

    def sync(self, f):
        """A disco con la extension fsync (flush() solo vacia el bufer).
        Si el primer intento falla, es que el servidor no la tiene."""
        f.flush()
        if self.fsync is False:
            return
        c = f._f.sftp
        c.sock.settimeout(FLUSH_SEC)
        try:
            c._request(self.paramiko.sftp.CMD_EXTENDED, "fsync@openssh.com", f._f.handle)
        except Exception as e:
            if (self.fsync or type(e) is not OSError or e.errno
                    or "closed" in str(e).lower()):
                raise self._translate(e, f._path, f._gen) from None
            self.fsync = False
        else:
            self.fsync = True
        finally:
            c.sock.settimeout(self.timeout)

    def truncate(self, p, size):
        self._call("truncate", p, size)

    def utime(self, p, atime_ns, mtime_ns):
        self._call("utime", p, (atime_ns / 1e9, mtime_ns / 1e9))

    # --- estructura
    def replace(self, a, b):
        gen = self._gen
        try:
            self._sftp().posix_rename(a, b)
            return
        except Exception as e:
            err = self._translate(e, a, gen)
            if isinstance(err, FileNotFoundError) or err.errno == errno.ECONNRESET:
                raise err from None
        # Servidor sin posix-rename: borrar y renombrar (no atomico).
        try:
            self._call("remove", b)
        except FileNotFoundError:
            pass
        self._call("rename", a, b)

    move = replace

    def remove(self, p):
        self._call("remove", p)

    def rmdir(self, p):
        self._call("rmdir", p)

    def rmtree(self, p):
        for name, kind, link, _s, _m in self.scandir(p):
            child = self.join(p, name)
            if kind == "dir" and not link:
                self.rmtree(child)
            else:
                self.remove(child)
        self.rmdir(p)

    def makedirs(self, p):
        p = p.rstrip("/")
        if not p or self.isdir(p):
            return
        self.makedirs(self.dirname(p))
        try:
            self._call("mkdir", p)
        except OSError:
            if not self.isdir(p):
                raise

    def listdir(self, p):
        return self._call("listdir", p)

    def scandir(self, p):
        out = []
        for a in self._call("listdir_attr", p):
            if a.filename in (".", ".."):
                continue
            mode = a.st_mode or 0
            link = statmod.S_ISLNK(mode)
            size = mtime = None
            if link:
                try:
                    st = self.stat(self.join(p, a.filename))
                    kind = "file" if statmod.S_ISREG(st.st_mode) else "other"
                    size, mtime = st.st_size, st.st_mtime_ns
                except OSError:
                    kind = "other"
            elif statmod.S_ISDIR(mode):
                kind = "dir"
            elif statmod.S_ISREG(mode):
                kind = "file"
                size = a.st_size or 0
                mtime = int((a.st_mtime or 0) * 1_000_000_000)
            else:
                kind = "other"
            out.append((a.filename, kind, link, size, mtime))
        return out

    def close(self):
        self._reset(self._gen)


class _SFTPAnswers(dict):
    """Respuestas SFTP segun llegan: numero de peticion -> (tipo, mensaje)."""

    def _async_response(self, t, msg, num):
        self[num] = t, msg


class _SFTPReader(_RemoteFile):
    """Lectura SFTP: las lecturas grandes se piden en trozos de 32 KB, todos a
    la vez, en vez de uno por viaje de ida y vuelta. No con readv de paramiko:
    cuando las respuestas llegan mas deprisa que sus peticiones cree que ya ha
    terminado y pide otra vez lo que venia en camino (medido: un 10-13 % de
    trafico de mas)."""

    def read(self, n=-1):
        if n is None or n <= 65536:
            return super().read(n)
        return self._w(self._read_many, n)

    def _read_many(self, n):
        from paramiko import sftp as proto
        int64 = getattr(proto, "int64", None) or proto.long     # paramiko 2: long
        f, pos, answers, parts = self._f, self._f.tell(), _SFTPAnswers(), []
        asked = [(o, f.sftp._async_request(answers, proto.CMD_READ, f.handle,
                                           int64(pos + o), min(32768, n - o)))
                 for o in range(0, n, 32768)]
        while len(answers) < len(asked):
            f.sftp._read_response()
        for o, num in asked:
            t, msg = answers[num]
            if t == proto.CMD_STATUS:
                try:
                    f.sftp._convert_status(msg)
                except EOFError:
                    pass
                break
            data, want = msg.get_string(), min(32768, n - o)
            parts.append(data)
            if len(data) < want:                # fin del archivo, o el servidor da menos
                f.seek(pos + o + len(data))
                rest = f.read(want - len(data))
                parts.append(rest)
                if len(data) + len(rest) < want:
                    break
        data = b"".join(parts)
        f.seek(pos + len(data))
        return data


# ------------------------------------- ejecutor de flujos (FTP / WebDAV)
# Cuando un extremo es FTP o WebDAV cada archivo es un flujo: se lee
# del origen y se escribe en el destino a la vez (tambien de remoto a remoto,
# sin pasar por un temporal local). Reanudacion SIN PERDIDAS: junto al
# parcial .cpypart se guarda una ficha (.cpypart.state) con la identidad del
# origen (tamano, fecha, ETag y huella); si el origen cambio, se empieza de
# cero en vez de mezclar versiones.

class _FSWriter(_Closing):
    def __init__(self, fs, f):
        self.fs, self.f = fs, f
        self.result = {}

    def write(self, b):
        self.f.write(b)

    def close(self):
        f, self.f = self.f, None
        if f is not None:
            try:
                self.fs.sync(f)
            finally:
                f.close()

    def _abandon(self):
        if self.f is not None:
            try:
                self.f.close()
            except Exception:
                pass


class FSEnd:
    """Extremo local, SMB o SFTP dentro del ejecutor de flujos."""

    can_resume_write = True

    def __init__(self, fs, root, info=None, snapshot="never"):
        self.fs, self.root, self.info = fs, root, info
        self.remote = bool(getattr(fs, "remote", False))
        self.kind = getattr(fs, "scheme", "local")
        self.base = root
        # origen local en Windows: un archivo bloqueado por otro programa se
        # lee de una instantanea VSS (auto), o todo desde ella (always)
        self.snapshot = snapshot if (fs is LOCAL and PLATFORM == "windows") else "never"

    def _open_src(self, rel):
        p = self._p(rel)
        if self.snapshot == "always":
            return self.fs.open(snapshot_path(p, fallback=True), "rb")
        try:
            return self.fs.open(p, "rb")
        except OSError as e:
            if self.snapshot != "auto" or not is_locked_error(e, p):
                raise
            log(f"  {rel or p}: en uso por otro programa; se lee de una instantanea VSS")
            try:
                return self.fs.open(snapshot_path(p), "rb")
            except RuntimeError as e2:
                raise PermissionError(
                    errno.EACCES, f"{rel or p}: en uso por otro programa y no se pudo "
                    f"crear la instantanea VSS ({e2}); ejecuta como administrador") from None

    def _p(self, rel):
        rel = rel.replace("\\", "/").strip("/")
        return self.fs.join(self.root, rel_to_fs(self.fs, rel)) if rel else self.root

    def display(self, rel=""):
        return self.fs.display(self._p(rel))

    def stat(self, rel):
        try:
            st = self.fs.stat(self._p(rel))
        except FileNotFoundError as e:
            if no_server(e) or is_network_path(self.root) and net_down():
                raise
            return None
        if statmod.S_ISDIR(st.st_mode):
            return RStat(None, is_dir=True)
        return RStat(st.st_size, st.st_mtime_ns, None)

    def list_dir(self, rel, strict=False):
        try:
            entries = self.fs.scandir(self._p(rel))
        except FileNotFoundError as e:
            if strict or no_server(e):
                raise
            return []
        return [(n, k, s, m, None) for n, k, _l, s, m in entries]

    def open_read(self, rel, offset=0):
        f = self._open_src(rel)
        if offset:
            f.seek(offset)
        return f

    def read_range(self, rel, offset, n):
        with self._open_src(rel) as f:
            f.seek(offset)
            return read_exact(f, n)

    def open_write(self, rel, offset=0, total=None, mtime=None):
        p = self._p(rel)
        if offset:
            f = self.fs.open(p, "r+b")
            f.seek(offset)
        else:
            f = self.fs.open(p, "wb")
        return _FSWriter(self.fs, f)

    def patch(self, rel, offset, data, total):
        with self.fs.open(self._p(rel), "r+b") as f:
            f.seek(offset)
            f.write(data)
            self.fs.sync(f)
        return True

    def truncate(self, rel, size):
        self.fs.truncate(self._p(rel), size)

    def read_small(self, rel):
        try:
            with self.fs.open(self._p(rel), "rb") as f:
                return f.read()
        except (FileNotFoundError, PermissionError):
            return None

    def write_small(self, rel, data):
        p = self._p(rel)
        self.fs.makedirs(self.fs.dirname(p))
        with self.fs.open(p, "wb") as f:
            f.write(data)
            self.fs.sync(f)

    def rename(self, a, b):
        self.fs.replace(self._p(a), self._p(b))
        return True

    def publish(self, part, rel):
        self.fs.replace(self._p(part), self._p(rel))

    def remove(self, rel, strict=False):
        if strict:
            try:
                self.fs.remove(self._p(rel))
            except FileNotFoundError:
                pass
        else:
            remove_quiet(self._p(rel), self.fs)

    def rmtree(self, rel):
        try:
            self.fs.rmtree(self._p(rel))
        except OSError:
            pass

    def makedirs(self, rel):
        self.fs.makedirs(self._p(rel))

    def ensure_base(self):
        self.fs.makedirs(self.root)

    def set_mtime(self, rel, mtime_ns):
        if mtime_ns is None:
            return False
        try:
            self.fs.utime(self._p(rel), mtime_ns, mtime_ns)
            return True
        except OSError:
            return False

    def close(self):
        pass


def _is_url(raw):
    """True si el argumento parece una URL (ftp://, webdav://, ...)."""
    return bool(re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", raw))


def _jload(data):
    try:
        v = json.loads(data.decode("utf-8")) if data else None
        return v if isinstance(v, dict) else None
    except (ValueError, UnicodeDecodeError):
        return None


def _jdump(obj):
    return json.dumps(obj, separators=(",", ":")).encode("utf-8")


MAX_DEPTH = 64


def walk_end(end, flt, is_source=True, errors=None, leftovers=None):
    """Recorre un extremo de flujo. Devuelve (archivos {rel: RStat},
    carpetas [rel], protegidas [rel]). Los nombres que llegan del servidor
    se validan (sin '..', separadores ni rutas absolutas); la profundidad se
    limita (enlaces del servidor que formen bucles). Con 'errors' (lista),
    una subcarpeta que no se puede listar se anota ahi y se sigue; su ruta
    queda protegida (el espejo no toca su copia). Con 'leftovers' (set), se
    anotan ahi (en minusculas) los parciales y fichas que se ven."""
    files, dirs, protected, bad = {}, [], [], []

    def rec(prefix, depth):
        if STOP.is_set():
            raise KeyboardInterrupt
        if depth > MAX_DEPTH:
            raise RemoteError(f"mas de {MAX_DEPTH} niveles de carpetas en "
                              f"{end.display(prefix)} (bucle de enlaces en el servidor?)")
        try:
            listing = retry_io(lambda p=prefix: end.list_dir(p, strict=True),
                               threading.Event(), f"listando {prefix or '/'}")
        except (OSError, RemoteError) as e:
            if errors is None or not prefix:
                raise
            errors.append((prefix, str(e)))
            protected.append(prefix)
            log(f"  ERROR: no se puede listar {prefix}: {e}")
            return
        for name, kind, size, mtime, tag in sorted(listing):
            if not _safe_name(name):
                bad.append(f"{prefix}/{name}" if prefix else name)
                continue
            rel = f"{prefix}/{name}" if prefix else name
            if not prefix and name.casefold() in _INTERNAL_CF:
                continue
            if kind == "dir":
                if flt.dir_excluded(rel):
                    continue
                dirs.append(rel)
                rec(rel, depth + 1)
            elif kind == "file":
                if name.endswith((PART, STATE, PART_LOCK) + LEGACY) or name.endswith(".cpyold"):
                    if leftovers is not None:
                        leftovers.add(rel.casefold())
                    continue
                if flt.file_ok(rel):
                    files[rel] = RStat(size, mtime, tag)
            elif flt.file_ok(rel):
                protected.append(rel)
    rec("", 0)
    if bad and is_source:
        log(f"  aviso: se ignoran {len(bad)} nombres no validos que envio el servidor "
            f"(p. ej. {bad[0]!r}): podrian escribir fuera del destino")
    return files, dirs, protected


class StreamIndex:
    """DESTINO/.copyresume/index.json en destinos FTP/WebDAV (donde no se
    puede fijar la fecha): recuerda de que version del origen viene cada
    archivo subido. Asi un archivo del mismo tamano que cambio (una base de
    datos, un disco virtual) se detecta y se vuelve a subir."""

    REL = f"{MANIFEST_DIR}/index.json"

    def __init__(self, end, enabled):
        self.end, self.enabled = end, enabled
        self.data = {}
        self.later = {}       # subidos sin consultar: {rel: (tam. origen, fecha, tam.)}
        self.bad = []         # [(rel, motivo)] los que no quedaron con su tamano
        self.dirty = 0
        self.last = time.time()
        self.lock = threading.RLock()   # varios archivos a la vez
        if enabled:
            d = _jload(end.read_small(self.REL))
            if d and d.get("v") == 1 and isinstance(d.get("files"), dict):
                self.data = d["files"]

    def get(self, rel):
        v = self.data.get(rel)
        return v if isinstance(v, list) and len(v) == 4 else None

    def put(self, rel, src_st, dst_st, end=None):
        """end: la conexion del hilo que llama (si guarda, lo hace por ella)."""
        if not self.enabled:
            return
        with self.lock:
            self.data[rel] = [src_st.size, src_st.mtime,
                              dst_st.size if dst_st else None,
                              dst_st.tag if dst_st else None]
            self.dirty += 1
            if time.time() - self.last > 120:
                self.save(end)

    def put_later(self, rel, src_st, size, end=None):
        """Archivo nuevo ya subido: su tamano y su etiqueta en el servidor se
        miran al guardar, con UN listado por carpeta para todos (consultarlos
        uno a uno era un viaje de ida y vuelta mas por archivo)."""
        with self.lock:
            self.later[rel] = (src_st.size, src_st.mtime, size)
            if time.time() - self.last > 120:
                self.save(end)

    def _settle(self, end):
        with self.lock:
            later, self.later = self.later, {}
        by_dir = {}
        for rel, v in later.items():
            by_dir.setdefault(posixpath.dirname(rel), []).append((rel, v))
        for folder, items in by_dir.items():
            try:
                seen = {name: (size, tag) for name, kind, size, _mt, tag
                        in end.list_dir(folder) if kind == "file"}
            except (OSError, RemoteError) as e:
                # sin anotar: la proxima vez se comparan por tamano
                log(f"  aviso: no se pudo listar {folder or '/'} para el indice: {e}")
                continue
            for rel, (s_size, s_mtime, size) in items:
                got = seen.get(posixpath.basename(rel))
                with self.lock:
                    if got is not None and got[0] == size:
                        self.data[rel] = [s_size, s_mtime, size, got[1]]
                        self.dirty += 1
                        continue
                    self.bad.append((rel, f"quedo con {got[0] if got else None} bytes y el "
                                          f"origen tiene {size}"))
                with contextlib.suppress(OSError, RemoteError):
                    end.remove(rel)

    def drop(self, rel):
        with self.lock:
            if self.data.pop(rel, None) is not None:
                self.dirty += 1

    def save(self, end=None):
        with self.lock:
            if not self.enabled:
                return
            end = end or self.end
            if self.later and not STOP.is_set():
                self._settle(end)
            if not self.dirty:
                return
            try:
                end.makedirs(MANIFEST_DIR)
                end.write_small(self.REL, _jdump({"v": 1, "files": self.data}))
                self.dirty = 0
                self.last = time.time()
            except (OSError, RemoteError) as e:
                log(f"  aviso: no se pudo guardar el indice del destino: {e}")


def stream_up_to_date(args, src_st, dst_st, dst, index, rel):
    """True/False con los metadatos de los dos lados (sin leer contenidos)."""
    if dst_st is None or dst_st.is_dir:
        return False
    if src_st.size is None or dst_st.size is None:
        return False                    # tamano desconocido: se copia
    # destino con fecha fiable (fijada por nosotros): local/SMB/SFTP, o FTP
    # con MFMT
    trusted = isinstance(dst, FSEnd) or bool(getattr(dst, "dates_reliable", False))
    if (getattr(args, "update", False) and trusted
            and dest_newer(dst_st.mtime, src_st.mtime)):
        return True
    if src_st.size != dst_st.size:
        return False
    if getattr(args, "size_only", False):
        return True
    rec = index.get(rel) if index is not None else None
    if rec is not None and rec[2] == dst_st.size and rec[3] == dst_st.tag:
        # El destino es exactamente lo que subimos: comparar con el origen.
        return rec[0] == src_st.size and (rec[1] == src_st.mtime or (
            rec[1] is not None and src_st.mtime is not None
            and mtimes_equal(rec[1], src_st.mtime)))
    if src_st.mtime is not None and dst_st.mtime is not None and (
            trusted or mtimes_equal(src_st.mtime, dst_st.mtime)):
        return mtimes_equal(src_st.mtime, dst_st.mtime)
    return True                         # sin fechas fiables: por tamano


def _tail_matches(src, s_rel, dst, part, have):
    """El final del parcial (hasta 64 KB) es igual que el origen en esa
    posicion: el parcial es un trozo del MISMO archivo y se puede seguir."""
    k = min(have, 65536)
    try:
        a = src.read_range(s_rel, have - k, k)
        b = dst.read_range(part, have - k, k)
    except (OSError, RemoteError) as e:
        if is_transient_io_error(e):     # un corte no es "no coincide"
            raise
        return False
    return len(a) == k and a == b


def _stream_sha(end, rel):
    h = hashlib.sha256()
    with end.open_read(rel, 0) as r:
        while True:
            b = r.read(4 << 20)
            if not b:
                break
            throttle(len(b))
            h.update(b)
    return h.hexdigest()


def stream_copy(src, s_rel, s_st, dst, d_rel, args, index, delta, pcount,
                fresh=False, new=False):
    """Copia UN archivo por flujo con reanudacion sin perdidas y, con
    --delta, solo los bloques distintos. Devuelve {"written", "reused"}.
    fresh: el escaneo del destino no vio parcial ni ficha de este archivo
    (no se consultan: en red cada consulta es un viaje). new: tampoco existe
    el archivo (no se reemplaza nada): su tamano se comprueba en la consulta
    que ya se hace tras publicarlo, en vez de en otra antes."""
    # el origen se mira de nuevo en cada intento (pudo cambiar desde que se
    # listo): se copia su version actual
    cur = src.stat(s_rel)
    if cur is None:
        raise SourceGone()
    if (cur.size, cur.mtime, cur.tag) != (s_st.size, s_st.mtime, s_st.tag):
        s_st = cur
    size = s_st.size
    bs = args.block_mb * 1024 * 1024
    part, state_rel = d_rel + PART, d_rel + STATE
    stats = {"written": 0, "reused": 0}
    big = size is not None and size > bs
    ident = {"size": size, "mtime": s_st.mtime, "tag": s_st.tag}
    if isinstance(src, FSEnd) and big:
        ident["fp"] = list(file_fingerprints(src._p(s_rel), size, src.fs))

    def account(n):
        stats["written"] += n
        PROGRESS.add(n)
        pcount["n"] += n

    # ---- delta: solo bloques distintos (destino existente y archivo grande),
    # o un delta a medias de ESTE mismo origen (el archivo viejo esta en el
    # parcial: nunca se trata como el principio del archivo nuevo)
    if fresh:
        pst = old = None
    else:
        pst = dst.stat(part)
        old = _jload(dst.read_small(state_rel)) if pst is not None else None
    delta_pending = bool(old and old.get("v") == "s1" and old.get("mode") == "delta")
    if big and (delta or (delta_pending and old.get("src") == ident)):
        try:
            r = _stream_delta(src, s_rel, s_st, dst, d_rel, args, ident, stats, pcount,
                              index)
        except _DeltaGiveUp:
            r = None
            stats["written"] = stats["reused"] = 0
        if r is not None:
            return r
        fresh = False
        pst = dst.stat(part)
        old = _jload(dst.read_small(state_rel)) if pst is not None else None
        delta_pending = bool(old and old.get("v") == "s1" and old.get("mode") == "delta")

    # ---- reanudar o empezar de cero
    have = 0
    psize = pst.size if pst is not None and not pst.is_dir else None
    if psize:
        if not big:
            why = "archivo pequeno: se copia entero"
        elif delta_pending:
            why = "delta a medias de otra version del origen"
        elif size is not None and psize > size:
            why = "es mayor que el origen"
        elif old is not None and old.get("v") == "s1" and old.get("mode") == "full":
            why = None if old.get("src") == ident else "el origen cambio desde entonces"
        else:
            why = "sin ficha"            # parcial sin ficha: se comprueba su final
        if not dst.can_resume_write:
            log("    este servidor no admite reanudar subidas: se sube entero")
        elif why not in (None, "sin ficha"):
            log(f"    parcial anterior descartado ({why})")
        elif not _tail_matches(src, s_rel, dst, part, psize):
            log("    parcial anterior descartado (no coincide con el origen); "
                "se copia entero")
        else:
            have = psize
        if have:
            if isinstance(dst, FSEnd) and not isinstance(src, FSEnd):
                what = "descarga"
            else:
                what = {"ftp": "FTP", "dav": "WebDAV"}.get(getattr(dst, "kind", ""),
                                                          "copia")
            log(f"    reanudando {what} desde {human(have)}")
    if not have and pst is not None:
        dst.remove(part)
    if not have:
        if old:
            dst.remove(state_rel)
        if big:
            dst.write_small(state_rel, _jdump({"v": "s1", "mode": "full", "src": ident}))
    if have:
        PROGRESS.add(have, present=True)
        pcount["n"] += have

    h = hashlib.sha256() if (args.verify_sha256 and not have) else None
    # huellas de bloques solo si se van a guardar (archivo grande, --sync/--delta)
    new_blk = BLOCK_HASHERS[BLOCK_HASH_NAME]
    blk = new_blk() if big and not index.no_manifest else None
    hashes, blk_n = [], 0
    tick = Ticker(label=d_rel, weight=size or 0)
    t0, got = time.time(), have
    writer = None
    complete_part = size is not None and have and have >= size
    late_check = (fresh and new and not have and size is not None
                  and not args.verify_sha256 and index is not None and index.enabled)
    # Archivo pequeno NUEVO: se sube con su nombre, sin parcial ni renombrado
    # (en FTP eran dos peticiones mas, RNFR y RNTO; en WebDAV, MOVE). Si falla
    # se borra; si ni eso se puede, su tamano o su fecha no cuadran y la
    # siguiente ejecucion lo repite. Con --update no (uno a medias con la
    # fecha de ahora pareceria mas nuevo que el origen).
    in_place = late_check and not big and not getattr(args, "update", False)
    target = d_rel if in_place else part
    with contextlib.ExitStack() as stack:
        if in_place:
            def _drop_if_failed(et, _ev, _tb):
                # (lo ultimo al salir: despues de cerrar la subida)
                if et is not None:
                    with contextlib.suppress(Exception):
                        dst.remove(d_rel)
                return False
            stack.push(_drop_if_failed)
        if complete_part:                # parcial ya completo: solo publicar
            r = w = None
        else:
            r = stack.enter_context(src.open_read(s_rel, have))
            if size is None and getattr(r, "length", None) is not None:
                size = have + r.length      # el listado no traia el tamano
            w = stack.enter_context(dst.open_write(target, have, size, s_st.mtime))
        writer = w
        while w is not None:
            if STOP.is_set():
                if hasattr(w, "abort"):
                    w.abort()
                raise Interrupted()
            t_r = time.perf_counter()
            b = r.read(1 << 20)
            SIDES.add("src", time.perf_counter() - t_r, len(b))
            if not b:
                break
            throttle(len(b))
            with SIDES.timed("dst", len(b)):
                w.write(b)
            if h is not None:
                h.update(b)
            if blk is not None and not have:
                mv = memoryview(b)
                while mv:
                    take = min(len(mv), bs - blk_n)
                    blk.update(mv[:take])
                    blk_n += take
                    mv = mv[take:]
                    if blk_n == bs:
                        hashes.append(blk.hexdigest())
                        blk, blk_n = new_blk(), 0
            got += len(b)
            account(len(b))
            if size:
                el = max(time.time() - t0, 0.001)
                tick(f"{100.0 * got / size:.1f}% de {human(size)}",
                     f", {max(0, got - have) / el / 1048576:.1f} MB/s")
    mtime_set = bool(getattr(writer, "result", {}).get("mtime"))
    if blk_n:
        hashes.append(blk.hexdigest())
    tick.end()
    if late_check:
        # archivo nuevo: se publica y se comprueba en la consulta que ya se
        # hace para el indice (si no cuadra, se borra y se repite: no habia
        # nada que perder)
        def late(st):
            final = st.size if st is not None else None
            if final == size:
                return
            for rel in (d_rel, state_rel):
                try:
                    dst.remove(rel)
                except (OSError, RemoteError):
                    pass
            now = src.stat(s_rel)
            if now is None or (now.size, now.mtime) != (s_st.size, s_st.mtime):
                raise SourceChanged()
            raise RemoteError(f"{d_rel} quedo con {final} bytes y el origen tiene {size}",
                              transient=True)
        _stream_publish(dst, target, d_rel, s_st, index, mtime_set,
                        hashes if big else None, bs, size, check=late)
        if big:
            dst.remove(state_rel)
        return stats
    pst = dst.stat(part)
    final = pst.size if pst else None
    if size is None and final is not None and final != got:
        dst.remove(part)
        raise RemoteError(f"{d_rel} quedo con {final} bytes y se enviaron {got}",
                          transient=True)
    if size is not None and final != size:
        now = src.stat(s_rel)
        if now is None or (now.size, now.mtime) != (s_st.size, s_st.mtime):
            dst.remove(part)
            dst.remove(state_rel)
            raise SourceChanged()
        dst.remove(part)
        dst.remove(state_rel)
        if have and getattr(dst, "kind", "") == "ftp":
            dst.rest_ok = False
        raise RemoteError(f"{d_rel} quedo con {final} bytes y el origen tiene {size}"
                          + ("; el servidor no respeto la reanudacion, se repite entero"
                             if have else ""), transient=True)
    if args.verify_sha256:
        src_sha = h.hexdigest() if h is not None else _stream_sha(src, s_rel)
        if _stream_sha(dst, part) != src_sha:
            dst.remove(part)
            dst.remove(state_rel)
            raise RemoteError(f"SHA-256 no coincide tras copiar {d_rel}; no se publica")
        log(f"  SHA-256 correcto: {src_sha}")
    _stream_publish(dst, part, d_rel, s_st, index, mtime_set,
                    hashes if (big and not have) else None, bs, size)
    if big:
        dst.remove(state_rel)
    return stats


def _stream_publish(dst, part, d_rel, s_st, index, mtime_set, hashes, bs, size,
                    check=None, hname=None):
    """Publica el parcial y anota el resultado (indice y huellas) con UNA
    consulta del archivo publicado; check(stat) lo comprueba antes. Si part
    es el propio d_rel (archivo nuevo subido con su nombre), no hay nada que
    renombrar."""
    if part != d_rel:
        dst.publish(part, d_rel)
    if not mtime_set and s_st.mtime is not None:
        dst.set_mtime(d_rel, s_st.mtime)
    want_hashes = (hashes is not None and size
                   and not getattr(index, "no_manifest", False))
    if check is not None and not want_hashes:
        # archivo nuevo sin huellas: se comprueba y se anota despues, con los
        # demas de su carpeta (index.put_later)
        index.put_later(d_rel, s_st, size, end=dst)
        return
    st = None
    if check is not None or want_hashes or (index is not None and index.enabled):
        st = dst.stat(d_rel)
    if check is not None:
        check(st)
    if index is not None and index.enabled:
        index.put(d_rel, s_st, st, end=dst)
    if want_hashes:
        if st is not None:
            try:
                mrel = _stream_manifest_rel(d_rel)
                dst.makedirs(posixpath.dirname(mrel))
                dst.write_small(mrel, _jdump({"v": 1, "rel": d_rel, "size": st.size,
                                              "mtime_ns": st.mtime, "tag": st.tag,
                                              "block_size": bs,
                                              "hash": hname or BLOCK_HASH_NAME,
                                              "hashes": hashes}))
            except (OSError, RemoteError):
                pass


def _stream_manifest_rel(rel):
    key = (rel.replace("\\", "/") if os.name == "nt" else rel).strip("/")
    name = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:40]
    return f"{MANIFEST_DIR}/blocks/{name}.json"


class _DeltaGiveUp(Exception):
    """El servidor no permite reescribir en su sitio: delta abandonado."""


def _patch_or_give_up(dst, part, off, data, base_size, d_rel, state_rel, stats,
                      resuming):
    """dst.patch(); si el servidor no admite REST, se deja el destino como
    estaba (si aun no se habia escrito nada) y se sube entero."""
    try:
        return dst.patch(part, off, data, base_size)
    except RemoteError as e:
        if not getattr(e, "no_rest", False):
            raise
        _give_up_delta(dst, part, d_rel, state_rel, stats, resuming, e)


def _give_up_delta(dst, part, d_rel, state_rel, stats, resuming, e):
    """El servidor no admite REST: si aun no se habia escrito nada, el
    archivo viejo vuelve a su sitio intacto; si ya estaba mezclado, se
    descarta. En los dos casos se sube entero."""
    log(f"    {e}; se sube entero")
    try:
        if stats["written"] == 0 and not resuming:
            dst.rename(part, d_rel)
        else:
            dst.remove(part)
        dst.remove(state_rel)
    except (OSError, RemoteError):
        pass
    raise _DeltaGiveUp() from None


def _stream_delta(src, s_rel, s_st, dst, d_rel, args, ident, stats, pcount, index=None):
    # (ver _patch_or_give_up y _give_up_delta: sin REST se sube entero)
    """--delta en el ejecutor de flujos. Devuelve stats, o None si no se
    puede (se hace la copia normal).

    - Destino FTP/WebDAV: hacen falta las huellas de bloques guardadas en la
      copia anterior (el destino no se puede releer sin descargarlo); se
      leen SOLO el origen y se reescriben los bloques distintos (FTP: REST +
      STOR; WebDAV: PATCH/Content-Range). Si el servidor recorta el archivo
      al reescribir, se sigue subiendo desde ahi (lo anterior ya esta bien).
    - Destino local/SMB/SFTP (descarga): se compara con el archivo anterior
      y solo se escriben los bloques distintos."""
    size = s_st.size
    bs = args.block_mb * 1024 * 1024
    part, state_rel = d_rel + PART, d_rel + STATE
    old = _jload(dst.read_small(state_rel))
    resuming = bool(old and old.get("v") == "s1" and old.get("mode") == "delta"
                    and old.get("src") == ident
                    and hash_name_of(old) in BLOCK_HASHES
                    and dst.stat(part) is not None)
    hname = BLOCK_HASH_NAME
    if resuming:
        hname = hash_name_of(old)
        hashes = old.get("base")
        start = int(old.get("next", 0))
        base_size = old.get("base_size")
    else:
        dst_st = dst.stat(d_rel)
        if dst_st is None or dst_st.size is None or dst_st.size > size:
            return None                  # no hay base, o habria que recortar
        hashes = None
        if not isinstance(dst, FSEnd):
            m = _jload(dst.read_small(_stream_manifest_rel(d_rel)))
            if not (m and m.get("v") == 1 and m.get("size") == dst_st.size
                    and m.get("block_size") == bs and m.get("tag") == dst_st.tag
                    and isinstance(m.get("hashes"), list)
                    and hash_name_of(m) in BLOCK_HASHES):
                return None              # sin huellas validas: copia normal
            hashes = m["hashes"]
            hname = hash_name_of(m)
            if not dst.can_resume_write:
                return None              # sin escritura parcial: subida entera
        base_size = dst_st.size
        start = 0
        if dst.stat(part) is not None:
            dst.remove(part)
        # la ficha ANTES de apartar el archivo: si se corta en medio, la
        # siguiente ejecucion sabe que el parcial es el archivo viejo
        dst.write_small(state_rel, _jdump({"v": "s1", "mode": "delta", "hash": hname,
                                           "src": ident, "base": hashes, "base_size": base_size,
                                           "next": 0}))
        dst.rename(d_rel, part)
        log("  delta: solo se escriben los bloques distintos"
            + (" (huellas guardadas: se lee solo el origen)" if hashes else ""))
    bh = block_hasher(hname)
    nblocks = (size + bs - 1) // bs
    tick = Ticker(label=d_rel, weight=size or 0)
    t0 = time.time()
    done_bytes = start * bs
    PROGRESS.add(min(done_bytes, size), present=True)
    pcount["n"] += min(done_bytes, size)
    new_hashes = list((old or {}).get("new", [])) if resuming else []
    if new_hashes is not None and len(new_hashes) > start:
        new_hashes = new_hashes[:start]
    last_state = time.time()
    with src.open_read(s_rel, start * bs) as r:
        i = start
        while i < nblocks:
            if STOP.is_set():
                raise Interrupted()
            n = min(bs, size - i * bs)
            with SIDES.timed("src", n):
                data = read_exact(r, n)
            if len(data) != n:
                raise SourceChanged()
            hsh = bh(data)
            off = i * bs
            if hashes is not None:
                same = i < len(hashes) and hashes[i] == hsh and off + n <= base_size
            elif off + n <= base_size:
                with SIDES.timed("dst"):
                    same = bh(dst.read_range(part, off, n)) == hsh
            else:
                same = False
            if same:
                stats["reused"] += n
            elif off >= base_size:
                # Cola nueva: TODO el resto del origen se anade de una vez
                # (una sola escritura con su tamano exacto)
                try:
                    w = dst.open_write(part, off, size)
                except RemoteError as e:
                    if not getattr(e, "no_rest", False):
                        raise
                    _give_up_delta(dst, part, d_rel, state_rel, stats, resuming, e)
                with w:
                    while True:
                        if STOP.is_set():
                            w.abort()
                            raise Interrupted()
                        throttle(n)
                        with SIDES.timed("dst", n):
                            w.write(data)
                        stats["written"] += n
                        PROGRESS.add(n)
                        pcount["n"] += n
                        if new_hashes is not None:
                            new_hashes.append(hsh)
                        i += 1
                        if i >= nblocks:
                            break
                        n = min(bs, size - i * bs)
                        data = read_exact(r, n)
                        if len(data) != n:
                            raise SourceChanged()
                        hsh = bh(data)
                base_size = size
                dst.write_small(state_rel, _jdump({"v": "s1", "mode": "delta",
                                                   "hash": hname, "src": ident,
                                                   "base": hashes, "base_size": base_size,
                                                   "next": i, "new": new_hashes or []}))
                break
            elif not _patch_or_give_up(dst, part, off, data, base_size, d_rel,
                                       state_rel, stats, resuming):
                # El servidor recorto al reescribir: lo anterior esta bien,
                # se sigue subiendo desde aqui como una copia normal.
                log("    el servidor no permite reescribir en medio del archivo; "
                    "se sube el resto")
                st = dst.stat(part)
                cut = st.size if st and st.size is not None else 0
                if cut != off + n:
                    raise RemoteError(f"{d_rel}: tamano inesperado ({cut}) tras reescribir",
                                      transient=True)
                with dst.open_write(part, cut, size) as w:
                    rest = r
                    stats["written"] += n
                    while True:
                        b = rest.read(1 << 20)
                        if not b:
                            break
                        throttle(len(b))
                        w.write(b)
                        stats["written"] += len(b)
                        PROGRESS.add(len(b))
                        pcount["n"] += len(b)
                new_hashes = None
                break
            else:
                throttle(n)
                stats["written"] += n
            PROGRESS.add(n)
            pcount["n"] += n
            if new_hashes is not None:
                new_hashes.append(hsh)
            i += 1
            # la ficha se guarda cada 64 bloques o 30 s (no en cada bloque: con
            # miles de bloques seria un trafico enorme); al reanudar se repiten
            # como mucho esos bloques, y reescribirlos es inocuo
            if i % 64 == 0 or time.time() - last_state > 30 or i == nblocks:
                last_state = time.time()
                dst.write_small(state_rel, _jdump({"v": "s1", "mode": "delta", "hash": hname,
                                                   "src": ident, "base": hashes,
                                                   "base_size": base_size,
                                                   "next": i,
                                                   "new": new_hashes or []}))
            el = max(time.time() - t0, 0.001)
            tick(f"delta {100.0 * i / nblocks:.1f}%: {human(stats['written'])} escritos, "
                 f"{human(stats['reused'])} iguales",
                 f", {(i - start) * bs / el / 1048576:.1f} MB/s")
    tick.end()
    st = dst.stat(part)
    if st is not None and st.size is not None and st.size > size and hasattr(dst, "truncate"):
        dst.truncate(part, size)
        st = dst.stat(part)
    if st is None or st.size != size:
        raise RemoteError(f"{d_rel}: tamano final {st.size if st else None} != {size}",
                          transient=True)
    if args.verify_sha256:
        if _stream_sha(dst, part) != _stream_sha(src, s_rel):
            raise RemoteError(f"SHA-256 no coincide tras delta en {d_rel}; no se publica "
                              f"(el parcial se conserva)")
    _stream_publish(dst, part, d_rel, s_st, index, False,
                    new_hashes if new_hashes and len(new_hashes) == nblocks else None,
                    bs, size, hname=hname)
    dst.remove(state_rel)
    return stats


def make_end(info, vfs, args, create=True, dry=False):
    s = info["scheme"]
    if s in ("ftp", "ftps", "ftpes"):
        return FTPEnd(info, args.timeout, create, dry)
    if s in ("webdav", "dav", "webdavs", "davs"):
        return DAVEnd(info, args.timeout, create, dry)
    return FSEnd(vfs, vfs.base, info)


_LIMITS = {
    "ftp": ("FTP: varios archivos a la vez (una conexion cada uno); reanuda con "
            "REST/APPE; --delta "
            "reescribe bloques con REST si el servidor lo permite; la fecha solo se "
            "conserva si el servidor tiene MFMT (si no, se usa un indice en "
            ".copyresume)."),
    "dav": ("WebDAV: varios archivos a la vez; descargas reanudables (Range); "
            "subidas reanudables "
            "y --delta solo si el servidor admite actualizacion parcial "
            "(PATCH o PUT por trozos); si no, cada archivo se sube entero."),
}


def main_remote(args, flt, s_info, d_info, s_vfs=None, d_vfs=None):
    """Flujo completo cuando ORIGEN y/o DESTINO es FTP o WebDAV.
    Devuelve el codigo de salida."""
    simulate = args.dry_run or args.compare_only
    if args.fs_freeze:
        log("ERROR: --fs-freeze no se puede usar con FTP/WebDAV")
        return EXIT_USAGE
    if args.require_mount and d_info and d_info["scheme"] not in ("smb", "sftp", "scp"):
        log("ERROR: --require-mount solo con destino local")
        return EXIT_USAGE
    for info in (s_info, d_info):
        if info:
            k = "ftp" if info["scheme"].startswith("ftp") else (
                "dav" if info["scheme"] in ("webdav", "dav", "webdavs", "davs") else None)
            if k:
                log("Limitaciones " + _LIMITS[k])
    if s_info:
        log(f"Origen remoto: {describe_url(s_info)}")
        src = make_end(s_info, s_vfs, args, create=False, dry=simulate)
    else:
        src = FSEnd(LOCAL, os.path.abspath(args.origen),
                    snapshot=getattr(args, "snapshot", "auto") or "never")
    try:
        if d_info:
            log(f"Destino remoto: {describe_url(d_info)}")
            dst = make_end(d_info, d_vfs, args, create=True, dry=simulate)
        else:
            dst = FSEnd(LOCAL, os.path.abspath(args.destino))
    except BaseException:
        src.close()
        raise
    try:
        return _run_stream(args, flt, src, dst, s_info, d_info, simulate)
    finally:
        for e in (src, dst):
            try:
                e.close()
            except Exception:
                pass


def _same_place(a_info, a_end, b_info, b_end):
    """True si los dos extremos estan en el mismo servidor y uno dentro del otro."""
    if not a_info or not b_info:
        return False
    if (a_info["scheme"], a_info["host"].lower(), a_info.get("port")) != \
            (b_info["scheme"], b_info["host"].lower(), b_info.get("port")):
        return False
    pa = "/" + str(getattr(a_end, "base", "")).strip("/")
    pb = "/" + str(getattr(b_end, "base", "")).strip("/")
    return pa == pb or pa.startswith(pb.rstrip("/") + "/") or pb.startswith(pa.rstrip("/") + "/")


def _run_stream(args, flt, src, dst, s_info, d_info, simulate):
    t_start = time.time()
    bs = args.block_mb * 1024 * 1024
    # ---- origen
    root = src.stat("")
    if root is None:
        log(f"El origen no existe o no es accesible: {src.display()}")
        return EXIT_FAILED
    is_dir = root.is_dir
    if args.mirror and not is_dir:
        log("ERROR: --mirror solo se puede usar cuando ORIGEN es una carpeta")
        return EXIT_USAGE
    if _same_place(s_info, src, d_info, dst):
        log("ERROR: origen y destino no pueden ser iguales ni estar uno dentro del otro")
        return EXIT_USAGE
    if not simulate:
        watch_end(args, src)
    if isinstance(dst, FSEnd) and dst.fs is LOCAL:
        if args.require_mount:
            why = _require_mount_error(dst.root)
            if why:
                log(why)
                return EXIT_FAILED
        if args.mirror and _is_fs_root(LOCAL, dst.root):
            log("ERROR: por seguridad, --mirror no permite usar la raiz de una unidad "
                "o del sistema como destino")
            return EXIT_USAGE
    # ---- destino
    dst_root_st = dst.stat("")
    if dst_root_st is not None and not dst_root_st.is_dir:
        if d_info or is_dir:
            log("ERROR: el DESTINO apunta a un archivo; debe ser una carpeta "
                "(p. ej. .../respaldo/)")
            return EXIT_FAILED
    list_errors = []
    if is_dir:
        log("Listando el origen...")
        files, dirs, protected = walk_end(src, flt, errors=list_errors)
        pairs = [(rel, rel) for rel in sorted(files)]
        sizes = files
    else:
        name = posixpath.basename(str(src.base).replace("\\", "/").rstrip("/")) or "archivo"
        if not flt.file_ok(name):
            log(f"El archivo {name} queda excluido por los filtros; nada que copiar.")
            return EXIT_OK
        target = name
        if not d_info and dst_root_st is None and not args.destino.endswith(("/", "\\")):
            # destino local que no existe: es la ruta del archivo final
            parent = os.path.dirname(dst.root) or dst.root
            target = os.path.basename(dst.root)
            dst = FSEnd(LOCAL, parent)
            dst_root_st = dst.stat("")
        elif not d_info and dst_root_st is not None and not dst_root_st.is_dir:
            parent = os.path.dirname(dst.root)
            target = os.path.basename(dst.root)
            dst = FSEnd(LOCAL, parent)
            dst_root_st = dst.stat("")
        files, dirs, protected = {"": root}, [], []
        pairs = [("", target)]
        sizes = {"": root}
    total = sum(st.size or 0 for st in sizes.values())
    log(f"{len(pairs)} archivos ({human(total)}) y {len(dirs)} carpetas en el origen")
    if name_collisions(dirs + [d for _s, d in pairs], args):
        return EXIT_FAILED
    if dst_root_st is None:
        if simulate:
            log(f"(el destino {dst.display()} no existe: se crearia)")
        elif d_info:
            dst.ensure_base()
        elif args.sync:
            log(f"Creando destino: {dst.display()}")
            dst.ensure_base()
        else:
            log(f"El destino no existe (esta montado/conectado?): {dst.display()}")
            return EXIT_FAILED
    lock = None
    if not simulate:
        watch_end(args, dst)
    if not simulate and isinstance(dst, FSEnd):
        lock = DestLock(dst.root, args.force_unlock, dst.fs)
        try:
            through_cuts(lock.acquire, "bloqueando el destino")
        except (RuntimeError, OSError) as e:
            log(f"ERROR: {e}")
            return EXIT_USAGE
    elif not simulate:
        log("Destino remoto FTP/WebDAV: sin bloqueo; no ejecutes dos copias a la vez "
            "hacia el mismo destino.")
    try:
        return _run_stream_jobs(args, flt, src, dst, is_dir, pairs, sizes, dirs,
                                protected, simulate, bs, t_start,
                                dst_exists=dst_root_st is not None,
                                list_errors=list_errors)
    finally:
        if lock is not None:
            lock.release()


def _run_stream_jobs(args, flt, src, dst, is_dir, pairs, sizes, dirs, protected,
                     simulate, bs, t_start, dst_exists, list_errors=()):
    failed_list = [(rel + "/", f"no se pudo listar: {why}") for rel, why in list_errors]
    SIDES.reset()
    lat = (None, None)
    if not simulate:
        lat = log_latency(lambda: src.stat(""), lambda: dst.stat(""))
    # ---- destino: UNA pasada (tamanos, fechas, etiquetas y sobrantes)
    dmeta, ddirs, extras = {}, [], []
    # restos vistos en el destino (None: no se listo; no se sabe)
    dleft = set() if (not dst_exists or is_dir) else None
    if dst_exists:
        if is_dir:
            log("Escaneando el destino...")
            dfiles, ddirs, _dprot = walk_end(dst, flt, is_source=False, leftovers=dleft)
            dmeta = dfiles
            set_dest_mtime_hint([st.mtime for st in dfiles.values()])
            expected = {d for _s, d in pairs}
            prot = list(protected)
            if args.log and isinstance(dst, FSEnd) and dst.fs is LOCAL:
                lp = os.path.abspath(args.log)
                try:
                    rl = os.path.relpath(lp, dst.root)
                    if not rl.startswith(".."):
                        prot.append(rl.replace(os.sep, "/"))
                except ValueError:
                    pass                       # otra unidad
            prot = tuple(prot)
            extras = [rel for rel in dfiles if rel not in expected
                      and not any(rel == p or rel.startswith(p + "/") for p in prot)]
        else:
            for _s, d in pairs:
                st = dst.stat(d)
                if st is not None:
                    dmeta[d] = st
    for pat in flt.unused():
        log(f"  aviso: el patron {pat} no coincide con nada (revisa como esta escrito)")
    # servidores sin mayusculas/minusculas o que igualan formas Unicode: un
    # archivo 'nuevo' se sube con su nombre, asi que ante la duda, existe
    nfc = unicodedata.normalize
    dcf = {nfc("NFC", k).casefold() for k in dmeta}
    index = StreamIndex(dst, enabled=not isinstance(dst, FSEnd))
    index.no_manifest = args.no_manifest or not args.delta
    # ---- decidir (sin tocar contenidos)
    todo, skipped = [], 0
    for s_rel, d_rel in pairs:
        s_st = sizes[s_rel]
        if s_st.size is None:
            st = src.stat(s_rel)
            if st is not None:
                s_st = sizes[s_rel] = st
        if stream_up_to_date(args, s_st, dmeta.get(d_rel), dst, index, d_rel):
            if (index.enabled and index.get(d_rel) is None and not simulate
                    and not args.verify_existing_sha256):
                # igual por tamano y sin ficha: se anota ya, para detectar
                # despues un cambio del mismo tamano
                index.data[d_rel] = [s_st.size, s_st.mtime, dmeta[d_rel].size,
                                     dmeta[d_rel].tag]
                index.dirty += 1
            if args.verify_existing_sha256:
                todo.append((s_rel, d_rel, "verify"))
            else:
                skipped += 1
            continue
        todo.append((s_rel, d_rel, "copy"))
    if simulate:
        if args.compare_only and not args.dry_run:
            log("Modo comparacion: solo se informa, no se copia ni se crea nada.")
        pend = 0
        verb = ("se subiria" if not isinstance(dst, FSEnd) else
                "se descargaria" if not isinstance(src, FSEnd) else "se copiaria")
        for s_rel, d_rel, what in todo:
            if what == "copy":
                pend += sizes[s_rel].size or 0
                log(f"COPIAR     {human(sizes[s_rel].size or 0):>10}  {d_rel}  ({verb})")
        for d in dirs:
            if d not in set(ddirs) and not args.no_empty_dirs:
                log(f"CREAR CARPETA  {d}")
        if args.mirror:
            for rel in extras:
                log(f"{'ELIMINAR' if args.mirror_delete_delay == 0 else 'CUARENTENA':12} {rel}")
        ncopy = sum(1 for t in todo if t[2] == "copy")
        log(f"\n{ncopy} archivos por copiar ({human(pend)}) de {len(pairs)}; "
            f"{skipped} ya al dia.")
        if args.compare_only:
            log(f"Comparacion: {len(pairs) - ncopy} iguales, {ncopy} distintos.")
        return EXIT_OK
    # ---- carpetas
    folder_failed = 0
    if not args.no_empty_dirs:
        have = set(ddirs)
        for d in dirs:
            if d in have:
                continue
            try:
                retry_io(lambda d=d: dst.makedirs(d), threading.Event(),
                         f"creando carpeta {d}")
            except (OSError, RemoteError) as e:
                log(f"  ERROR: no se pudo crear la carpeta {d}: {e}")
                folder_failed += 1
                failed_list.append((d + "/", "carpeta"))
    # ---- copiar
    todo_bytes = sum(sizes[s].size or 0 for s, _d, w in todo if w == "copy")
    done_pairs = [d for _s, d in pairs if d not in {t[1] for t in todo}]
    pre_bytes = sum((dmeta[d].size or 0) for d in done_pairs if d in dmeta)
    PROGRESS.start(todo_bytes + pre_bytes, len(todo) + len(done_pairs),
                   present_bytes=pre_bytes, present_files=len(done_pairs))
    show_each = len(todo) <= 500
    ask_mode = {"v": "ask"}
    totals = {"written": 0, "reused": 0}
    statuses = []
    tlock = threading.Lock()

    def one(s_rel, d_rel, what, src, dst):
        """Copia un archivo con esas conexiones. "stop" si se paro (Ctrl+C)."""
        s_st = sizes[s_rel]
        if what == "verify":
            try:
                same = _stream_sha(src, s_rel) == _stream_sha(dst, d_rel)
            except (OSError, RemoteError) as e:
                log(f"  aviso: no se pudo verificar {d_rel} ({e}); se copiara")
                same = False
            if same:
                statuses.append("skipped")
                PROGRESS.file_done()
                return None
            log(f"  {d_rel}: mismo tamano y fecha pero distinto contenido; se copiara")
            PROGRESS.adjust(s_st.size or 0)
        if args.ask and dmeta.get(d_rel) is not None:
            if ask_mode["v"] == "skip":
                statuses.append("skipped")
                return None
            if ask_mode["v"] == "ask":
                ans = ask_replace(d_rel)
                if ans in ("no", "skip"):
                    if ans == "skip":
                        ask_mode["v"] = "skip"
                    log(f"  omitido por el usuario: {d_rel}")
                    statuses.append("skipped")
                    PROGRESS.add(s_st.size or 0, present=True)
                    PROGRESS.file_done()
                    return None
                if ans == "always":
                    ask_mode["v"] = "replace"
        parent = posixpath.dirname(d_rel)
        t_file = time.time()
        pcount = {"n": 0}
        # si el contenido NO coincidia (--verify-existing-sha256) no se puede
        # fiar de las huellas guardadas: copia entera
        delta = bool(args.delta) and dmeta.get(d_rel) is not None and what != "verify"
        if what == "verify":
            try:
                dst.remove(_stream_manifest_rel(d_rel))
            except (OSError, RemoteError):
                pass
        try:
            if parent:
                retry_io(lambda: dst.makedirs(parent), threading.Event(),
                         f"creando carpeta de {d_rel}")

            # el escaneo ya dice si hay parcial o ficha (solo vale para el
            # primer intento: un reintento puede haber dejado algo)
            fresh = {"v": dleft is not None and not any(
                (d_rel + sfx).casefold() in dleft for sfx in (PART, STATE))}
            new = (dleft is not None
                   and nfc("NFC", d_rel).casefold() not in dcf)

            def go():
                PROGRESS.add(-pcount["n"], present=True)
                pcount["n"] = 0
                first, fresh["v"] = fresh["v"], False
                return stream_copy(src, s_rel, s_st, dst, d_rel, args, index,
                                   delta, pcount, fresh=first, new=new)
            res = retry_io(go, threading.Event(), f"copiando {d_rel}")
            with tlock:
                totals["written"] += res["written"]
                totals["reused"] += res["reused"]
            statuses.append("copied")
            PROGRESS.file_done()
            _file_done_line(d_rel, s_st.size or 0, res, time.time() - t_file,
                            console=show_each or (s_st.size or 0) > bs)
        except Interrupted:
            return "stop"
        except (SourceChanged, SourceGone):
            log(f"  ERROR {d_rel}: el origen cambio o desaparecio durante la copia")
            failed_list.append((d_rel, "origen cambio durante la copia"))
            statuses.append("failed")
            PROGRESS.adjust(-max(0, (s_st.size or 0) - pcount["n"]))
            PROGRESS.file_done()
        except (RemoteError, OSError) as e:
            transient = is_transient_io_error(e)
            log(f"  ERROR {d_rel}{': red no recuperada' if transient else ''}: {e}"
                + ("; se conserva el parcial" if transient else ""))
            failed_list.append((d_rel, str(e)))
            statuses.append("failed")
            PROGRESS.adjust(-max(0, (s_st.size or 0) - pcount["n"]))
            PROGRESS.file_done()
        finally:
            if STOP.is_set():               # Ctrl+C: que no se pierda el indice
                try:
                    index.save(dst)
                except (OSError, RemoteError):
                    pass

    # cuantos a la vez: cada uno con su conexion (--file-threads; por defecto
    # 4, y 8 con un lado lejos, VPN). Si el servidor no admite tantas
    # conexiones, se usan las que acepte. Con --ask, de uno en uno.
    nwork = args.file_threads or (
        8 if max(x or 0 for x in lat) >= FAR_FILES_RTT else 4)
    if args.ask or len(todo) <= 1:
        nwork = 1
    nwork = max(1, min(nwork, len(todo)))
    ends = [(src, dst)]

    def more_ends():
        s_c = src.clone() if hasattr(src, "clone") else src
        try:
            return s_c, (dst.clone() if hasattr(dst, "clone") else dst)
        except BaseException:
            if s_c is not src:
                s_c.close()
            raise
    if nwork > 1 and not STOP.is_set():
        # las conexiones se abren a la vez (cada una son varios viajes)
        refused = None
        with _Pool(max_workers=nwork - 1) as ex:
            for f in [ex.submit(more_ends) for _ in range(nwork - 1)]:
                try:
                    ends.append(f.result())
                except (OSError, RemoteError) as e:
                    refused = e
        if refused is not None:
            log(f"  aviso: el servidor no admite mas conexiones a la vez ({refused}); "
                f"se usan {len(ends)}")
    if todo:
        section("Copia")
    if len(ends) > 1:
        log(f"Plan: {len(todo)} archivos, {len(ends)} a la vez (una conexion cada uno)")
    try:
        if len(ends) == 1:
            for s_rel, d_rel, what in todo:
                if STOP.is_set() or one(s_rel, d_rel, what, src, dst) == "stop":
                    break
        else:
            jobs_q = deque(todo)

            def worker(w_src, w_dst):
                while not STOP.is_set():
                    try:
                        job = jobs_q.popleft()
                    except IndexError:
                        return
                    if one(*job, w_src, w_dst) == "stop":
                        return
            run_all([(worker, ws, wd) for ws, wd in ends], len(ends))
    finally:
        for ws, wd in ends[1:]:
            for e, main in ((ws, src), (wd, dst)):
                if e is not main:
                    try:
                        e.close()
                    except Exception:
                        pass
    index.save()
    # nuevos que el servidor no guardo enteros (lo dice el listado de su
    # carpeta al guardar el indice; ya estan borrados): otra vez, hasta 2
    redo = {d_rel: (s_rel, what) for s_rel, d_rel, what in todo}
    for _ in range(2):
        if not index.bad or STOP.is_set():
            break
        bad, index.bad = index.bad, []
        for rel, why in bad:
            log(f"  {rel}: {why}; se repite")
            statuses.remove("copied")
            PROGRESS.adjust(sizes[redo[rel][0]].size or 0)
            if one(redo[rel][0], rel, redo[rel][1], src, dst) == "stop":
                break
        index.save()
    if STOP.is_set():
        raise KeyboardInterrupt
    copied = statuses.count("copied") - len(index.bad)
    skipped += statuses.count("skipped")
    failed = folder_failed + statuses.count("failed") + len(list_errors) + len(index.bad)
    for rel, why in index.bad:
        log(f"  ERROR {rel}: {why}; se repetira en la proxima ejecucion")
        failed_list.append((rel, why))
    # ---- espejo
    if args.mirror and extras:
        if failed:
            log("No se aplica la limpieza mirror porque hubo errores.")
        else:
            failed += _stream_mirror(args, dst, extras, index)
    if index.dirty:
        index.save()
    UI.finish()
    log_finish(copied, skipped, failed, t_start, totals, failed_list)
    return EXIT_FAILED if failed else EXIT_OK


def _stream_mirror(args, dst, extras, index):
    """--mirror en un destino FTP/WebDAV/SMB/SFTP del ejecutor de flujos:
    sobrantes a DESTINO/.mirror-trash/<fecha>/ (o borrados con delay 0) y
    purga de cuarentenas caducadas. Devuelve el numero de errores."""
    errors = 0
    run = time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(4).hex()
    log(f"Aplicando espejo: {len(extras)} sobrantes...")
    for rel in extras:
        try:
            if args.mirror_delete_delay > 0:
                target = f"{TRASH_DIR}/{run}/{rel}"
                dst.makedirs(posixpath.dirname(target))
                r = dst.rename(rel, target)
                if r is not True and r is not None:
                    raise RemoteError(f"no se pudo mover (HTTP {r})")
                log(f"  a cuarentena ({args.mirror_delete_delay} dias): {rel}")
            else:
                dst.remove(rel, strict=True)
                log(f"  eliminado del destino (mirror): {rel}")
            index.drop(rel)
        except (OSError, RemoteError) as e:
            errors += 1
            log(f"  ERROR: no se pudo retirar {rel}: {e}")
    if args.mirror_delete_delay > 0:
        cutoff = time.time() - args.mirror_delete_delay * 86400
        try:
            for name, kind, _s, _m, _t in dst.list_dir(TRASH_DIR):
                t = _run_dir_time(name)
                if kind == "dir" and t is not None and t <= cutoff:
                    dst.rmtree(f"{TRASH_DIR}/{name}")
                    log(f"  cuarentena caducada eliminada: {name}")
        except (OSError, RemoteError):
            pass
    return errors


# ---------------------------------------------------------------- progreso global

class GlobalProgress:
    """Contador de TODA la copia. El total es TODO el origen: lo que ya estaba
    en el destino (archivos al dia, bloques de una ejecucion anterior) cuenta
    como hecho desde el principio, asi el porcentaje llega al 100 %. La
    velocidad y el tiempo restante salen solo de lo que se mueve ahora (media
    del ultimo minuto)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.total = self.done = self.moved = 0
        self.files = self.files_done = 0
        self.t0 = time.time()
        self.samples = deque()
        self.active = False

    def start(self, total_bytes, nfiles, present_bytes=0, present_files=0):
        with self.lock:
            self.total = max(0, total_bytes)
            self.done = max(0, present_bytes)
            self.moved = 0
            self.files, self.files_done = nfiles, present_files
            self.t0 = time.time()
            self.samples = deque([(self.t0, 0)])
            self.active = nfiles > 0
        if self.active:
            UI.poke()

    def add(self, n, present=False):
        """n bytes hechos; present=True si ya estaban (no cuentan para la
        velocidad)."""
        if n:
            with self.lock:
                self.done += n
                if not present:
                    self.moved += n

    def adjust(self, n):
        with self.lock:
            self.total = max(0, self.total + n)

    def file_done(self):
        with self.lock:
            self.files_done += 1

    def status(self, compact=False):
        with self.lock:
            now = time.time()
            done = min(self.done, self.total) if self.total else self.done
            total = self.total
            self.samples.append((now, self.moved))
            while len(self.samples) > 2 and now - self.samples[0][0] > 60:
                self.samples.popleft()
            t0, m0 = self.samples[0]
            elapsed = now - self.t0
            moved = self.moved
            files, files_done = self.files, min(self.files_done, self.files)
        span = now - t0
        speed = max(0.0, (moved - m0) / span) if span > 1 else 0.0
        if speed <= 0 and elapsed > 1:
            speed = moved / elapsed
        pct = 100.0 * done / total if total else 100.0
        if total <= done:
            eta = "0s"
        elif elapsed >= 10 and speed > 1024:
            eta = f"~{human_time((total - done) / speed)}"
        else:
            eta = "(calculando)"
        if compact:
            return (f"{pct:.1f}% {human(done)}/{human(total)} | {files_done}/{files} | "
                    f"{speed / 1048576:.1f} MB/s | quedan {eta}")
        return (f"TOTAL {pct:5.1f}% {human(done)} de {human(total)} | "
                f"{files_done} de {files} archivos | {speed / 1048576:.1f} MB/s | "
                f"lleva {human_time(elapsed)} | quedan {eta}")


PROGRESS = GlobalProgress()


class _SideTimes:
    """Cuanto tiempo pasan los hilos esperando al ORIGEN (leer) y al DESTINO
    (escribir, forzar a disco, comparar), para decir al final cual de los
    dos limita la copia."""

    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.t = {"src": 0.0, "dst": 0.0}
            self.b = {"src": 0, "dst": 0}

    def add(self, side, secs, nbytes=0):
        with self.lock:
            self.t[side] += secs
            self.b[side] += nbytes

    @contextlib.contextmanager
    def timed(self, side, nbytes=0):
        t0 = time.perf_counter()
        ok = False
        try:
            yield
            ok = True
        finally:
            self.add(side, time.perf_counter() - t0, nbytes if ok else 0)

    def summary(self, wall):
        """Linea para el resumen (o None si hay poco que medir)."""
        with self.lock:
            ts, td = self.t["src"], self.t["dst"]
            bs_, bd = self.b["src"], self.b["dst"]
        busy = ts + td
        if busy < 1.0 or max(bs_, bd) < 8 * 1024 * 1024 or wall <= 0:
            return None
        par = max(busy / wall, 1e-9)       # hilos esperando a la vez, de media
        ps, pd = ts / busy, td / busy
        cap = []
        for name, t, b in (("origen", ts, bs_), ("destino", td, bd)):
            pct = 100.0 * t / busy
            rate = f", ~{human(b / (t / par))}/s" if t > 0.05 and b else ""
            cap.append(f"{name} {pct:.0f} %{rate}")
        if pd >= 0.7:
            verdict = "es el DESTINO"
        elif ps >= 0.7:
            verdict = "es el ORIGEN"
        else:
            verdict = "son los dos lados"
        return f"El limite {verdict} (tiempo esperando a cada lado: {cap[0]}; {cap[1]})"


SIDES = _SideTimes()


def probe_latency(stat_fn, tries=3):
    """Tiempo de respuesta de un lado (la mejor de unas pocas consultas
    pequenas), en segundos, o None si falla. "No existe" tambien es una
    respuesta (el destino aun sin crear)."""
    best = None
    for _ in range(tries):
        t0 = time.perf_counter()
        try:
            stat_fn()
        except FileNotFoundError:
            pass
        except Exception:
            return best
        dt = time.perf_counter() - t0
        best = dt if best is None else min(best, dt)
    return best


def _ms(sec):
    if sec is None:
        return "?"
    return "<1 ms" if sec < 0.001 else f"{sec * 1000:.0f} ms"


def log_latency(src_fn, dst_fn):
    """Linea con lo que tarda en responder cada lado (lejos = VPN)."""
    ls, ld = probe_latency(src_fn), probe_latency(dst_fn)
    log(f"Respuesta (una consulta): origen {_ms(ls)}, destino {_ms(ld)}")
    return ls, ld


class _RangeReader(_Closing):
    """Lectura con seek sobre FTP/WebDAV: mientras las lecturas son
    consecutivas sigue el mismo flujo (RETR/GET); si se salta a otra
    posicion, abre otro desde ahi (REST/Range)."""

    def __init__(self, sfs, path):
        self.sfs, self.path = sfs, path
        self.pos = 0
        self._r = None
        self._rpos = -1

    SKIP_MAX = 4 * 1024 * 1024

    def seek(self, pos, whence=0):
        if whence == 2:
            pos = self.sfs.getsize(self.path) + pos
        elif whence == 1:
            pos = self.pos + pos
        self.pos = pos
        return pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        end = self.sfs.end()
        if getattr(end, "kind", "") == "dav" and n is not None and n >= 0:
            # WebDAV: rango exacto en la misma conexion (keep-alive); asi no
            # hay que descargar el resto del archivo para cerrar.
            self._drop()
            data = self.sfs._w(end.read_range, self.path, self.pos, n)
            self.pos += len(data)
            return data
        gap = self.pos - self._rpos
        if self._r is not None and 0 < gap <= self.SKIP_MAX:
            # hueco pequeno hacia delante: leer y descartar es mucho mas
            # barato que cancelar la transferencia y abrir otra (REST)
            try:
                if len(read_exact(self._r, gap)) == gap:
                    self._rpos = self.pos
                else:
                    self._drop()
            except (RemoteError, OSError, EOFError):
                self._drop()
        if self._r is None or self._rpos != self.pos:
            self._drop()
            self.sfs._quiesce()
            self._r = self.sfs._w(end.open_read, self.path, self.pos)
            self._rpos = self.pos
            self.sfs._tls.active = self
        try:
            if n is None or n < 0:
                parts = []
                while True:
                    b = self._r.read(1 << 20)
                    if not b:
                        break
                    parts.append(b)
                data = b"".join(parts)
            else:
                data = read_exact(self._r, n)
        except RemoteError as e:
            self._r = None
            raise OSError(errno.ECONNRESET if e.transient else errno.EPROTO, str(e)) from None
        self.pos += len(data)
        self._rpos = self.pos
        return data

    def readline(self, limit=-1):
        out = bytearray()
        while limit < 0 or len(out) < limit:
            b = self.read(1)
            if not b:
                break
            out += b
            if b == b"\n":
                break
        return bytes(out)

    def _drop(self):
        r, self._r = self._r, None
        if getattr(self.sfs._tls, "active", None) is self:
            self.sfs._tls.active = None
        if r is not None:
            try:
                r.close()
            except Exception:
                pass

    def close(self):
        self._drop()


class _SpoolWriter(_Closing):
    """Escritura en FTP/WebDAV: se prepara en un temporal (en memoria hasta
    64 MB) y se sube entero al cerrar (STOR, o PUT con su tamano)."""

    def __init__(self, sfs, path, mtime=None):
        self.sfs, self.path, self.mtime = sfs, path, mtime
        self.tmp = tempfile.SpooledTemporaryFile(max_size=64 * 1024 * 1024)
        self.closed = False

    def write(self, b):
        return self.tmp.write(b)

    def flush(self):
        pass

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            size = self.tmp.seek(0, 2)
            self.tmp.seek(0)
            self.sfs._quiesce()
            with self.sfs.end().open_write(self.path, 0, size, self.mtime) as w:
                while True:
                    b = self.tmp.read(1 << 20)
                    if not b:
                        break
                    w.write(b)
        finally:
            self.tmp.close()

    def discard(self):
        self.closed = True
        self.tmp.close()

    _abandon = discard


class StreamFS(_RemoteFS):
    """FTP/FTPS/WebDAV con la interfaz de sistema de archivos que usa el
    repositorio de copias (y su restauracion). Una conexion por hilo: ftplib
    y http.client no admiten varios hilos sobre la misma conexion. Las rutas
    son relativas a la carpeta de la URL ("" = la propia carpeta)."""
    base = ""

    def __init__(self, info, args, create=True, dry=False):
        self.info = info
        self.scheme = info["scheme"]
        self._mk = lambda: make_end(info, None, args, create=create, dry=dry)
        self._tls = threading.local()
        self._all = []
        self._lock = threading.Lock()
        first = self.end()
        if create and not dry and first.stat("") is None:
            first.ensure_base()

    def end(self):
        e = getattr(self._tls, "e", None)
        if e is None:
            e = self._mk()
            self._tls.e = e
            with self._lock:
                self._all.append(e)
        return e

    def _quiesce(self):
        """Cierra la lectura en curso de este hilo antes de usar la conexion
        para otra cosa (en FTP no se puede mandar otra orden en medio de una
        transferencia)."""
        r = getattr(self._tls, "active", None)
        if r is not None:
            r._drop()

    def _w(self, fn, *a):
        if getattr(fn, "__name__", "") not in ("open_read", "read_range"):
            self._quiesce()
        try:
            return fn(*a)
        except RemoteError as e:
            if e.transient:
                raise OSError(errno.ECONNRESET, str(e)) from None
            raise OSError(errno.EPROTO, str(e)) from None

    # --- rutas
    def join(self, a, *p):
        parts = [x.replace("\\", "/").strip("/") for x in (a,) + p]
        return "/".join(x for x in parts if x)

    def dirname(self, p):
        return p.rsplit("/", 1)[0] if "/" in p.strip("/") else ""

    def basename(self, p):
        return p.rstrip("/").rsplit("/", 1)[-1]

    def key(self, p):
        return p.strip("/")

    def display(self, p):
        return self.end().display(p)

    def location(self, p):
        return describe_url(self.info).rstrip("/").lower() + ("/" + p if p else "")

    # --- metadatos
    def stat(self, p):
        st = self._w(self.end().stat, p)
        if st is None:
            raise FileNotFoundError(errno.ENOENT, f"no existe: {self.display(p)}")
        mode = statmod.S_IFDIR if st.is_dir else statmod.S_IFREG
        mt = st.mtime or 0
        return FStat(st.size or 0, mt, mt, mode)

    # --- contenido
    def open(self, p, mode="rb"):
        if mode == "rb":
            if not self.exists(p):
                raise FileNotFoundError(errno.ENOENT, f"no existe: {self.display(p)}")
            return _RangeReader(self, p)
        if mode == "wb":
            return _SpoolWriter(self, p)
        raise OSError(errno.EOPNOTSUPP, f"{self.scheme}: modo {mode} no disponible")

    def create_excl(self, p):
        # FTP/WebDAV no tienen creacion exclusiva: comprobar y crear (una
        # ventana muy pequena; se documenta).
        if self.exists(p):
            raise FileExistsError(errno.EEXIST, f"ya existe: {self.display(p)}")
        return _SpoolWriter(self, p)

    def sync(self, f):
        pass

    def truncate(self, p, size):
        raise OSError(errno.EOPNOTSUPP, f"{self.scheme}: no se puede recortar")

    def utime(self, p, atime_ns, mtime_ns):
        self._w(self.end().set_mtime, p, mtime_ns)

    # --- estructura
    def replace(self, a, b):
        self._w(self.end().publish, a, b)

    move = replace

    def remove(self, p):
        if not self.exists(p):
            raise FileNotFoundError(errno.ENOENT, f"no existe: {self.display(p)}")
        self._w(self.end().remove, p)

    def rmdir(self, p):
        if self.scandir(p):
            raise OSError(errno.ENOTEMPTY, f"carpeta no vacia: {self.display(p)}")
        self._w(self.end().rmtree, p)

    def rmtree(self, p):
        self._w(self.end().rmtree, p)

    def makedirs(self, p):
        if p:
            self._w(self.end().makedirs, p)

    def listdir(self, p):
        return [n for n, _k, _l, _s, _m in self.scandir(p)]

    def scandir(self, p):
        if p and not self.isdir(p):
            raise FileNotFoundError(errno.ENOENT, f"no existe: {self.display(p)}")
        return [(n, k, False, s, m) for n, k, s, m, _t in self._w(self.end().list_dir, p)
                if _safe_name(n)]

    def close(self):
        with self._lock:
            ends, self._all = self._all, []
        for e in ends:
            try:
                e.close()
            except Exception:
                pass


# ================================================================ COPIAS DE SEGURIDAD
# Repositorio de copias versionadas POR BLOQUES con deduplicacion global.
#
#  - Cada archivo se trocea en bloques (1 MiB por defecto) y cada bloque se
#    guarda UNA sola vez en todo el repositorio (nombre = su SHA-256), sea
#    de la version o del archivo que sea: un disco virtual de 200 GB que
#    cambia 30 MB ocupa ~30 MB mas por copia; un archivo duplicado o
#    renombrado, nada.
#  - Cada copia es COMPLETA por si misma (apunta a sus bloques; no es una
#    cadena de diferencias): un bloque danado solo afecta a los archivos que
#    contienen exactamente ese bloque, no a las copias posteriores.
#  - Los bloques van comprimidos con zlib nivel 1 (el mas rapido) SOLO si
#    compensa, y agrupados en PAQUETES de ~32 MB en el orden del archivo:
#    escribir y restaurar son lecturas/escrituras secuenciales.
#  - Las carpetas (arboles) y las listas de bloques son bloques tambien: una
#    carpeta que no cambio no ocupa nada en la copia siguiente.
#  - Incremental (lo que no cambio ni se lee) y reanudable (lo subido se
#    reutiliza si se corta).
#
# Resistencia a la corrupcion ("que se pueda recuperar algo"):
#  - PARIDAD por paquete: un bloque danado de cada grupo de --parity bloques
#    (16 por defecto, ~6 % de espacio) se reconstruye al vuelo.
#  - COPIA DOBLE de arboles, listas, fichas de copia y configuracion, en
#    paquetes distintos.
#  - Paquetes AUTODESCRIPTIVOS (llevan su indice al final): --check --repair
#    regenera los indices aunque se pierdan.
#  - --check --repair reescribe sanos los bloques reparados; --repair-from
#    CARPETA rescata bloques identicos de otra carpeta (p. ej. el origen).
#  - Restauracion de RESCATE: un bloque irrecuperable no tira el archivo: se
#    extrae lo demas, el hueco va a ceros y se guarda como NOMBRE.DANADO con
#    un informe de los bytes afectados.
#
# Estructura del repositorio (local, UNC, smb://, sftp://, ftp:// o webdav://):
#   copyresume-repo.json (+ .copia)          configuracion
#   snapshots/<AAAAMMDD-HHMMSS>-<id>.json    una por copia (+ snapshots-copia/)
#   packs/<xx>/<id>.pack                     bloques + su indice al final
#   packs/<xx>/<id>.par                      paridad de ese paquete
#   index/*.idx                              que bloque esta en que paquete
# =====================================================================

REPO_FILE = "copyresume-repo.json"
REPO_PACK_TARGET = 32 * 1024 * 1024
REPO_INLINE_CHUNKS = 64          # listas de bloques mas largas -> bloque aparte
CODEC_RAW, CODEC_ZLIB = 0, 1
KIND_DATA, KIND_TREE, KIND_LIST = 0, 1, 2
_IDX_MAGIC = b"CRIDX1\n"
_IDX_REC = struct.Struct("<32sIQIIBB")
_PACK_END = b"CRPACK1E"          # final de un paquete: <json indice><8 bytes len><magic>
_PAR_MAGIC = b"CRPAR1\n"


def _compress(data):
    """zlib nivel 1 solo si ahorra al menos un 10 % (se prueba antes con una
    muestra de 64 KB: los datos ya comprimidos no gastan CPU)."""
    n = len(data)
    if n < 512:
        return CODEC_RAW, data
    if n > 131072:
        sample = data[:65536]
        if len(zlib.compress(sample, 1)) > 0.9 * len(sample):
            return CODEC_RAW, data
    c = zlib.compress(data, 1)
    if len(c) <= 0.9 * n:
        return CODEC_ZLIB, c
    return CODEC_RAW, data


def _decompress(codec, data, raw_len):
    if codec == CODEC_RAW:
        return data
    if codec == CODEC_ZLIB:
        # nunca mas de lo que dice el indice (un bloque manipulado no puede
        # agotar la memoria); si sobra, el bloque esta danado
        d = zlib.decompressobj()
        out = d.decompress(data, max(raw_len, 0) + 1)
        if len(out) > raw_len or d.unconsumed_tail:
            raise RepoError("bloque danado (tamano distinto al del indice)")
        return out
    raise RepoError(f"compresion desconocida ({codec})")


class RepoError(RuntimeError):
    pass


class Repo:
    """Repositorio de copias sobre cualquier sistema de archivos."""

    def __init__(self, fs, root):
        self.fs, self.root = fs, root
        self.cfg = None
        self.index = {}           # hash -> (pack_no, off, slen, rlen, codec, kind)
        self.alt = {}             # hash -> [otras ubicaciones] (copias)
        self.packs = []           # pack_no -> nombre
        self.pack_no = {}
        self.idx_files = []
        self.lock = threading.Lock()
        self.pending = set()
        self._q = None
        self._qs = []
        self._wthreads = []
        self._werr = []
        self._meta = None         # paquete de copias de arboles (hilo principal)
        self._tree_cache = {}
        self._par_cache = {}
        self._readers = threading.local()
        self._reader_sets = []    # caches de todos los hilos (para cerrarlas)
        self._rlock = threading.Lock()
        self.repaired = 0
        self.index_bad = []       # indices que no se pudieron leer (load_index)
        self.trailer_bad = set()  # paquetes con el indice final danado
        self._wtl = threading.local()
        self._wnext = 0
        self.added = set()
        self.new_stored = 0
        self.new_raw = 0
        self.new_chunks = 0

    # --- rutas
    def p(self, *parts):
        return self.fs.join(self.root, *parts)

    def pack_path(self, pname, ext=".pack"):
        return self.p("packs", pname[:2], pname + ext)

    # --- abrir / crear
    def exists(self):
        return (self.fs.isfile(self.p(REPO_FILE))
                or self.fs.isfile(self.p(REPO_FILE + ".copia")))

    @property
    def parity(self):
        return int((self.cfg or {}).get("parity", 16))

    def init(self, chunk_size, parity=16):
        if self.exists():
            raise RepoError("ya hay un repositorio de copias en ese destino")
        self.fs.makedirs(self.root)
        try:
            if any(n != LOCK_FILE for n in self.fs.listdir(self.root)):
                raise RepoError(
                    "el destino no esta vacio: un repositorio de copias necesita "
                    "una carpeta propia (o vacia)")
        except FileNotFoundError:
            pass
        for d in ("snapshots", "snapshots-copia", "packs", "index"):
            self.fs.makedirs(self.p(d))
        cfg = {"v": 1, "format": "copyresume-backup", "chunk_size": chunk_size,
               "hash": "sha256", "compression": "zlib-1", "parity": parity,
               "created": time.strftime("%Y-%m-%d %H:%M:%S"),
               "id": os.urandom(16).hex()}
        data = json.dumps(cfg, indent=1).encode()
        self._write_atomic(self.p(REPO_FILE), data)
        self._write_atomic(self.p(REPO_FILE + ".copia"), data)
        self.cfg = cfg
        return self

    def open(self):
        last = None
        for name in (REPO_FILE, REPO_FILE + ".copia"):
            try:
                with self.fs.open(self.p(name), "rb") as f:
                    cfg = json.loads(f.read().decode("utf-8"))
                if cfg.get("format") != "copyresume-backup" or cfg.get("v") != 1:
                    raise RepoError("formato de repositorio desconocido (version mas nueva?)")
                self.cfg = cfg
                if name != REPO_FILE:
                    log("  aviso: la configuracion del repositorio estaba danada; "
                        "se usa su copia")
                return self
            except FileNotFoundError as e:
                last = e
            except (OSError, ValueError, UnicodeDecodeError) as e:
                last = e
        if isinstance(last, FileNotFoundError):
            raise RepoError(f"no hay un repositorio de copias en "
                            f"{self.fs.display(self.root)} (se crea con --backup)")
        raise RepoError(f"configuracion del repositorio ilegible: {last}")

    @property
    def chunk_size(self):
        return int(self.cfg["chunk_size"])

    def save_cfg(self):
        """Guarda la configuracion (y su copia)."""
        data = json.dumps(self.cfg, indent=1).encode()
        self._write_atomic(self.p(REPO_FILE), data)
        self._write_atomic(self.p(REPO_FILE + ".copia"), data)

    def _write_atomic(self, path, data):
        tmp = path + ".tmp"
        with self.fs.open(tmp, "wb") as f:
            f.write(data)
            self.fs.sync(f)
        self.fs.replace(tmp, path)

    def _read(self, path):
        with self.fs.open(path, "rb") as f:
            return f.read()

    # --- indice
    def load_index(self):
        self.index, self.alt, self.packs, self.pack_no, self.idx_files = {}, {}, [], {}, []
        try:
            names = sorted(n for n in self.fs.listdir(self.p("index")) if n.endswith(".idx"))
        except FileNotFoundError:
            names = []
        bad = []
        for name in names:
            try:
                self._parse_idx(self._read(self.p("index", name)), name)
                self.idx_files.append(name)
            except FileNotFoundError:
                continue
            except Exception as e:          # cualquier dano: se anota
                bad.append((name, e))
        self.index_bad = bad
        if bad:
            log(f"  aviso: {len(bad)} indices ilegibles; usa --check --repair para "
                f"regenerarlos desde los paquetes")
        return len(self.index)

    def _add_entry(self, h, ent):
        cur = self.index.get(h)
        if cur is None:
            self.index[h] = ent
        elif cur[:2] != ent[:2]:
            lst = self.alt.setdefault(h, [])
            if all(a[:2] != ent[:2] for a in lst):
                lst.append(ent)

    def _pack_number(self, pname):
        if pname not in self.pack_no:
            self.pack_no[pname] = len(self.packs)
            self.packs.append(pname)
        return self.pack_no[pname]

    def _parse_idx(self, raw, name):
        if not raw.startswith(_IDX_MAGIC):
            raise RepoError(f"indice danado: {name}")
        nl = raw.index(b"\n", len(_IDX_MAGIC))
        head = json.loads(raw[len(_IDX_MAGIC):nl].decode("utf-8"))
        local = [self._pack_number(pn) for pn in head["packs"]]
        body = memoryview(raw)[nl + 1:]
        if len(body) % _IDX_REC.size:
            raise RepoError(f"indice danado (cortado): {name}")
        recs = []
        for h, pn, off, slen, rlen, codec, kind in _IDX_REC.iter_unpack(body):
            if pn >= len(local):
                raise RepoError(f"indice danado: {name}")
            recs.append((bytes(h), (local[pn], off, slen, rlen, codec, kind)))
        for h, ent in recs:
            self._add_entry(h, ent)

    @staticmethod
    def _idx_bytes(pack_names, entries):
        head = json.dumps({"packs": pack_names}).encode("utf-8")
        return (_IDX_MAGIC + head + b"\n"
                + b"".join(_IDX_REC.pack(h, pn, off, sl, rl, c, k)
                           for h, pn, off, sl, rl, c, k in entries))

    def all_entries(self):
        for h, ent in self.index.items():
            yield h, ent
        for h, lst in self.alt.items():
            for ent in lst:
                yield h, ent

    def has(self, h):
        return h in self.index

    def write_full_index(self):
        """Un unico indice con todo (primarias y copias); borra los demas."""
        used = sorted({ent[0] for _h, ent in self.all_entries()})
        remap = {pn: i for i, pn in enumerate(used)}
        entries = [(h, remap[e[0]], e[1], e[2], e[3], e[4], e[5])
                   for h, e in self.all_entries()]
        name = time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(4).hex() + "-all.idx"
        self._write_atomic(self.p("index", name),
                           self._idx_bytes([self.packs[pn] for pn in used], entries))
        for old in list(self.idx_files):
            if old != name:
                remove_quiet(self.p("index", old), self.fs)
        self.idx_files = [name]
        return {self.packs[pn] for pn in used}

    def compact_index(self, min_files=64):
        if len(self.idx_files) >= min_files:
            self.write_full_index()

    # --- escritura: hilos escritores (datos) + paquete de copias (metadatos)
    def start_writers(self, n):
        """Los bloques nuevos se comprimen en paralelo y se envian, EN ORDEN,
        a 'n' hilos escritores; cada uno anade a su propio paquete. Asi los
        archivos abiertos viven siempre en el mismo hilo (y conexion)."""
        import queue
        self._werr = []
        n = max(1, n)
        self._qs = [queue.Queue(maxsize=16) for _ in range(n)]
        self._q = self._qs[0]
        self._wthreads = [threading.Thread(target=self._writer_loop, args=(q,), daemon=True)
                          for q in self._qs]
        for t in self._wthreads:
            t.start()

    def _queue(self):
        """Cola del hilo que guarda: todos los bloques de un archivo van al
        MISMO escritor (y paquete), en orden: restaurar es secuencial."""
        i = getattr(self._wtl, "i", None)
        if i is None:
            with self.lock:
                i = self._wtl.i = self._wnext
                self._wnext += 1
        return self._qs[i % len(self._qs)]

    def _writer_loop(self, q):
        w = _PackWriter(self)
        try:
            while True:
                item = q.get()
                if item is None:
                    break
                if not self._werr:
                    w.add(*item)
            if not self._werr:
                w.finish()
            else:
                w.abort()
        except BaseException as e:      # el error se entrega a quien escribe
            self._werr.append(e)
            try:
                w.abort()
            except Exception:
                pass
            while True:                  # vaciar la cola para no bloquear a nadie
                if q.get() is None:
                    break

    def _check_writers(self):
        if self._werr:
            e = self._werr[0]
            raise e if isinstance(e, (OSError, RepoError)) else RepoError(str(e))

    def put(self, data, kind=KIND_DATA, h=None):
        """Guarda un bloque si no esta ya; devuelve su hash (32 bytes)."""
        if h is None:
            h = hashlib.sha256(data).digest()
        if self.has(h):
            return h
        codec, stored = _compress(data)
        return self.put_prepared(h, codec, stored, len(data), kind)

    def put_prepared(self, h, codec, stored, raw_len, kind, force=False):
        with self.lock:
            if not force and (h in self.index or h in self.pending):
                return h
            self.pending.add(h)
        self._check_writers()
        if self._q is None:
            self.start_writers(1)
        self._queue().put((h, stored, raw_len, codec, kind))
        if kind != KIND_DATA:
            # copia de seguridad del arbol/lista en OTRO paquete
            if self._meta is None:
                self._meta = _PackWriter(self)
            self._meta.add(h, stored, raw_len, codec, kind)
        with self.lock:
            self.added.add(h)
            self.new_raw += raw_len
            self.new_stored += len(stored)
            self.new_chunks += 1
        return h

    def flush(self):
        """Termina los paquetes abiertos y publica sus indices."""
        if self._meta is not None:
            m, self._meta = self._meta, None
            m.finish()
        if self._q is None:
            return
        for q in self._qs:
            q.put(None)
        for t in self._wthreads:
            t.join()
        self._q, self._qs, self._wthreads = None, [], []
        self._check_writers()

    def _register_pack(self, pname, entries, par_bytes):
        """Paquete terminado: su paridad y su indice, y anotarlo en memoria."""
        if par_bytes is not None:
            self._write_atomic(self.pack_path(pname, ".par"), par_bytes)
        self._write_atomic(self.p("index", pname + ".idx"),
                           self._idx_bytes([pname], [(h, 0, o, s, r, c, k)
                                                     for h, o, s, r, c, k in entries]))
        with self.lock:
            pn = self._pack_number(pname)
            for h, off, slen, rlen, codec, kind in entries:
                self._add_entry(h, (pn, off, slen, rlen, codec, kind))
                self.pending.discard(h)
            self.idx_files.append(pname + ".idx")

    # --- lectura (con reparacion)
    def _reader(self, pn):
        cache = getattr(self._readers, "files", None)
        if cache is None:
            cache = self._readers.files = {}
            with self._rlock:
                self._reader_sets.append(cache)
        f = cache.get(pn)
        if f is None:
            if len(cache) >= 8:
                for k in list(cache)[:4]:
                    try:
                        cache.pop(k).close()
                    except Exception:
                        pass
            f = cache[pn] = self.fs.open(self.pack_path(self.packs[pn]), "rb")
        return f

    def _read_stored(self, pn, off, slen):
        try:
            f = self._reader(pn)
            f.seek(off)
            return read_exact(f, slen)
        except FileNotFoundError:
            return None

    def _decode(self, h, stored, slen, rlen, codec):
        if stored is None or len(stored) != slen:
            return None
        try:
            data = _decompress(codec, stored, rlen)
        except (zlib.error, RepoError):
            return None
        return data if hashlib.sha256(data).digest() == h else None

    def get(self, h, repair=True):
        """Bloque por su hash, verificado. Si la copia principal esta danada
        se prueba: paridad del paquete, otras copias, paridad de esas."""
        cands = []
        if h in self.index:
            cands.append(self.index[h])
        cands.extend(self.alt.get(h, []))
        if not cands:
            raise RepoError(f"falta el bloque {h.hex()[:16]}... en el repositorio")
        for ent in cands:
            pn, off, slen, rlen, codec, _k = ent
            data = self._decode(h, self._read_stored(pn, off, slen), slen, rlen, codec)
            if data is not None:
                return data
        if repair:
            for ent in cands:
                data = self._from_parity(h, ent)
                if data is not None:
                    with self.lock:
                        self.repaired += 1
                    return data
        where = ", ".join(self.packs[e[0]] for e in cands)
        raise RepoError(f"bloque {h.hex()[:16]}... danado e irrecuperable (paquete {where})")

    def _par_info(self, pn):
        info = self._par_cache.get(pn)
        if info is None:
            try:
                raw = self._read(self.pack_path(self.packs[pn], ".par"))
                if not raw.startswith(_PAR_MAGIC):
                    raise ValueError
                nl = raw.index(b"\n", len(_PAR_MAGIC))
                head = json.loads(raw[len(_PAR_MAGIC):nl].decode("utf-8"))
                if not isinstance(head.get("m"), list) or not isinstance(head.get("g"), list):
                    raise ValueError
                info = (head, memoryview(raw)[nl + 1:])
            except FileNotFoundError:
                info = False
            except Exception:
                info = False
            self._par_cache[pn] = info
        return info or None

    def _from_parity(self, h, ent):
        try:
            return self._from_parity2(h, ent)
        except (TypeError, ValueError, KeyError, IndexError, OverflowError):
            return None                      # .par malformado

    def _from_parity2(self, h, ent):
        pn, off, slen, rlen, codec, _k = ent
        info = self._par_info(pn)
        if info is None:
            return None
        head, pdata = info
        members = head.get("m", [])
        idx = next((i for i, (o, s) in enumerate(members) if o == off and s == slen), None)
        if idx is None:
            return None
        for start, count, maxlen, poff in head.get("g", []):
            if start <= idx < start + count:
                acc = int.from_bytes(bytes(pdata[poff:poff + maxlen]), "little")
                for j in range(start, start + count):
                    if j == idx:
                        continue
                    o, s = members[j]
                    other = self._read_stored(pn, o, s)
                    if other is None or len(other) != s:
                        return None              # dos danados en el grupo
                    acc ^= int.from_bytes(other, "little")
                stored = acc.to_bytes(maxlen, "little")[:slen]
                data = self._decode(h, stored, slen, rlen, codec)
                if data is not None:
                    log(f"  bloque {h.hex()[:12]}... reparado con la paridad del paquete")
                return data
        return None

    def close_readers(self):
        """Cierra los paquetes abiertos para lectura por CUALQUIER hilo (solo
        en momentos sin lecturas en curso): Windows no deja borrar un paquete
        abierto y en SMB un archivo sin cerrar falla al cerrar la conexion."""
        with self._rlock:
            sets, self._reader_sets = self._reader_sets, []
            self._readers = threading.local()
        for cache in sets:
            for f in list(cache.values()):
                try:
                    f.close()
                except Exception:
                    pass
            cache.clear()

    def by_location(self, hashes):
        """Ordena bloques por paquete y posicion para leerlos de forma
        secuencial (un solo flujo por paquete: en FTP/WebDAV/SMB/SFTP evita
        cancelar y reabrir una transferencia por cada bloque)."""
        def where(h):
            e = self.index.get(h)
            if e is None:
                alt = self.alt.get(h)
                e = alt[0] if alt else None
            return (0, e[0], e[1]) if e is not None else (1, 0, 0)
        return sorted(hashes, key=where)

    def close_my_readers(self):
        """Cierra solo los paquetes abiertos por ESTE hilo (los trabajadores
        lo hacen al terminar cada archivo, sin tocar los de otros hilos)."""
        cache = getattr(self._readers, "files", None)
        if cache:
            for f in list(cache.values()):
                try:
                    f.close()
                except Exception:
                    pass
            cache.clear()

    # --- arboles y listas
    def put_json(self, obj, kind):
        return self.put(json.dumps(obj, separators=(",", ":"),
                                   ensure_ascii=False).encode("utf-8", "surrogatepass"),
                        kind)

    def get_json(self, h):
        t = self._tree_cache.get(h)
        if t is None:
            try:
                t = json.loads(self.get(h).decode("utf-8", "surrogatepass"))
            except (ValueError, UnicodeDecodeError):
                raise RepoError(f"arbol {h.hex()[:16]}... ilegible") from None
            if len(self._tree_cache) < 200000:
                self._tree_cache[h] = t
        return t

    def put_content(self, hashes):
        """Contenido de un archivo: hashes en linea o, si son muchos, en
        bloques-lista (deduplicados y con copia doble)."""
        if len(hashes) <= REPO_INLINE_CHUNKS:
            return [x.hex() for x in hashes]
        lists = []
        per = max(1, self.chunk_size // 32)
        for i in range(0, len(hashes), per):
            lists.append(self.put(b"".join(hashes[i:i + per]), KIND_LIST).hex())
        return {"L": lists}

    def content_hashes(self, content):
        if isinstance(content, dict):
            out = []
            for lh in content.get("L", []):
                raw = self.get(bytes.fromhex(lh))
                out.extend(raw[i:i + 32] for i in range(0, len(raw), 32))
            return out
        return [bytes.fromhex(x) for x in content or []]

    # --- copias (fichas)
    def snapshots(self):
        found = {}
        for d in ("snapshots", "snapshots-copia"):
            try:
                names = self.fs.listdir(self.p(d))
            except FileNotFoundError:
                continue
            for name in names:
                if not name.endswith(".json") or name in found:
                    continue
                try:
                    s = json.loads(self._read(self.p(d, name)).decode("utf-8"))
                    if not _snap_ok(s):
                        raise ValueError
                    s["_name"] = name
                    found[name] = s
                except (OSError, ValueError, UnicodeDecodeError):
                    if d == "snapshots-copia":
                        log(f"  aviso: ficha de copia ilegible (y su copia): {name}")
        out = sorted(found.values(), key=lambda s: (s.get("time_ns", 0), s["_name"]))
        return out

    def write_snapshot(self, snap):
        name = time.strftime("%Y%m%d-%H%M%S", time.localtime(snap["time_ns"] / 1e9)) \
            + "-" + snap["id"] + ".json"
        snap = {k: v for k, v in snap.items() if not k.startswith("_")}
        snap["sum"] = _snap_sum(snap)
        data = json.dumps(snap, indent=1).encode("utf-8")
        self._write_atomic(self.p("snapshots", name), data)
        try:
            self.fs.makedirs(self.p("snapshots-copia"))
            self._write_atomic(self.p("snapshots-copia", name), data)
        except OSError as e:
            log(f"  aviso: no se pudo guardar la copia de la ficha: {e}")
        return name

    def remove_snapshot(self, name):
        for d in ("snapshots", "snapshots-copia"):
            remove_quiet(self.p(d, name), self.fs)

    # --- regenerar el indice desde los paquetes
    def rebuild_index(self):
        """Lee el indice que cada paquete lleva al final (no hace falta que
        exista ningun .idx)."""
        try:
            names = sorted(self.fs.listdir(self.p("index")))
        except FileNotFoundError:
            names = []
        from_idx = {}                       # paquete -> entradas segun sus .idx
        for name in names:
            if not name.endswith(".idx"):
                continue
            try:
                tmp = Repo(self.fs, self.root)
                tmp._parse_idx(self._read(self.p("index", name)), name)
            except Exception:
                continue
            for h, ent in tmp.all_entries():
                from_idx.setdefault(tmp.packs[ent[0]], []).append((h,) + tuple(ent[1:]))
        self.index, self.alt, self.packs, self.pack_no = {}, {}, [], {}
        bad = []
        for sub in self._pack_dirs():
            for n in self.fs.listdir(self.p("packs", sub)):
                if not n.endswith(".pack"):
                    continue
                pname = n[:-5]
                try:
                    entries = self._pack_trailer(pname)
                except (OSError, RepoError) as e:
                    entries = from_idx.get(pname)
                    bad.append((pname, e, bool(entries)))
                    if not entries:
                        continue
                pn = self._pack_number(pname)
                for h, off, slen, rlen, codec, kind in entries:
                    self._add_entry(h, (pn, off, slen, rlen, codec, kind))
        # al escribir el indice completo se borran todos los anteriores
        self.idx_files = [n for n in names if n.endswith((".idx", ".tmp"))]
        self.trailer_bad = {pname for pname, _e, _u in bad}
        self.index_bad = []
        return bad

    def _pack_dirs(self):
        try:
            return [s for s in self.fs.listdir(self.p("packs"))
                    if self.fs.isdir(self.p("packs", s))]
        except FileNotFoundError:
            return []

    def _pack_trailer(self, pname, raw=None):
        """Entradas del indice que el paquete lleva al final. Con 'raw' (el
        paquete entero ya leido) no se vuelve a leer."""
        try:
            if raw is None:
                path = self.pack_path(pname)
                size = self.fs.getsize(path)
                with self.fs.open(path, "rb") as f:
                    f.seek(max(0, size - 16))
                    tail = read_exact(f, 16)
                    if len(tail) != 16 or tail[8:] != _PACK_END:
                        raise RepoError(f"paquete {pname} sin indice final (cortado?)")
                    n = int.from_bytes(tail[:8], "little")
                    if n <= 0 or n > size - 16:
                        raise RepoError(f"indice final del paquete {pname} danado")
                    f.seek(size - 16 - n)
                    blob = read_exact(f, n)
            else:
                size = len(raw)
                if size < 16 or raw[-8:] != _PACK_END:
                    raise RepoError(f"paquete {pname} sin indice final (cortado?)")
                n = int.from_bytes(raw[-16:-8], "little")
                if n <= 0 or n > size - 16:
                    raise RepoError(f"indice final del paquete {pname} danado")
                blob = raw[size - 16 - n:size - 16]
            data = json.loads(bytes(blob).decode("utf-8"))
            out = []
            for h, o, s_, r, c, k in data["e"]:
                hb = bytes.fromhex(h)
                if len(hb) != 32 or o < 0 or s_ < 0 or o + s_ > size:
                    raise ValueError
                out.append((hb, int(o), int(s_), int(r), int(c), int(k)))
            return out
        except RepoError:
            raise
        except (ValueError, TypeError, KeyError, UnicodeDecodeError) as e:
            raise RepoError(f"indice final del paquete {pname} danado ({e})") from None


class _PackWriter:
    """Paquete abierto: los bloques se anaden al final, con su PARIDAD por
    grupos (XOR) calculada al vuelo; al pasar de REPO_PACK_TARGET se cierra
    con su indice al final, se renombra y se publican su .par y su .idx. Si
    el proceso muere solo se pierde el paquete a medias."""

    def __init__(self, repo):
        self.repo = repo
        self.f = None
        self.size = 0
        self.entries = []
        self.group = max(0, repo.parity)

    def _start(self):
        self.name = time.strftime("%Y%m%d%H%M%S") + os.urandom(8).hex()
        self.repo.fs.makedirs(self.repo.p("packs", self.name[:2]))
        self.tmp = self.repo.pack_path(self.name) + ".tmp"
        self.f = self.repo.fs.open(self.tmp, "wb")
        self.size = 0
        self.entries = []
        self.groups = []              # [inicio, cuantos, maxlen, bytes]
        self._acc = 0
        self._gstart = 0
        self._gmax = 0

    def _close_group(self):
        n = len(self.entries) - self._gstart
        if n > 0 and self.group:
            self.groups.append([self._gstart, n, self._gmax,
                                self._acc.to_bytes(self._gmax, "little")])
        self._acc, self._gstart, self._gmax = 0, len(self.entries), 0

    def add(self, h, stored, raw_len, codec, kind):
        if self.f is None:
            self._start()
        self.f.write(stored)
        throttle(len(stored))
        self.entries.append((h, self.size, len(stored), raw_len, codec, kind))
        self.size += len(stored)
        if self.group:
            self._acc ^= int.from_bytes(stored, "little")
            self._gmax = max(self._gmax, len(stored))
            if len(self.entries) - self._gstart >= self.group:
                self._close_group()
        if self.size >= REPO_PACK_TARGET:
            self.finish()

    def abort(self):
        if self.f is not None:
            f, self.f = self.f, None
            try:
                f.close()
            except Exception:
                pass
            remove_quiet(self.tmp, self.repo.fs)

    def finish(self):
        if self.f is None:
            return
        f, self.f = self.f, None
        self._close_group()
        trailer = json.dumps({"e": [[h.hex(), o, s, r, c, k]
                                    for h, o, s, r, c, k in self.entries]},
                             separators=(",", ":")).encode("utf-8")
        f.write(trailer + len(trailer).to_bytes(8, "little") + _PACK_END)
        self.repo.fs.sync(f)
        f.close()
        if not self.entries:
            remove_quiet(self.tmp, self.repo.fs)
            return
        par = None
        if self.groups:
            table, blob, poff = [], [], 0
            for start, count, maxlen, pbytes in self.groups:
                table.append([start, count, maxlen, poff])
                blob.append(pbytes)
                poff += len(pbytes)
            head = json.dumps({"m": [[o, s] for _h, o, s, _r, _c, _k in self.entries],
                               "g": table}, separators=(",", ":")).encode("utf-8")
            par = _PAR_MAGIC + head + b"\n" + b"".join(blob)
        self.repo.fs.replace(self.tmp, self.repo.pack_path(self.name))
        self.repo._register_pack(self.name, self.entries, par)
        self.entries = []


def _snap_sum(s):
    """Suma de control de una ficha (sin campos internos): detecta un cambio
    de un solo caracter y entonces se usa su copia."""
    body = {k: v for k, v in s.items() if not k.startswith("_") and k != "sum"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode(
                                         "utf-8", "surrogatepass")).hexdigest()[:16]


def _snap_ok(s):
    """Ficha con los campos imprescindibles bien formados (y su suma, si la
    lleva)."""
    try:
        return (isinstance(s, dict)
                and re.fullmatch(r"[0-9a-f]{64}", s.get("root") or "") is not None
                and isinstance(s.get("time_ns"), int)
                and re.fullmatch(r"[0-9a-f]{1,32}", s.get("id") or "") is not None
                and ("sum" not in s or s["sum"] == _snap_sum(s)))
    except (TypeError, ValueError):
        return False


# ------------------------------------------------- selector de copia

def select_snapshot(snaps, sel):
    """'latest'/'' = la ultima; 'N' = numero de la lista (1 = la mas antigua;
    -1 = la ultima, -2 = la penultima); prefijo del id; o una fecha
    'AAAA-MM-DD[ HH:MM[:SS]]' = la ultima copia hasta ese momento."""
    if not snaps:
        raise RepoError("el repositorio no tiene ninguna copia todavia")
    sel = (sel or "latest").strip()
    if sel.lower() in ("latest", "ultima", "last"):
        return snaps[-1]
    if re.fullmatch(r"-?\d{1,6}", sel):
        # un numero es SIEMPRE el de la lista (para un id, escribelo entero)
        k = int(sel)
        if k != 0 and -len(snaps) <= k <= len(snaps):
            return snaps[k - 1] if k > 0 else snaps[k]
        raise RepoError(f"no hay copia numero {sel} (hay {len(snaps)}; para elegir "
                        f"por id escribe el id completo)")
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[ T_](\d{2}):(\d{2})(?::(\d{2}))?)?", sel)
    if m:
        import datetime
        y, mo, d, hh, mm, ss = m.groups()
        try:
            limit = datetime.datetime(int(y), int(mo), int(d), int(hh or 23),
                                      int(mm or 59), int(ss or 59))
        except ValueError:
            raise RepoError(f"fecha no valida: {sel}") from None
        cands = [s for s in snaps
                 if datetime.datetime.fromtimestamp(s["time_ns"] / 1e9) <= limit]
        if not cands:
            raise RepoError(f"no hay copias anteriores a {sel}")
        return cands[-1]
    hits = [s for s in snaps if s["id"].startswith(sel.lower())]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        raise RepoError(f"'{sel}' coincide con varias copias; da mas letras del id")
    raise RepoError(f"no se encuentra la copia '{sel}' (usa --list)")


def _fmt_time(ns):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ns / 1e9))


# ------------------------------------------------- crear una copia

def run_backup(args, flt, sfs, src_root, rfs, repo_root):
    """ORIGEN -> repositorio: una copia nueva (incremental)."""
    t0 = time.time()
    repo = Repo(rfs, repo_root)
    try:
        sst = sfs.stat(src_root)
    except OSError as e:
        log(f"El origen no existe o no es accesible: {sfs.display(src_root)} ({e})")
        return EXIT_FAILED
    if not statmod.S_ISDIR(sst.st_mode):
        log("ERROR: el origen de una copia de seguridad debe ser una carpeta")
        return EXIT_USAGE
    if not repo.exists():
        if args.dry_run or args.compare_only:
            log(f"(no hay repositorio en {rfs.display(repo_root)}: se crearia)")
            return EXIT_OK
        rfs.makedirs(repo_root)
    # el bloqueo ANTES de crear o tocar el repositorio: dos primeras copias a
    # la vez no pueden crearlo dos veces con configuraciones distintas
    lock = DestLock(repo_root, args.force_unlock, rfs)
    try:
        lock.acquire()
    except (RuntimeError, OSError) as e:
        log(f"ERROR: {e}")
        return EXIT_USAGE
    try:
        if repo.exists():
            repo.open()
        else:
            chunk = args.chunk_kb * 1024
            par = 16 if args.parity is None else args.parity
            log(f"Creando repositorio de copias en {rfs.display(repo_root)} (bloques de "
                f"{human(chunk)}, " + (f"paridad 1 de cada {par} bloques)" if par
                                       else "sin paridad)"))
            repo.init(chunk, par)
        if args.parity is not None and args.parity != repo.parity:
            # se GUARDA en la configuracion (vale para esta y las siguientes)
            repo.cfg["parity"] = args.parity
            repo.save_cfg()
            log("  paridad del repositorio cambiada a "
                + (f"1 de cada {args.parity} bloques" if args.parity else "ninguna")
                + " (para los paquetes nuevos)")
        return _backup_locked(args, flt, sfs, src_root, repo, t0)
    finally:
        repo.close_readers()
        lock.release()


def _backup_locked(args, flt, sfs, src_root, repo, t0):
    _clean_tmp_packs(repo)
    n = repo.load_index()
    if _recover_orphan_packs(repo):
        n = len(repo.index)
    snaps = repo.snapshots()
    source_id = sfs.display(src_root)
    source_key = _source_key(sfs, src_root)
    # la copia anterior del MISMO origen (la de otro origen podria tener
    # archivos con la misma ruta, tamano y fecha pero otro contenido)
    parent = next((s for s in reversed(snaps)
                   if _stored_source_key(s.get("source", "")) == source_key), None)
    log(f"Repositorio: {len(snaps)} copias, {n} bloques"
        + (f"; copia anterior {parent['id']} ({_fmt_time(parent['time_ns'])})"
           if parent else ""))
    # --- recorrer el origen
    log("Recorriendo el origen...")
    tree = {}               # rel_dir -> {"dirs": [...], "files": {name: (size, mtime)}}
    protected = []
    unreadable = []

    def walk_err(path, e):
        unreadable.append((rel_posix(sfs, path, src_root), e))

    for dp, dirs, files, others, meta in fs_walk(sfs, src_root, onerror=walk_err):
        if STOP.is_set():
            raise KeyboardInterrupt
        rd = rel_posix(sfs, dp, src_root)
        dirs[:] = [d for d in dirs
                   if not (not rd and d.casefold() in _INTERNAL_CF)
                   and not flt.dir_excluded(f"{rd}/{d}" if rd else d)]
        node = tree.setdefault(rd, {"dirs": [], "files": {}})
        node["dirs"] = list(dirs)
        for d in dirs:
            tree.setdefault(f"{rd}/{d}" if rd else d, {"dirs": [], "files": {}})
        for name in files:
            rel = f"{rd}/{name}" if rd else name
            if name.endswith((PART, STATE, PART_LOCK) + LEGACY):
                continue
            if not rd and name.casefold() in _INTERNAL_CF:
                continue
            if flt.file_ok(rel):
                node["files"][name] = meta.get(name, (None, None))
        protected.extend(f"{rd}/{o}" if rd else o for o in others)
    failed = []
    for rd, e in unreadable:
        parent_rd, _, name = rd.rpartition("/")
        if name.casefold() in _SYSTEM_DIRS_CF:
            log(f"  aviso: carpeta del sistema sin permiso de lectura, se omite: {rd}")
            tree.pop(rd, None)
            pnode = tree.get(parent_rd)
            if pnode is not None and name in pnode["dirs"]:
                pnode["dirs"].remove(name)
            continue
        log(f"  ERROR: no se puede leer la carpeta {rd}: {e}")
        failed.append((rd + "/", str(e)))
        keep_h = None
        if parent is not None:
            try:
                keep_h, _ = _tree_at(repo, parent, rd)
            except RepoError:
                keep_h = None
        if keep_h is not None:
            tree[rd]["keep"] = keep_h          # se conserva su version anterior
    nfiles = sum(len(v["files"]) for v in tree.values())
    total = sum((sz or 0) for v in tree.values() for sz, _m in v["files"].values())
    log(f"{nfiles} archivos ({human(total)}) en {len(tree)} carpetas")
    if protected:
        log(f"  aviso: {len(protected)} enlaces/archivos especiales no se incluyen")
    # --- que hay que leer (lo que cambio respecto a la copia anterior)
    prev = {}
    if parent is not None:
        errs = []
        _flatten_tree(repo, bytes.fromhex(parent["root"]), "", prev, errs)
        if errs:
            log(f"  aviso: partes de la copia anterior ilegibles ({len(errs)}); "
                f"esos archivos se leen enteros")
    contents = {}
    todo = []
    for rd, node in tree.items():
        for name, (size, mtime) in node["files"].items():
            rel = f"{rd}/{name}" if rd else name
            old = prev.get(rel)
            if (old is not None and size is not None and mtime is not None
                    and old[0] == size and old[1] == mtime):
                contents[rel] = old[2]          # sin cambios: ni se lee
            else:
                todo.append((rel, size or 0))
    to_read = sum(s for _r, s in todo)
    log(f"Cambios: {len(todo)} archivos para leer ({human(to_read)}); "
        f"{nfiles - len(todo)} sin cambios")
    if args.dry_run or args.compare_only:
        for rel, size in todo[:200]:
            log(f"LEER      {human(size):>10}  {rel}")
        if len(todo) > 200:
            log(f"... y {len(todo) - 200} mas")
        return EXIT_OK
    # --- leer, trocear, deduplicar, comprimir y guardar
    # el TOTAL es todo el origen: lo que no cambio cuenta como hecho
    PROGRESS.start(total, nfiles, present_bytes=max(0, total - to_read),
                   present_files=max(0, nfiles - len(todo)))
    show_each = len(todo) <= 500
    gone = []
    threads = args.threads or 4
    pool = _Pool(max_workers=max(2, threads))
    repo.start_writers(max(1, min(4, threads // 2)))

    def read_file(rel):
        src = sfs.join(src_root, rel_to_fs(sfs, rel))
        try:
            return _chunk_file(repo, sfs, src, pool, threads)
        except FileNotFoundError:
            if _source_really_gone(sfs, src):
                raise SourceGone() from None
            raise
        except OSError as e:
            if (args.snapshot != "never" and PLATFORM == "windows"
                    and not getattr(sfs, "remote", False) and is_locked_error(e, src)):
                log(f"  {rel}: en uso por otro programa; se lee de una instantanea VSS")
                return _chunk_file(repo, sfs, snapshot_path(src), pool, threads)
            raise

    fpool = _Pool(max_workers=max(1, args.file_threads or 4))
    futs = {fpool.submit(retry_io, (lambda r=rel: read_file(r)),
                         threading.Event(), f"leyendo {rel}"): (rel, size)
            for rel, size in todo}
    try:
        pending = set(futs)
        while pending:
            done, pending = wait(pending, timeout=0.5)
            for fut in done:
                rel, size = futs[fut]
                try:
                    hashes, meta = fut.result()
                    contents[rel] = (meta, repo.put_content(hashes))
                    log(f"  guardado: {rel} ({human(size)})",
                        console=show_each or size > repo.chunk_size * 16)
                except SourceGone:
                    # borrado del origen mientras se hacia la copia: no consta
                    gone.append(rel)
                    PROGRESS.adjust(-size)
                except (OSError, RepoError, SourceChanged,
                        RuntimeError) as e:
                    log(f"  ERROR {rel}: {e or type(e).__name__}")
                    failed.append((rel, str(e) or type(e).__name__))
                    PROGRESS.adjust(-size)
                PROGRESS.file_done()
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            announce_stop()
        STOP.set()
        fpool.shutdown(wait=False, cancel_futures=True)
        pool.shutdown(wait=False, cancel_futures=True)
        wait_stopped(list(futs))
        try:
            repo.flush()
        except Exception:
            pass
        raise
    fpool.shutdown()
    pool.shutdown()
    # --- arboles (de abajo arriba) y la copia. Un archivo que no se pudo
    # leer conserva su version anterior (si la habia) y la copia queda
    # marcada como incompleta.
    for rel, _why in failed:
        if rel in prev:
            contents[rel] = prev[rel][2]
    for rel in gone:
        rd, _, name = rel.rpartition("/")
        tree.get(rd, {"files": {}})["files"].pop(name, None)
    if gone:
        log(f"  {len(gone)} archivos se borraron del origen durante la copia (no constan)")
        nfiles -= len(gone)
    root = _build_trees(repo, tree, contents)
    repo.flush()
    if args.verify_sha256:
        bad = _verify_new(repo, set(repo.added) | {root})
        if bad:
            # fuera del indice: al repetir la copia se vuelven a guardar
            for h in bad:
                repo.index.pop(h, None)
                repo.alt.pop(h, None)
            try:
                repo.write_full_index()
            except OSError as e:
                log(f"  aviso: no se pudo actualizar el indice: {e}")
            log(f"ERROR: {len(bad)} bloques recien guardados no se leen bien; NO se "
                f"registra la copia (repite la copia; revisa el destino)")
            return EXIT_FAILED
    snap = {"v": 1, "id": os.urandom(4).hex(), "time_ns": time.time_ns(),
            "host": _hostname(), "source": source_id, "root": root.hex(),
            "files": nfiles, "dirs": len(tree), "bytes": total,
            "new_raw": repo.new_raw, "new_stored": repo.new_stored,
            "new_chunks": repo.new_chunks, "parent": parent["id"] if parent else None}
    if failed:
        snap["incomplete"] = [rel for rel, _w in failed]
    snap_name = repo.write_snapshot(snap)
    repo.compact_index()
    el = max(time.time() - t0, 0.001)
    UI.finish()
    log(f"\nCopia {snap['id']} creada ({_fmt_time(snap['time_ns'])}): {nfiles} archivos, "
        f"{human(total)}; datos nuevos {human(repo.new_raw)} -> {human(repo.new_stored)} "
        f"guardados (tiempo total {human_time(el)})")
    rc = EXIT_OK
    if failed:
        log(f"La copia queda INCOMPLETA: {len(failed)} archivos no se pudieron leer "
            f"(de los que habia version anterior se guarda esa):")
        for rel, why in failed:
            log(f"  - {rel}: {why}")
        rc = EXIT_FAILED
    if _has_keep(args):
        # retencion solo de las copias de ESTE origen, y la recien hecha
        # se conserva siempre (aunque el reloj vaya raro)
        rc = max(rc, run_prune(args, repo, locked=True, keep_name=snap_name,
                               only_source=source_id))
    return rc


def _verify_new(repo, hashes):
    """--verify-sha256 en --backup: relee lo recien guardado. Devuelve los
    bloques que no se leen bien."""
    log(f"Verificando {len(hashes)} bloques recien guardados...")
    bad = []
    for h in repo.by_location(hashes):
        if h not in repo.index:
            continue
        try:
            repo.get(h, repair=False)
        except (RepoError, OSError):
            bad.append(h)
    repo.close_readers()
    if not bad:
        log("  verificacion correcta")
    return bad


def _chunk_file(repo, sfs, path, pool, threads):
    """Trocea un archivo: huellas y compresion en paralelo; los bloques se
    guardan EN ORDEN. Devuelve (hashes, [tamano, mtime_ns])."""
    st = sfs.stat(path)
    size, mtime = st.st_size, st.st_mtime_ns
    chunk = repo.chunk_size
    hashes = []
    window = deque()
    with sfs.open(path, "rb") as f:
        while True:
            if STOP.is_set():
                raise Interrupted()
            data = read_exact(f, chunk)
            if not data:
                break
            if len(window) >= threads * 2:
                hashes.append(_commit_chunk(repo, window.popleft().result()))
            window.append(pool.submit(_prep_chunk, repo, data))
            if len(data) < chunk:
                break
    while window:
        hashes.append(_commit_chunk(repo, window.popleft().result()))
    st2 = sfs.stat(path)
    if st2.st_size != size or st2.st_mtime_ns != mtime:
        raise SourceChanged()
    return hashes, [size, mtime]


def _prep_chunk(repo, data):
    """En paralelo: huella y (si el bloque es nuevo) compresion."""
    h = hashlib.sha256(data).digest()
    if repo.has(h):
        return h, None, len(data)
    codec, stored = _compress(data)
    return h, (codec, stored), len(data)


def _commit_chunk(repo, res):
    """En el orden del archivo: asi los bloques quedan seguidos dentro del
    paquete y restaurar es una lectura secuencial (rapida en red)."""
    h, prep, n = res
    if prep is not None:
        repo.put_prepared(h, prep[0], prep[1], n, KIND_DATA)
    PROGRESS.add(n)
    return h


def _build_trees(repo, tree, contents):
    """Arbol de cada carpeta como bloque JSON; devuelve el hash de la raiz."""
    hashes = {}
    for rd in sorted(tree, key=lambda r: r.count("/") if r else -1, reverse=True):
        node = tree[rd]
        if node.get("keep") is not None:        # ilegible: version anterior
            hashes[rd] = node["keep"]
            continue
        entries = []
        for d in sorted(node["dirs"]):
            sub = f"{rd}/{d}" if rd else d
            entries.append([d, "d", hashes[sub].hex()])
        for name in sorted(node["files"]):
            rel = f"{rd}/{name}" if rd else name
            if rel not in contents:
                continue
            meta, content = contents[rel]
            entries.append([name, "f", meta[0], meta[1], content])
        hashes[rd] = repo.put_json({"e": entries}, KIND_TREE)
    return hashes[""]


def _flatten_tree(repo, h, prefix, out, errors=None):
    """{ruta: (tamano, mtime, (meta, contenido))} de toda una copia. Una
    carpeta ilegible se anota en 'errors' y se sigue con las demas."""
    stack = [(h, prefix)]
    while stack:
        h, prefix = stack.pop()
        try:
            t = repo.get_json(h)
        except RepoError as e:
            if errors is None:
                raise
            errors.append((prefix or "/", str(e)))
            continue
        for e in t.get("e", []):
            name, kind = e[0], e[1]
            rel = f"{prefix}/{name}" if prefix else name
            if kind == "d":
                stack.append((bytes.fromhex(e[2]), rel))
            else:
                out[rel] = (e[2], e[3], ([e[2], e[3]], e[4]))
    return out


def _source_key(fs, path):
    """Clave para reconocer el MISMO origen aunque se escriba distinto
    (C:\\Datos vs c:\\datos\\, /a/b vs /a/../a/b, enlaces)."""
    if getattr(fs, "remote", False):
        return _source_key_of(fs.display(path))
    try:
        p = os.path.realpath(path)
    except (OSError, ValueError):
        p = os.path.abspath(path)
    return _source_key_of(p)


_STORED_KEYS = {}


def _stored_source_key(text):
    """Clave del origen GUARDADO en una copia, calculada igual que
    _source_key: la ruta se resuelve (enlaces, nombres cortos de Windows
    como RUNNER~1, /var -> /private/var en macOS). Si no, la copia anterior
    del mismo origen no se reconoce y todo se vuelve a leer."""
    text = text or ""
    k = _STORED_KEYS.get(text)
    if k is None:
        if not text or "://" in text:
            k = _source_key_of(text)
        else:
            try:
                k = _source_key_of(os.path.realpath(text))
            except (OSError, ValueError):
                k = _source_key_of(text)
        _STORED_KEYS[text] = k
    return k


def _source_key_of(text):
    t = (text or "").replace("\\", "/").rstrip("/")
    if t.startswith("//?/"):
        t = t[4:]
    return t.casefold() if (os.name == "nt" or "://" in t) else t


def _recover_orphan_packs(repo):
    """Paquetes terminados cuyo indice no llego a escribirse (el proceso
    murio justo entonces): su indice final los describe, asi que se
    registran y la copia siguiente los reutiliza. Devuelve cuantos."""
    known = set(repo.packs)
    found = 0
    for sub in repo._pack_dirs():
        try:
            names = repo.fs.listdir(repo.p("packs", sub))
        except OSError:
            continue
        for n in names:
            if not n.endswith(".pack") or n[:-5] in known:
                continue
            pname = n[:-5]
            try:
                entries = repo._pack_trailer(pname)
                repo._register_pack(pname, entries, None)
                found += 1
            except (OSError, RepoError):
                continue
    if found:
        log(f"  {found} paquetes de una copia interrumpida se reutilizan")
    return found


def _clean_tmp_packs(repo):
    """Restos .tmp de una ejecucion que murio: paquetes a medias e indices o
    fichas sin terminar (con el repositorio bloqueado, ninguno esta en uso)."""
    dirs = [repo.p("packs", sub) for sub in repo._pack_dirs()]
    dirs += [repo.p("index"), repo.p("snapshots"), repo.p("snapshots-copia"), repo.root]
    for d in dirs:
        try:
            for name in repo.fs.listdir(d):
                if name.endswith(".tmp"):
                    remove_quiet(repo.fs.join(d, name), repo.fs)
        except (NotADirectoryError, FileNotFoundError):
            continue


# ------------------------------------------------- podar

def _has_keep(args):
    return any(getattr(args, k, None) for k in
               ("keep", "keep_daily", "keep_weekly", "keep_monthly"))


def snapshots_to_keep(snaps, keep=0, daily=0, weekly=0, monthly=0):
    """Politica de retencion: las ultimas 'keep', y la ultima copia de cada
    uno de los ultimos 'daily' dias, 'weekly' semanas y 'monthly' meses."""
    keepset = set()
    ordered = sorted(snaps, key=lambda s: s["time_ns"], reverse=True)
    for s in ordered[:keep]:
        keepset.add(s["_name"])
    for count, fmt in ((daily, "%Y-%m-%d"), (weekly, "%G-%V"), (monthly, "%Y-%m")):
        seen = []
        for s in ordered:
            if len(seen) >= count:
                break
            k = time.strftime(fmt, time.localtime(s["time_ns"] / 1e9))
            if k not in seen:
                seen.append(k)
                keepset.add(s["_name"])
    if ordered:
        keepset.add(ordered[0]["_name"])         # la ultima no se borra nunca
    return keepset


def _mark(repo, h, live, errors=None):
    """Todo lo que usa el arbol h (arboles, listas y datos)."""
    stack = [h]
    while stack:
        h = stack.pop()
        if h in live:
            continue
        live.add(h)
        try:
            t = repo.get_json(h)
        except RepoError as e:
            if errors is None:
                raise
            errors.append(str(e))
            continue
        for e in t.get("e", []):
            if e[1] == "d":
                stack.append(bytes.fromhex(e[2]))
            else:
                content = e[4]
                if isinstance(content, dict):
                    for lh in content.get("L", []):
                        live.add(bytes.fromhex(lh))
                try:
                    for ch in repo.content_hashes(content):
                        live.add(ch)
                except RepoError as ex:
                    if errors is None:
                        raise
                    errors.append(str(ex))


def run_prune(args, repo, locked=False, keep_name=None, only_source=None):
    """Borra las copias que sobran y los bloques que ya no usa ninguna;
    reempaqueta los paquetes con mucho espacio libre (conservando las copias
    dobles de los arboles en paquetes distintos). La retencion se aplica a
    las copias de CADA origen por separado (only_source: solo a ese)."""
    if not locked:
        lock = DestLock(repo.root, args.force_unlock, repo.fs)
        try:
            lock.acquire()
        except (RuntimeError, OSError) as e:
            log(f"ERROR: {e}")
            return EXIT_USAGE
        try:
            return run_prune(args, repo, locked=True)
        finally:
            lock.release()
    if not repo.index:
        repo.load_index()
    snaps = repo.snapshots()
    if not _has_keep(args):
        log("Nada que podar: indica --keep / --keep-daily / --keep-weekly / --keep-monthly")
        return EXIT_OK
    groups = {}
    for s in snaps:
        # el mismo origen escrito de otra forma (C:/Datos y c:/datos/, o por
        # un enlace) es el mismo grupo de retencion
        groups.setdefault(_stored_source_key(s.get("source", "")), []).append(s)
    only_key = None if only_source is None else _stored_source_key(only_source)
    keep = set()
    for src, group in groups.items():
        if only_key is not None and src != only_key:
            keep |= {s["_name"] for s in group}
        else:
            keep |= snapshots_to_keep(group, args.keep or 0, args.keep_daily or 0,
                                      args.keep_weekly or 0, args.keep_monthly or 0)
    if keep_name:
        keep.add(keep_name)
    drop = [s for s in snaps if s["_name"] not in keep]
    log(f"Poda: se conservan {len(keep)} copias y se retiran {len(drop)}"
        + (" (retencion por origen)" if len(groups) > 1 else ""))
    if args.dry_run:
        for s in drop:
            log(f"RETIRAR COPIA  {s['id']}  {_fmt_time(s['time_ns'])}")
        return EXIT_OK
    live, errors = set(), []
    for s in snaps:
        if s["_name"] in keep:
            _mark(repo, bytes.fromhex(s["root"]), live, errors)
    if errors:
        # Con datos ilegibles no se sabe que bloques estan en uso: no se
        # borra nada para no empeorar (antes hay que reparar).
        log(f"ERROR: {len(errors)} partes de las copias no se pueden leer; no se "
            f"poda nada. Ejecuta antes --check --repair.")
        return EXIT_FAILED
    if repo.index_bad:
        log(f"ERROR: {len(repo.index_bad)} indices del repositorio no se pueden leer; "
            f"no se poda nada (se podrian borrar datos en uso). Ejecuta antes "
            f"--check --repair.")
        return EXIT_FAILED
    missing = [h for h in live if h not in repo.index and h not in repo.alt]
    if missing:
        log(f"ERROR: {len(missing)} bloques en uso no constan en el indice; no se "
            f"poda nada. Ejecuta antes --check --repair.")
        return EXIT_FAILED
    for s in drop:
        repo.remove_snapshot(s["_name"])
        log(f"  copia retirada: {s['id']} ({_fmt_time(s['time_ns'])})")
    if drop:
        names = {s["_name"] for s in drop}
        still = [s for s in repo.snapshots() if s["_name"] in names]
        if still:
            log(f"ERROR: {len(still)} copias no se pudieron retirar (archivo en uso o "
                f"sin permiso); no se borra ningun bloque. Repite la poda.")
            return EXIT_FAILED
    repo.close_readers()        # Windows no deja borrar un paquete abierto
    per_pack = {}
    for h, ent in repo.all_entries():
        per_pack.setdefault(ent[0], []).append((h, ent))
    freed, rewrite = 0, []
    for pn, items in per_pack.items():
        total_b = sum(e[2] for _h, e in items)
        live_b = sum(e[2] for h, e in items if h in live)
        if live_b == 0:
            freed += total_b
        elif live_b < 0.6 * total_b:
            rewrite.append((pn, [(h, e) for h, e in items if h in live]))
            freed += total_b - live_b
    old_packs = {pn for pn, items in per_pack.items()
                 if not any(h in live for h, _e in items)}
    if rewrite:
        log(f"  reempaquetando {len(rewrite)} paquetes con mucho espacio libre...")
        repo.start_writers(1)
        meta = _PackWriter(repo)
        for pn, items in rewrite:
            # cada bloque se COMPRUEBA antes de pasarlo al paquete nuevo: uno
            # danado se repara (paridad/copia) aqui, porque al borrar el
            # paquete viejo se pierde su paridad
            good, ok = [], True
            try:
                with repo.fs.open(repo.pack_path(repo.packs[pn]), "rb") as f:
                    for h, ent in sorted(items, key=lambda it: it[1][1]):
                        _pn, off, slen, rlen, codec, kind = ent
                        f.seek(off)
                        stored = read_exact(f, slen)
                        if repo._decode(h, stored, slen, rlen, codec) is None:
                            try:
                                data = repo.get(h)
                            except (RepoError, OSError):
                                ok = False
                                break
                            codec, stored = _compress(data)
                            rlen = len(data)
                        good.append((h, off, stored, rlen, codec, kind))
            except OSError as e:
                log(f"  aviso: no se puede leer el paquete {repo.packs[pn]}: {e}")
                ok = False
            if not ok:
                log(f"  aviso: el paquete {repo.packs[pn]} tiene datos danados sin "
                    f"arreglo; se conserva tal cual (usa --check --repair)")
                continue
            for h, off, stored, rlen, codec, kind in good:
                is_copy = repo.index.get(h, (None,))[:2] != (pn, off)
                if is_copy and kind != KIND_DATA:
                    meta.add(h, stored, rlen, codec, kind)
                else:
                    repo._check_writers()
                    repo._queue().put((h, stored, rlen, codec, kind))
            old_packs.add(pn)
        meta.finish()
        repo.flush()
        repo.close_readers()
    # quitar del indice lo muerto y lo de los paquetes viejos
    for h in list(repo.index):
        if h not in live or repo.index[h][0] in old_packs:
            repo.index.pop(h)
    for h in list(repo.alt):
        lst = [e for e in repo.alt[h] if h in live and e[0] not in old_packs]
        if lst:
            repo.alt[h] = lst
        else:
            repo.alt.pop(h)
    for h in list(repo.alt):                 # si la primaria se fue, sube una copia
        if h not in repo.index:
            repo.index[h] = repo.alt[h].pop(0)
            if not repo.alt[h]:
                repo.alt.pop(h)
    in_use = repo.write_full_index()
    for sub in repo._pack_dirs():
        d = repo.p("packs", sub)
        for n in repo.fs.listdir(d):
            base, ext = (n[:-5], n[-5:]) if n.endswith(".pack") else (n[:-4], n[-4:])
            if ext in (".pack", ".par") and base not in in_use:
                remove_quiet(repo.fs.join(d, n), repo.fs)
    repo.load_index()
    log(f"Poda terminada: {human(freed)} liberados")
    return EXIT_OK


# ------------------------------------------------- ver y extraer

def _tree_at(repo, snap, path):
    """Hash del arbol de la carpeta 'path' dentro de una copia (o None)."""
    h = bytes.fromhex(snap["root"])
    for part in [p for p in path.replace("\\", "/").split("/") if p]:
        t = repo.get_json(h)
        nxt = next((e for e in t.get("e", []) if e[0] == part), None)
        if nxt is None:
            return None, None
        if nxt[1] != "d":
            return None, nxt
        h = bytes.fromhex(nxt[2])
    return h, None


def run_list(repo):
    snaps = repo.snapshots()
    if not snaps:
        log("El repositorio no tiene copias todavia.")
        return EXIT_OK
    log(f"Copias en {repo.fs.display(repo.root)}:")
    log(f"  {'N':>3}  {'ID':8}  {'Fecha':19}  {'Archivos':>9}  {'Tamano':>10}  "
        f"{'Nuevo':>10}  Origen")
    for i, s in enumerate(snaps, 1):
        inc = "  (INCOMPLETA)" if s.get("incomplete") else ""
        log(f"  {i:>3}  {s['id']:8}  {_fmt_time(s['time_ns'])}  {s.get('files', 0):>9}  "
            f"{human(s.get('bytes', 0)):>10}  {human(s.get('new_stored', 0)):>10}  "
            f"{s.get('source', '')}{inc}")
    try:
        total = 0
        for sub in repo._pack_dirs():
            for _n, kind, _l, size, _m in repo.fs.scandir(repo.p("packs", sub)):
                if kind == "file":
                    total += size or 0
        log(f"Espacio ocupado por los datos (con paridad): {human(total)}")
    except OSError:
        pass
    return EXIT_OK


def _diff_marks(repo, snaps, snap, path):
    """Entradas de la carpeta 'path' en la copia anterior (para las marcas)."""
    i = snaps.index(snap)
    if i == 0:
        return {}
    try:
        prev_h, _ = _tree_at(repo, snaps[i - 1], path)
        if prev_h is None:
            return {"*": "+"}
        return {e[0]: e for e in repo.get_json(prev_h).get("e", [])}
    except RepoError:
        return {}


def _entry_mark(e, prev):
    if not prev:
        return " "
    if prev.get("*") == "+":
        return "+"
    old = prev.get(e[0])
    if old is None:
        return "+"
    if e[1] == "d":
        return " " if old[1] == "d" and old[2] == e[2] else "*"
    return " " if old[1] == "f" and old[2:4] == e[2:4] and old[4] == e[4] else "*"


def run_show(args, repo):
    """Arbol de una copia ('imagen' de ese momento): solo lo que habia en ese
    momento, con marcas frente a la anterior (+ nuevo, * cambiado). Lo que se
    borro del origen ya no aparece; sigue en las copias anteriores (--at)."""
    snaps = repo.snapshots()
    snap = select_snapshot(snaps, args.at)
    inc = snap.get("incomplete")
    log(f"Copia {snap['id']} del {_fmt_time(snap['time_ns'])} ({snap.get('source', '')}): "
        f"{snap.get('files', 0)} archivos, {human(snap.get('bytes', 0))}"
        + (f"  INCOMPLETA ({len(inc)} archivos con su version anterior)" if inc else ""))
    log("Marcas: + nuevo   * cambiado (frente a la copia anterior)\n")
    depth = args.depth if args.depth is not None else 99
    bad, missing = [], 0
    for base in (args.path or [""]):        # --path se puede repetir
        base = base.replace("\\", "/").strip("/")
        if base and len(args.path or []) > 1:
            log(f"[{base}]")
        h, single = _tree_at(repo, snap, base)
        if single is not None:
            log(f"  {single[0]}  {human(single[2])}  {_fmt_time(single[3])}")
            continue
        if h is None:
            log(f"No existe '{base}' en esa copia.")
            missing += 1
            continue
        _show_tree(repo, snaps, snap, h, base, depth, bad)
    return EXIT_FAILED if (bad or missing) else EXIT_OK


def _show_tree(repo, snaps, snap, h, rel, depth, bad):
    """Arbol de una carpeta de la copia, con el contenido de cada subcarpeta
    justo debajo de ella (preorden), sin recursion: miles de niveles no
    rompen nada."""
    def entries_of(h, rel, indent, level):
        prev = _diff_marks(repo, snaps, snap, rel)
        try:
            t = repo.get_json(h)
        except RepoError as e:
            log(f"! {indent}(carpeta ilegible: {e})")
            bad.append(rel)
            return iter(())
        ents = sorted(t.get("e", []), key=lambda e: (e[1] != "d", e[0].lower()))
        return iter([(e, prev, rel, indent, level) for e in ents])

    stack = [entries_of(h, rel, "", 1)]
    while stack:
        try:
            e, prev, rel, indent, level = next(stack[-1])
        except StopIteration:
            stack.pop()
            continue
        mark = _entry_mark(e, prev)
        if e[1] == "d":
            log(f"{mark} {indent}{e[0]}/")
            if level < depth:
                stack.append(entries_of(bytes.fromhex(e[2]),
                                        f"{rel}/{e[0]}" if rel else e[0],
                                        indent + "    ", level + 1))
        else:
            log(f"{mark} {indent}{e[0]}  ({human(e[2])}, {_fmt_time(e[3])})")


def run_restore(args, repo, dfs, dst_root, paths=None, snap=None):
    """Reconstruye (todo o parte de) una copia en dst_root desde los
    bloques. Los archivos que ya estan iguales no se reescriben (se puede
    repetir/reanudar). Rescate: un bloque irrecuperable no tira el archivo;
    se extrae con el hueco a ceros como NOMBRE.DANADO y un informe."""
    snaps = repo.snapshots()
    snap = snap or select_snapshot(snaps, args.at)
    if not repo.index:
        repo.load_index()
    paths = [p.replace("\\", "/").strip("/") for p in (paths if paths is not None
                                                       else (args.path or []))]
    files, tree_errors = {}, []
    _flatten_tree(repo, bytes.fromhex(snap["root"]), "", files, tree_errors)
    for where, why in tree_errors:
        log(f"  ! carpeta ilegible en la copia: {where} ({why}); su contenido no "
            f"se puede extraer")

    def wanted(rel):
        return not paths or any(rel == p or rel.startswith(p + "/") for p in paths)

    sel = {r: v for r, v in files.items() if wanted(r)}
    # nombres que no pueden salir de DESTINO (una copia manipulada no puede
    # escribir fuera) ni chocar entre si en este destino
    strict = (PLATFORM == "windows") if dfs is LOCAL else bool(
        getattr(dfs, "case_insensitive", False))
    unsafe = [r for r in sel if not _safe_rel(r, strict)]
    for r in unsafe:
        sel.pop(r)
        log(f"  ! nombre no valido en este destino, no se extrae: {r!r}")
    collide = []
    if strict or (dfs is LOCAL and PLATFORM == "macos"):
        seen = {}
        for r in sorted(sel):
            k = r.casefold()
            if k in seen:
                collide.append((r, seen[k]))
            else:
                seen[k] = r
        for r, other in collide:
            sel.pop(r)
            log(f"  ! {r}: en este destino es el mismo archivo que {other} "
                f"(solo cambian mayusculas); no se extrae")
    dirs = set()
    for rel in sel:
        parts = rel.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]))
    for rel in _all_dirs(repo, bytes.fromhex(snap["root"])):
        if wanted(rel) and _safe_rel(rel, strict):
            dirs.add(rel)
    if not sel and not dirs:
        log("Nada que extraer con esa seleccion.")
        return EXIT_FAILED
    total = sum(v[0] for v in sel.values())
    log(f"Extrayendo de la copia {snap['id']} ({_fmt_time(snap['time_ns'])}): "
        f"{len(sel)} archivos, {human(total)} -> {dfs.display(dst_root)}")
    try:
        ensure_safe_roots(repo.root, dst_root, repo.fs, dfs)
    except ValueError:
        log("ERROR: el destino de la extraccion no puede ser el repositorio, ni estar "
            "dentro de el ni contenerlo; elige otra carpeta")
        return EXIT_USAGE
    if args.dry_run:
        for rel, v in sorted(sel.items()):
            log(f"EXTRAER  {human(v[0]):>10}  {rel}")
        return EXIT_OK
    dfs.makedirs(dst_root)
    # bloqueo del destino, como en las copias: dos extracciones (o una copia)
    # a la vez nunca escriben el mismo archivo
    dlock = DestLock(dst_root, getattr(args, "force_unlock", False), dfs)
    try:
        dlock.acquire()
    except (RuntimeError, OSError) as e:
        log(f"ERROR: {e}")
        return EXIT_USAGE
    try:
        return _restore_write(args, repo, dfs, dst_root, sel, dirs, unsafe, collide,
                              total, bool(tree_errors))
    finally:
        dlock.release()


def _restore_write(args, repo, dfs, dst_root, sel, dirs, unsafe, collide, total,
                   tree_errors=False):
    for d in sorted(dirs):
        dfs.makedirs(dfs.join(dst_root, rel_to_fs(dfs, d)))
    PROGRESS.start(total, len(sel))
    show_each = len(sel) <= 500
    failed, damaged = [], []
    failed += [(r, "nombre no valido") for r in unsafe]
    failed += [(r, f"colisiona con {o}") for r, o in collide]
    skipped = 0
    chunk = repo.chunk_size
    fresh = {}
    fresh_lock = threading.Lock()

    def get_block(h):
        """Bloque verificado; si falta, se mira una vez el indice actual (una
        poda en marcha puede haberlo movido a otro paquete)."""
        try:
            return repo.get(h)
        except RepoError:
            with fresh_lock:
                if "r" not in fresh:
                    try:
                        r2 = Repo(repo.fs, repo.root).open()
                        r2.load_index()
                        fresh["r"] = r2
                    except (RepoError, OSError):
                        fresh["r"] = None
                r2 = fresh["r"]
            if r2 is None:
                raise
            return r2.get(h)

    def one(rel, v):
        size, mtime, (meta, content) = v
        dst = dfs.join(dst_root, rel_to_fs(dfs, rel))
        try:
            st = dfs.stat(dst)
            if (st.st_size == size and mtimes_equal(st.st_mtime_ns, mtime)
                    and (not args.verify_existing_sha256
                         or _same_as_chunks(dfs, dst, repo.content_hashes(content),
                                            chunk))):
                PROGRESS.add(size, present=True)
                return "skipped"
        except (OSError, RepoError):
            pass
        try:
            hashes = repo.content_hashes(content)
        except RepoError as e:
            raise RepoError(f"la lista de bloques del archivo esta danada ({e})") from None
        part = dst + PART
        holes = []
        pos = 0
        with dfs.open(part, "wb") as f:
            for i, h in enumerate(hashes):
                if STOP.is_set():
                    raise Interrupted()
                want = min(chunk, size - pos) if i == len(hashes) - 1 else chunk
                try:
                    data = get_block(h)
                except RepoError as e:
                    data = b"\0" * max(0, want)
                    holes.append((pos, pos + len(data), str(e)))
                f.write(data)
                pos += len(data)
                throttle(len(data))
                PROGRESS.add(len(data))
            dfs.sync(f)
        repo.close_my_readers()
        if dfs.getsize(part) != size:
            raise RepoError(f"tamano reconstruido distinto ({dfs.getsize(part)} de {size})")
        dfs.utime(part, mtime, mtime)
        if holes:
            bad_dst = dst + ".DANADO"
            dfs.replace(part, bad_dst)
            report = "".join(f"bytes {a}-{b - 1}: {why}\n" for a, b, why in holes)
            try:
                with dfs.open(bad_dst + ".txt", "wb") as fr:
                    fr.write((f"{rel}: {len(holes)} bloques irrecuperables "
                              f"(rellenos con ceros)\n" + report).encode("utf-8"))
            except OSError:
                pass
            damaged.append((rel, holes))
            return "damaged"
        dfs.replace(part, dst)
        return "ok"

    pool = _Pool(max_workers=max(1, args.file_threads or 4))
    futs = {pool.submit(retry_io, (lambda r=r, v=v: one(r, v)), threading.Event(),
                        f"extrayendo {r}"): r for r, v in sorted(sel.items())}
    try:
        pending = set(futs)
        while pending:
            done, pending = wait(pending, timeout=0.5)
            for fut in done:
                try:
                    r = fut.result()
                    if r == "skipped":
                        skipped += 1
                    elif r == "ok":
                        log(f"  extraido: {futs[fut]} ({human(sel[futs[fut]][0])})",
                            console=show_each)
                except (OSError, RepoError, RuntimeError) as e:
                    failed.append((futs[fut], str(e)))
                    log(f"  ERROR {futs[fut]}: {e}")
                PROGRESS.file_done()
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            announce_stop()
        STOP.set()
        pool.shutdown(wait=False, cancel_futures=True)
        wait_stopped(list(futs))
        raise
    pool.shutdown()
    repo.close_readers()
    if fresh.get("r") is not None:
        fresh["r"].close_readers()
    UI.finish()
    ok = len(sel) - skipped - len(failed) + len(unsafe) + len(collide) - len(damaged)
    log(f"\nExtraccion terminada: {ok} archivos escritos, {skipped} ya estaban iguales, "
        f"{len(damaged)} recuperados en parte, {len(failed)} con errores.")
    if repo.repaired:
        log(f"  ({repo.repaired} bloques danados se reconstruyeron con la paridad)")
    for rel, holes in damaged:
        lost = sum(b - a for a, b, _w in holes)
        log(f"  ~ {rel}: {len(holes)} bloques irrecuperables ({human(lost)} a ceros) -> "
            f"{rel}.DANADO (detalle en {rel}.DANADO.txt)")
    for rel, why in failed:
        log(f"  - {rel}: {why}")
    return EXIT_FAILED if (failed or damaged or tree_errors) else EXIT_OK


def _same_as_chunks(dfs, path, hashes, chunk):
    """--restore --verify-existing-sha256: el archivo que ya hay en DESTINO
    tiene EXACTAMENTE los bloques de la copia (aunque coincidan tamano y
    fecha, se comprueba el contenido)."""
    with dfs.open(path, "rb") as f:
        for h in hashes:
            if STOP.is_set():
                raise Interrupted()
            data = read_exact(f, chunk)
            if hashlib.sha256(data).digest() != h:
                return False
        return not f.read(1)


def _safe_repo_name(name, strict):
    """Un nombre de la copia que se puede escribir sin salir de DESTINO."""
    if not isinstance(name, str) or name in ("", ".", "..") or "/" in name \
            or "\0" in name:
        return False
    if strict and ("\\" in name or ":" in name or name.rstrip(" .") != name):
        return False
    return True


def _safe_rel(rel, strict):
    return all(_safe_repo_name(p, strict) for p in rel.split("/"))


def _all_dirs(repo, h, prefix="", out=None):
    out = [] if out is None else out
    stack = [(h, prefix)]
    while stack:
        h, prefix = stack.pop()
        try:
            entries = repo.get_json(h).get("e", [])
        except RepoError:
            continue
        for e in entries:
            if e[1] == "d":
                rel = f"{prefix}/{e[0]}" if prefix else e[0]
                out.append(rel)
                stack.append((bytes.fromhex(e[2]), rel))
    return out


# ------------------------------------------------- comprobar y reparar

def run_check(args, repo):
    """Comprueba el repositorio. --verify-sha256: relee TODOS los bloques.
    --repair: regenera los indices desde los paquetes, reescribe sanos los
    bloques reparados (paridad/copia) y, con --repair-from, rescata bloques
    identicos de otra carpeta."""
    repair = bool(getattr(args, "repair", False))
    if repair:
        lock = DestLock(repo.root, args.force_unlock, repo.fs)
        try:
            lock.acquire()
        except (RuntimeError, OSError) as e:
            log(f"ERROR: {e}")
            return EXIT_USAGE
        try:
            return _check(args, repo, True)
        finally:
            lock.release()
    return _check(args, repo, False)


def _check(args, repo, repair):
    problems = 0
    if repair:
        log("Regenerando el indice desde los paquetes...")
        for pname, e, used_idx in repo.rebuild_index():
            log(f"  ! paquete {pname}: {e}"
                + ("; se usa su .idx y sus bloques se reescriben" if used_idx else ""))
        repo.write_full_index()
        _clean_tmp_packs(repo)
    else:
        repo.load_index()
        for name, e in repo.index_bad:
            problems += 1
            log(f"  ! indice {name} ilegible: {e}")
    problems += _check_records(repo, repair)
    snaps = repo.snapshots()
    needed = set()
    for s in snaps:
        live, errors = set(), []
        _mark(repo, bytes.fromhex(s["root"]), live, errors)
        needed |= live
        missing = [h for h in live if h not in repo.index and h not in repo.alt]
        if errors or missing:
            problems += 1
            log(f"  ! copia {s['id']} ({_fmt_time(s['time_ns'])}): "
                f"{len(errors)} partes ilegibles, {len(missing)} bloques que faltan")
        else:
            log(f"  copia {s['id']} ({_fmt_time(s['time_ns'])}): completa")
    deep = args.verify_sha256 or repair
    bad = set()
    if deep:
        res = _deep_verify(repo, needed)
        fixed, bad = res["fixed"], res["bad"]
        if res["damaged"]:
            log(f"  {len(res['damaged'])} ubicaciones de bloques en uso estan danadas")
        if res["trailer_bad"]:
            log(f"  {len(res['trailer_bad'])} paquetes con el indice final danado")
        if res["par_bad"]:
            log(f"  {len(res['par_bad'])} archivos de paridad danados o que faltan")
        if fixed:
            log(f"  {len(fixed)} bloques se pueden reconstruir (paridad u otra copia)")
        needs_fix = bool(fixed or res["par_bad"] or res["trailer_bad"])
        if needs_fix and not repair:
            problems += 1
            log("  ejecuta --check --repair para reescribirlos sanos")
        if repair and needs_fix:
            _repair_apply(repo, res)
        if bad and repair and getattr(args, "repair_from", None):
            bad -= _repair_from(args, repo, bad)
        if repair:
            repo.write_full_index()
        if bad:
            problems += 1
            log(f"  ! {len(bad)} bloques irrecuperables")
            _report_damage(repo, snaps, bad)
    log("Repositorio correcto." if not problems and not bad
        else f"Repositorio con problemas ({problems}).")
    return EXIT_FAILED if (problems or bad) else EXIT_OK


def _check_records(repo, repair):
    """Ficha de cada copia y configuracion: las dos copias deben estar y ser
    iguales; con --repair se rehace la que falta o esta danada."""
    problems = 0
    pairs = [((REPO_FILE,), (REPO_FILE + ".copia",), None)]
    names = set()
    for d in ("snapshots", "snapshots-copia"):
        try:
            names |= {n for n in repo.fs.listdir(repo.p(d)) if n.endswith(".json")}
        except FileNotFoundError:
            pass
    for n in sorted(names):
        pairs.append((("snapshots", n), ("snapshots-copia", n), n))
    for a, b, snap_name in pairs:
        raws = []
        for parts in (a, b):
            try:
                raw = repo._read(repo.p(*parts))
                obj = json.loads(raw.decode("utf-8"))
                ok = _snap_ok(obj) if snap_name else (
                    isinstance(obj, dict) and obj.get("format") == "copyresume-backup")
                raws.append(raw if ok else None)
            except FileNotFoundError:
                raws.append(None)
            except (OSError, ValueError, UnicodeDecodeError):
                raws.append(None)
        good = next((r for r in raws if r is not None), None)
        if good is None:
            problems += 1
            log(f"  ! {'/'.join(a)} y su copia estan danadas")
            continue
        if raws[0] == raws[1]:
            continue
        problems += 1
        # raws tiene siempre dos lecturas: la del archivo y la de su copia
        which = [("/".join(p)) for p, r in zip((a, b), raws) if r != good]  # noqa: B905
        if repair:
            for parts, r in zip((a, b), raws):  # noqa: B905
                if r != good:
                    repo.fs.makedirs(repo.fs.dirname(repo.p(*parts)))
                    repo._write_atomic(repo.p(*parts), good)
            log(f"  reparado: {', '.join(which)}")
            problems -= 1
        else:
            log(f"  ! {', '.join(which)}: falta o esta danada (la otra copia esta bien)")
    return problems


def _deep_verify(repo, needed):
    """Relee CADA paquete entero una vez: comprueba cada ubicacion de cada
    bloque (principal y copias), su indice final y su paridad. Devuelve que
    hay que reconstruir ('fixed'), lo irrecuperable ('bad'), las ubicaciones
    danadas, los paquetes con indice final danado y los .par danados."""
    per_pack = {}
    for h, ent in repo.all_entries():
        per_pack.setdefault(ent[0], []).append((h, ent))
    damaged = set()                   # (h, pack, off)
    trailer_bad = set(repo.packs[pn] for pn in per_pack
                      if repo.packs[pn] in repo.trailer_bad)
    par_bad = {}                      # pname -> entradas (para rehacer la paridad)
    total = len(per_pack)
    log(f"Releyendo y verificando {len(needed)} bloques en {total} paquetes...")
    for i, pn in enumerate(sorted(per_pack), 1):
        if STOP.is_set():
            raise KeyboardInterrupt
        pname = repo.packs[pn]
        items = per_pack[pn]
        try:
            raw = repo._read(repo.pack_path(pname))
        except OSError as e:
            log(f"  ! paquete {pname} ilegible: {e}")
            damaged.update((h, pn, ent[1]) for h, ent in items)
            continue
        try:
            trailer = repo._pack_trailer(pname, raw)
        except RepoError:
            trailer = None
            trailer_bad.add(pname)
        for h, ent in items:
            _pn, off, slen, rlen, codec, _k = ent
            if repo._decode(h, raw[off:off + slen], slen, rlen, codec) is None:
                damaged.add((h, pn, off))
        if trailer is not None:
            tset = {(h, o, sl) for h, o, sl, _r, _c, _k in trailer}
            if any((h, ent[1], ent[2]) not in tset for h, ent in items):
                trailer_bad.add(pname)
        members = trailer if trailer is not None else sorted(
            [(h,) + tuple(ent[1:]) for h, ent in items], key=lambda e: e[1])
        if repo.parity and members:
            # bloques danados del paquete (tambien los que ya no estan en el
            # indice): sus grupos de paridad no se pueden comprobar
            bad_offs = {off for (_h, p, off) in damaged if p == pn}
            seen = {(h, ent[1]) for h, ent in items}
            for th, o, sl, rl, c, _k in members:
                if (th, o) not in seen and repo._decode(th, raw[o:o + sl], sl, rl, c) is None:
                    bad_offs.add(o)
            if not _parity_ok(repo, pn, raw, members, bad_offs):
                par_bad[pname] = members
        if TTY and total > 3:
            print(f"\r  paquetes revisados: {i}/{total}", end="", flush=True)
    if TTY and total > 3:
        print()
    # solo cuentan los paquetes que guardan algo en uso
    live_packs = set()
    for h in needed:
        for e in ([repo.index[h]] if h in repo.index else []) + list(repo.alt.get(h, [])):
            live_packs.add(repo.packs[e[0]])
    trailer_bad &= live_packs
    par_bad = {k: v for k, v in par_bad.items() if k in live_packs}
    fixed, bad = [], set()
    for h in repo.by_location(needed):
        locs = ([repo.index[h]] if h in repo.index else []) + list(repo.alt.get(h, []))
        if not locs:
            bad.add(h)
            continue
        hurt = [e for e in locs if (h, e[0], e[1]) in damaged
                or repo.packs[e[0]] in trailer_bad]
        if not hurt:
            continue
        try:
            data = repo.get(h)                 # otra copia o paridad
        except (RepoError, OSError):
            bad.add(h)
            continue
        fixed.append((h, data, locs[0][5]))
    repo.close_readers()
    return {"fixed": fixed, "bad": bad, "damaged": damaged,
            "trailer_bad": trailer_bad, "par_bad": par_bad}


def _parity_ok(repo, pn, raw, members, bad_offs):
    """La paridad (.par) del paquete coincide con sus datos (los grupos con
    algun bloque danado no se pueden comprobar y se saltan)."""
    info = repo._par_info(pn)
    if info is None:
        return False
    head, pdata = info
    try:
        if [list(x) for x in head["m"]] != [[o, sl] for _h, o, sl, *_r in members]:
            return False
        for start, count, maxlen, poff in head["g"]:
            if any(members[j][1] in bad_offs for j in range(start, start + count)):
                continue
            acc = 0
            for j in range(start, start + count):
                o, sl = members[j][1], members[j][2]
                acc ^= int.from_bytes(raw[o:o + sl], "little")
            if acc.to_bytes(maxlen, "little") != bytes(pdata[poff:poff + maxlen]):
                return False
        return True
    except (TypeError, ValueError, KeyError, IndexError, OverflowError):
        return False


def _repair_apply(repo, res):
    """--repair: reescribe sanos los bloques reconstruidos (con su copia y
    paridad nuevas), quita del indice las ubicaciones danadas y rehace los
    .par danados de los paquetes cuyos datos estan bien."""
    fixed = res["fixed"]
    for h, data, kind in fixed:
        codec, stored = _compress(data)
        repo.put_prepared(h, codec, stored, len(data), kind, force=True)
    repo.flush()
    bad_packs = {pn for pn, p in enumerate(repo.packs) if p in res["trailer_bad"]}
    drop = set(res["damaged"])
    fixed_set = {x[0] for x in fixed}
    for h in list(repo.index):
        locs = [repo.index[h]] + repo.alt.get(h, [])
        keep = [e for e in locs if (h, e[0], e[1]) not in drop and e[0] not in bad_packs]
        if not keep:
            continue                       # nada sano: se deja como estaba
        repo.index[h] = keep[-1] if h in fixed_set else keep[0]
        rest = [e for e in keep if e is not repo.index[h]]
        if rest:
            repo.alt[h] = rest
        else:
            repo.alt.pop(h, None)
    if fixed:
        log(f"  {len(fixed)} bloques reescritos sanos")
    for pname, members in res["par_bad"].items():
        if pname in res["trailer_bad"]:
            continue
        pn = repo.pack_no.get(pname)
        if pn is None or any(p == pn for (_h, p, _o) in drop):
            continue                       # con datos danados no se rehace
        try:
            raw = repo._read(repo.pack_path(pname))
            repo._write_atomic(repo.pack_path(pname, ".par"),
                               _build_par(raw, members, repo.parity))
            repo._par_cache.pop(pn, None)
            log(f"  paridad rehecha: {pname}")
        except OSError as e:
            log(f"  ! no se pudo rehacer la paridad de {pname}: {e}")


def _build_par(raw, members, group):
    """Archivo .par de un paquete (mismo formato que _PackWriter)."""
    table, blob, poff = [], [], 0
    for start in range(0, len(members), max(1, group)):
        grp = members[start:start + group]
        acc, maxlen = 0, 0
        for _h, o, sl, *_r in grp:
            acc ^= int.from_bytes(raw[o:o + sl], "little")
            maxlen = max(maxlen, sl)
        pbytes = acc.to_bytes(maxlen, "little")
        table.append([start, len(grp), maxlen, poff])
        blob.append(pbytes)
        poff += len(pbytes)
    head = json.dumps({"m": [[o, sl] for _h, o, sl, *_r in members], "g": table},
                      separators=(",", ":")).encode("utf-8")
    return _PAR_MAGIC + head + b"\n" + b"".join(blob)


def _repair_from(args, repo, bad):
    """Busca en otra carpeta bloques con la misma huella que los danados
    (los bloques van en posiciones fijas de cada archivo)."""
    sfs, root, _info = _local_or_remote(args, args.repair_from, "src")
    log(f"Buscando bloques danados en {sfs.display(root)}...")
    chunk = repo.chunk_size
    found = set()
    for dp, _dirs, files, _o, _meta in fs_walk(sfs, root):
        for name in files:
            if not bad - found:
                break
            path = sfs.join(dp, name)
            try:
                with sfs.open(path, "rb") as f:
                    while True:
                        data = read_exact(f, chunk)
                        if not data:
                            break
                        h = hashlib.sha256(data).digest()
                        if h in bad and h not in found:
                            codec, stored = _compress(data)
                            repo.put_prepared(h, codec, stored, len(data), KIND_DATA,
                                              force=True)
                            found.add(h)
                        if len(data) < chunk:
                            break
            except OSError:
                continue
    repo.flush()
    for h in found:
        if h in repo.alt and h not in repo.index:
            repo.index[h] = repo.alt[h].pop()
        elif h in repo.alt:
            repo.index[h] = repo.alt[h][-1]
    log(f"  {len(found)} bloques recuperados de {sfs.display(root)}")
    if sfs is not LOCAL:
        sfs.close()
    return found


def _report_damage(repo, snaps, bad):
    """Que archivos de que copias se ven afectados por los bloques danados."""
    for s in snaps:
        files, errs = {}, []
        _flatten_tree(repo, bytes.fromhex(s["root"]), "", files, errs)
        hit = []
        for rel, (_size, _mt, (_meta, content)) in files.items():
            try:
                if any(h in bad for h in repo.content_hashes(content)):
                    hit.append(rel)
            except RepoError:
                hit.append(rel)
        if hit or errs:
            log(f"    copia {s['id']}: {len(hit)} archivos afectados"
                + (f", {len(errs)} carpetas ilegibles" if errs else "")
                + " (se pueden extraer en parte con --restore)")
            for rel in hit[:10]:
                log(f"      - {rel}")
            if len(hit) > 10:
                log(f"      ... y {len(hit) - 10} mas")


# ------------------------------------------------- explorador interactivo

def run_browse(args, repo):
    """Explorador interactivo: elegir copia, navegar por sus carpetas como
    estaban en ese momento, marcar y extraer."""
    snaps = repo.snapshots()
    if not snaps:
        log("El repositorio no tiene copias todavia.")
        return EXIT_OK
    if sys.stdin is None:
        log("--browse necesita una consola; usa --list, --show y --restore")
        return EXIT_USAGE
    repo.load_index()

    def ask(prompt):
        try:
            return input(prompt).strip()
        except EOFError:
            return "q"

    def pick():
        run_list(repo)
        while True:
            a = ask("\nCopia (numero, id o fecha; Enter = la ultima; q = salir): ")
            if a.lower() == "q":
                return None
            try:
                return select_snapshot(snaps, a or "latest")
            except RepoError as e:
                print(f"  {e}")

    snap = pick()
    if snap is None:
        return EXIT_OK
    cwd, marked = "", set()
    while True:
        h, _ = _tree_at(repo, snap, cwd)
        prev = _diff_marks(repo, snaps, snap, cwd)
        entries = sorted(repo.get_json(h).get("e", []),
                         key=lambda e: (e[1] != "d", e[0].lower()))
        print(f"\n[{snap['id']}  {_fmt_time(snap['time_ns'])}]  /{cwd}")
        for i, e in enumerate(entries, 1):
            rel = f"{cwd}/{e[0]}" if cwd else e[0]
            sel = "x" if rel in marked else " "
            mark = _entry_mark(e, prev)
            if e[1] == "d":
                print(f"  [{sel}] {i:>4} {mark} {e[0]}/")
            else:
                print(f"  [{sel}] {i:>4} {mark} {e[0]}  ({human(e[2])}, {_fmt_time(e[3])})")
        print("  numero = entrar en carpeta | m N[,N..] = marcar | u N = desmarcar | "
              "a = marcar todo | .. = subir\n  l = ver marcados | x DESTINO = extraer "
              "(lo marcado, o esta carpeta) | c = otra copia | q = salir")
        a = ask("> ")
        if not a:
            continue
        cmd, _, rest = a.partition(" ")
        cmd = cmd.lower()
        if cmd == "q":
            return EXIT_OK
        if cmd == "..":
            cwd = cwd.rsplit("/", 1)[0] if "/" in cwd else ""
        elif cmd == "c":
            new = pick()
            if new is not None:
                if new is not snap and marked:
                    print(f"  (se desmarcan {len(marked)} elementos de la otra copia)")
                snap, cwd, marked = new, "", set()
        elif cmd in ("m", "u"):
            for tok in re.split(r"[ ,]+", rest.strip()):
                if tok.isdigit() and 1 <= int(tok) <= len(entries):
                    rel = f"{cwd}/{entries[int(tok) - 1][0]}" if cwd else entries[int(tok) - 1][0]
                    (marked.add if cmd == "m" else marked.discard)(rel)
        elif cmd == "a":
            for e in entries:
                marked.add(f"{cwd}/{e[0]}" if cwd else e[0])
        elif cmd == "l":
            print("  Marcados:" if marked else "  (nada marcado)")
            for r in sorted(marked):
                print(f"    {r}")
        elif cmd == "x":
            dest = rest.strip().strip('"')
            if not dest:
                print("  indica la carpeta de destino: x C:\\restaurado")
                continue
            what = sorted(marked) if marked else ([cwd] if cwd else [])
            dfs, droot, _info = _local_or_remote(args, dest, "dst")
            try:
                run_restore(args, repo, dfs, droot, paths=what, snap=snap)
            finally:
                if dfs is not LOCAL:
                    dfs.close()
        elif cmd.isdigit() and 1 <= int(cmd) <= len(entries):
            e = entries[int(cmd) - 1]
            if e[1] == "d":
                cwd = f"{cwd}/{e[0]}" if cwd else e[0]
            else:
                print("  es un archivo: usa 'm N' para marcarlo y 'x DESTINO' para extraerlo")


def _local_or_remote(args, raw, side):
    """(fs, raiz, info) para cualquier protocolo: local/UNC, SMB y SFTP con
    su sistema de archivos; FTP/FTPS/WebDAV con StreamFS."""
    if not _is_url(raw):
        return LOCAL, os.path.abspath(raw), None
    info = resolve_credentials(parse_remote(raw), args, side)
    log(f"{'Origen' if side == 'src' else 'Destino'} remoto: {describe_url(info)}"
        + (f" (usuario {info['user']})" if info.get("user") else ""))
    if info["scheme"] in BLOCK_SCHEMES:
        fs = make_vfs(info, args.timeout, {"auth": args.smb_auth,
                                           "encrypt": args.smb_encrypt,
                                           "ssh_key": args.ssh_key})
        return fs, fs.base, info
    fs = StreamFS(info, args, create=(side == "dst"),
                  dry=bool(args.dry_run or args.compare_only))
    # FTP/WebDAV: pocas conexiones simultaneas (muchos servidores limitan)
    args.threads = min(args.threads or 3, 3)
    args.file_threads = min(args.file_threads or 2, 2)
    return fs, "", info


def main_backup(ap, args, flt):
    """--backup / --list / --show / --restore / --browse / --prune / --check."""
    if args.backup:
        sfs, src, _ = _local_or_remote(args, args.origen, "src")
        rfs, rroot, _ = _local_or_remote(args, args.destino, "dst")
        try:
            ensure_safe_roots(src, rroot, sfs, rfs)
        except ValueError as e:
            ap.error(str(e))
        try:
            return run_backup(args, flt, sfs, src, rfs, rroot)
        finally:
            for fs in (sfs, rfs):
                if fs is not LOCAL:
                    fs.close()
    rfs, rroot, _ = _local_or_remote(args, args.origen, "src")
    repo = None
    try:
        repo = Repo(rfs, rroot).open()
        if args.list:
            return run_list(repo)
        if args.show:
            repo.load_index()
            return run_show(args, repo)
        if args.browse:
            return run_browse(args, repo)
        if args.check:
            return run_check(args, repo)
        if args.prune:
            return run_prune(args, repo)
        if args.restore:
            if not args.destino:
                ap.error("--restore necesita REPOSITORIO y DESTINO")
            dfs, droot, _ = _local_or_remote(args, args.destino, "dst")
            try:
                return run_restore(args, repo, dfs, droot)
            finally:
                repo.close_readers()
                if dfs is not LOCAL:
                    dfs.close()
        return EXIT_USAGE
    finally:
        if repo is not None:
            repo.close_readers()
        if rfs is not LOCAL:
            rfs.close()


def _help_epilog():
    """Seccion de ejemplos de la cabecera, para mostrarla en --help."""
    doc = __doc__ or ""
    k = doc.find("EJEMPLOS COMPLETOS")
    tail = doc[k:].rstrip() if k >= 0 else ""
    ext = ("\n\nProtocolos con libreria EXTERNA (el resto va sin "
           "dependencias):\n"
           "  sftp:// y scp://  ->  python -m pip install paramiko\n"
           "  smb://            ->  python -m pip install smbprotocol\n"
           "External-library protocols (everything else is dependency-free):"
           "\n  sftp:// and scp:// -> python -m pip install paramiko\n"
           "  smb://              -> python -m pip install smbprotocol")
    return (tail + ext + "\n\nAyuda completa / full help: lee la cabecera "
            "del script / read the script header, o la carpeta docs/ "
            "(manual completo).")


EPILOG = _help_epilog()
BLOCK_SCHEMES = ("smb", "sftp", "scp")
EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_INTERRUPTED = 0, 1, 2, 130


def _setup_console():
    """Nunca abortar por un nombre de archivo que la consola no sabe
    mostrar (Windows con salida redirigida a un archivo, tareas
    programadas...): se escribe con escapes."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError, OSError):
            pass


def build_parser():
    # Cada opcion: ayuda breve "ES / EN". La explicacion completa con ejemplos
    # esta en la cabecera del script y en docs/. El ancho se le da hecho (el
    # mismo que calcularia, 80 si no se sabe): si no, argparse importa shutil
    # al arrancar (~10 ms) solo para preguntarlo.
    width = _term_cols(80) - 2
    ap = argparse.ArgumentParser(
        prog=os.path.basename(sys.argv[0]),
        add_help=True,
        formatter_class=lambda prog: argparse.RawDescriptionHelpFormatter(
            prog, width=width),
        description="Copia reanudable por bloques con modo espejo y copias de "
                    "seguridad con historial.\n"
                    "Resumable block-level copy with mirror mode and versioned "
                    "backups.",
        epilog=EPILOG)
    ap.add_argument("--version", action="version",
                    version=f"CopyResume {__version__} (huellas de bloque: "
                    + ("BLAKE3)" if BLOCK_HASH_NAME == "blake3" else
                       f"{BLOCK_HASH_NAME}; mas rapido con BLAKE3: {BLAKE3_PIP})"))
    ap.add_argument("origen", metavar="ORIGEN/SOURCE",
                    help="carpeta, archivo o URL remota (smb://, sftp://, ftp://, "
                         "webdav://...) / folder, file or remote URL")
    ap.add_argument("destino", metavar="DESTINO/DEST", nargs="?",
                    help="carpeta de destino local o URL remota; si ORIGEN es un archivo "
                         "suelto, tambien vale la ruta del archivo final (acabada en / o \\ "
                         "es siempre una carpeta). Con --list/--show/--browse/--prune/"
                         "--check no se pone (ORIGEN es el repositorio) / destination "
                         "folder (local or remote URL)")

    g = ap.add_argument_group("filtros / filters")
    g.add_argument("--include", action="append", metavar="PATRON",
                   help="copiar solo archivos que coincidan (o lo que haya en carpetas que "
                        "coincidan); comodines o 're:regex'; repetible / copy only matching "
                        "files (or folders' contents); wildcards or 're:regex'; repeatable. "
                        "Ej./E.g.: --include '*.pdf'  --include 're:\\.(jpe?g|png)$'")
    g.add_argument("--exclude", action="append", metavar="PATRON",
                   help="excluir archivos o carpetas; comodines o 're:regex'; '/x' = solo en "
                        "la raiz, 'x/' = solo carpetas; repetible / exclude files or folders; "
                        "'/x' = root only, 'x/' = folders only; repeatable. "
                        "Ej./E.g.: --exclude '*.tmp'  --exclude 're:(^|/)node_modules/'")
    g.add_argument("--filter-file", action="append", metavar="ARCHIVO",
                   help="leer include/exclude de un archivo, una regla por linea "
                        "/ read include/exclude from a file, one rule per line. "
                        "Ej./E.g.: --filter-file filtros.txt")
    g.add_argument("--ignore-name-collisions", action="store_true",
                   help="permitir nombres que solo cambian mayusculas (peligro "
                        "en SMB/Windows) / allow names differing only by case "
                        "(dangerous on SMB/Windows)")

    g = ap.add_argument_group("espejo / mirror")
    g.add_argument("--mirror", action="store_true",
                   help="dejar DESTINO igual que ORIGEN (crea carpetas vacias, retira sobrantes "
                        "a cuarentena; detecta archivos movidos) / make DEST identical to SOURCE "
                        "(creates empty folders, moves extras to quarantine; detects moves)")
    g.add_argument("--mirror-delete-delay", type=int, default=7, metavar="DIAS",
                   help="dias en cuarentena antes de borrar; 0 = borrar ya (7) "
                        "/ days in quarantine before deletion; 0 = delete now (7)")
    g.add_argument("--no-empty-dirs", action="store_true",
                   help="no crear carpetas vacias del origen (por defecto si se crean) "
                        "/ do not create empty source folders (created by default)")

    g = ap.add_argument_group("sincronizacion / sync")
    g.add_argument("--sync", action="store_true",
                   help="crea DESTINO si falta y copia solo diferencias "
                        "(activa --delta en archivos grandes) / create DEST if missing and "
                        "copy differences only (enables --delta for big files). "
                        "Ej./E.g.: --sync   --sync --mirror")
    g.add_argument("--delta", action="store_true",
                   help="si el archivo ya existe, solo reescribe los bloques "
                        "distintos (todos los protocolos) / if the file exists, only rewrite "
                        "differing blocks (all protocols). Ej./E.g.: --delta")
    g.add_argument("--no-manifest", action="store_true",
                   help="con --sync/--delta, no guardar huellas de bloques en "
                        "DESTINO/.copyresume (sin ellas --delta tiene que releer el destino) "
                        "/ with --sync/--delta, do not keep block hashes in DEST/.copyresume "
                        "(--delta must then re-read the destination)")

    g = ap.add_argument_group(
        "copias de seguridad con historial / versioned backups",
        "Repositorio por bloques con deduplicacion, compresion rapida e historial. "
        "Ej./E.g.:  ORIGEN REPO --backup --keep 30   |   REPO --list   |   REPO --browse"
        "   |   REPO --show --at 2026-12-01   |   REPO DESTINO --restore --at 3 "
        "--path docs/2026")
    g.add_argument("--backup", action="store_true",
                   help="crear una copia (version) nueva de ORIGEN en el repositorio DESTINO "
                        "(se crea si no existe) / create a new backup version")
    g.add_argument("--list", action="store_true",
                   help="listar las copias del repositorio ORIGEN / list backups")
    g.add_argument("--show", action="store_true",
                   help="ver el arbol de una copia (como estaba todo en ese momento; + nuevo, "
                        "* cambiado) / show a backup as a tree")
    g.add_argument("--browse", action="store_true",
                   help="explorador interactivo: elegir copia, navegar, marcar y extraer / "
                        "interactive browser")
    g.add_argument("--restore", action="store_true",
                   help="reconstruir todo o parte de una copia en DESTINO / restore")
    g.add_argument("--prune", action="store_true",
                   help="aplicar --keep* sin hacer copia / apply retention only")
    g.add_argument("--check", action="store_true",
                   help="comprobar el repositorio (con --verify-sha256 relee todos los "
                        "bloques) / check the repository")
    g.add_argument("--at", metavar="COPIA", default="latest",
                   help="que copia: numero de --list, -1 (la ultima), id, o fecha "
                        "'AAAA-MM-DD[ HH:MM]' (la ultima hasta entonces) / which backup")
    g.add_argument("--path", action="append", metavar="RUTA",
                   help="con --show/--restore: solo esta carpeta o archivo de la copia; "
                        "repetible / only this path (repeatable)")
    g.add_argument("--depth", type=int, metavar="N",
                   help="con --show: niveles de carpetas a mostrar / tree depth")
    g.add_argument("--keep", type=int, metavar="N",
                   help="conservar las ultimas N copias / keep the last N backups")
    g.add_argument("--keep-daily", type=int, metavar="N",
                   help="y una por dia de los ultimos N dias / one per day")
    g.add_argument("--keep-weekly", type=int, metavar="N",
                   help="y una por semana de las ultimas N semanas / one per week")
    g.add_argument("--keep-monthly", type=int, metavar="N",
                   help="y una por mes de los ultimos N meses / one per month")
    g.add_argument("--parity", type=int, metavar="N",
                   help="paridad de recuperacion: 1 bloque de paridad por cada N (16, "
                        "~6 %% de espacio; 0 = sin paridad). Un bloque danado de cada grupo "
                        "se reconstruye solo / recovery parity: 1 per N blocks (16)")
    g.add_argument("--repair", action="store_true",
                   help="con --check: regenerar indices desde los paquetes y reescribir "
                        "sanos los bloques reparados / with --check: repair")
    g.add_argument("--repair-from", metavar="CARPETA",
                   help="con --check --repair: rescatar bloques danados de una carpeta con "
                        "los mismos datos (p. ej. el origen) / heal blocks from a folder")
    g.add_argument("--chunk-kb", type=int, default=1024, metavar="KB",
                   help="tamano de bloque del repositorio al crearlo (1024): mas pequeno = "
                        "mas deduplicacion, mas grande = menos indice / repository block size")

    g = ap.add_argument_group("comparacion / comparison")
    g.add_argument("--size-only", action="store_true",
                   help="actual solo si coincide el tamano (ignora fechas) / "
                        "up to date by size only (ignore dates). "
                        "Ej./E.g.: --size-only")
    g.add_argument("--update", action="store_true",
                   help="no sobrescribir si el destino es mas reciente "
                        "/ do not overwrite if dest is newer. "
                        "Ej./E.g.: --update")

    g = ap.add_argument_group("rendimiento / performance")
    g.add_argument("--threads", type=int, default=None, metavar="N",
                   help="bloques en paralelo en archivos grandes (auto: 2 local y "
                        "UNC en Windows, 4 en Linux/macOS, 8 smb:// y sftp://) / "
                        "parallel blocks for big files (auto: 2 local and UNC on "
                        "Windows, 4 on Linux/macOS, 8 smb:// and sftp://). "
                        "Ej./E.g.: --threads 8")
    g.add_argument("--file-threads", type=int, default=None, metavar="N",
                   help="archivos pequenos copiados a la vez (auto: 4 local, 8 red) / "
                        "small files copied at once (auto: 4 local, 8 network). "
                        "Ej./E.g.: --file-threads 16")
    g.add_argument("--block-mb", type=int, default=16, metavar="MB",
                   help="tamano de bloque en MB (16) / block size in MB (16). "
                        "Ej./E.g.: --block-mb 4")
    g.add_argument("--buffered-io", action="store_true",
                   help="en Windows, leer y escribir con la cache del sistema "
                        "en vez de sin ella / on Windows, read and write through "
                        "the system cache instead of without it")
    g.add_argument("--bwlimit", type=bwlimit_type, default=0, metavar="LIMITE",
                   help="ancho de banda maximo (red/destino); 0 = sin limite (0) / "
                        "max bandwidth (network/dest); 0 = no limit (0). "
                        "Ej./E.g.: --bwlimit 5M  --bwlimit 500")

    g = ap.add_argument_group("verificacion / verification")
    g.add_argument("--verify-tail", type=int, default=None, metavar="N",
                   help="al reanudar, ultimos bloques a comprobar (4; 2 en destinos "
                        "de red) / on resume, last blocks to check (4; 2 on network)")
    g.add_argument("--verify-all", action="store_true",
                   help="al reanudar, comprobar todos los bloques copiados "
                        "/ on resume, check all copied blocks")
    g.add_argument("--verify-final", action="store_true",
                   help="al terminar cada archivo, releer y comprobar todos sus bloques "
                        "/ after each file, re-read and check all its blocks")
    g.add_argument("--verify-sha256", action="store_true",
                   help="al terminar cada archivo, comparar SHA-256 origen/destino (recomendado) "
                        "/ after each file, compare source/dest SHA-256 (recommended)")
    g.add_argument("--verify-existing-sha256", action="store_true",
                   help="comparar SHA-256 tambien de los archivos que parecen al dia (lento) "
                        "/ also compare SHA-256 of files that look up to date (slow)")

    g = ap.add_argument_group(
        "credenciales remotas / remote credentials",
        "Sin la clave en la URL tambien vale COPYRESUME_PASSWORD (o COPYRESUME_SRC_PASSWORD / "
        "COPYRESUME_DST_PASSWORD) / Instead of the URL, COPYRESUME_PASSWORD etc. also work.")
    for side, label in (("", ""), ("src-", "ORIGEN/SOURCE: "), ("dst-", "DESTINO/DEST: ")):
        g.add_argument(f"--{side}user", metavar="USUARIO",
                       help=f"{label}usuario si la URL no lo lleva (SMB: DOMINIO\\usuario o "
                            f"usuario@dominio) / user when the URL has none")
        g.add_argument(f"--{side}password", metavar="CLAVE",
                       help=f"{label}clave (visible en la lista de procesos: mejor "
                            f"--password-file o la variable) / password (visible to other "
                            f"processes: prefer --password-file or the variable)")
        g.add_argument(f"--{side}password-file", metavar="ARCHIVO",
                       help=f"{label}leer la clave de la primera linea de ARCHIVO / "
                            f"read the password from the first line of FILE")
    g.add_argument("--ask-password", action="store_true",
                   help="pedir la clave por teclado (sin eco) / prompt for the password")
    g.add_argument("--smb-auth", choices=("negotiate", "ntlm", "kerberos"),
                   default="negotiate",
                   help="metodo de autenticacion SMB (negotiate) / SMB auth method")
    g.add_argument("--smb-encrypt", action="store_true",
                   help="exigir cifrado SMB3 / require SMB3 encryption")
    for opt, who in (("--smb-client", "origen y destino / source and destination"),
                     ("--src-smb-client", "solo el ORIGEN / SOURCE only"),
                     ("--dst-smb-client", "solo el DESTINO / DESTINATION only")):
        g.add_argument(opt, choices=("auto", "windows", "python"),
                       default="auto" if opt == "--smb-client" else None,
                       help=f"SMB en Windows, {who}: windows = cliente del sistema "
                            f"(una conexion por servidor), python = smb:// de "
                            f"smbprotocol (una conexion por hilo), auto = una ruta "
                            f"UNC lenta (VPN) va por smb:// (auto) / Windows SMB "
                            f"client, Python smb://, or auto")
    g.add_argument("--ssh-key", metavar="ARCHIVO",
                   help="clave privada SSH para sftp:// / SSH private key for sftp://")

    g = ap.add_argument_group("red y seguridad / network and safety")
    g.add_argument("--max-retry-min", type=float, metavar="MIN",
                   help="minutos maximos reintentando un corte; 0 = sin limite (si no se "
                        "pone: sin limite mientras el servidor no responda; 30 para lo "
                        "demas) / max minutes retrying a drop; 0 = no limit (if not given: "
                        "no limit while the server does not answer; 30 otherwise)")
    g.add_argument("--max-retries", type=int, metavar="N",
                   help="reintentos por operacion ante cortes; 0 = sin limite (si no se "
                        "pone, como --max-retry-min) / retries per operation on drops; "
                        "0 = no limit (if not given, like --max-retry-min). "
                        "Ej./E.g.: --max-retries 50")
    g.add_argument("--timeout", "--ftp-timeout", dest="timeout", type=int,
                   default=30, metavar="SEG",
                   help="timeout de conexion y E/S de los remotos en segundos (30) / "
                        "remote connection and I/O timeout in seconds (30)")
    g.add_argument("--require-mount", action="store_true",
                   help="abortar si DESTINO no esta en un recurso montado (no el disco del "
                        "sistema) / abort if DEST is not on a mounted filesystem")
    g.add_argument("--force-unlock", action="store_true",
                   help="ignorar un bloqueo de otra ejecucion (solo si seguro) "
                        "/ ignore a lock from another run (only if sure)")
    g.add_argument("--no-cleanup", action="store_true",
                   help="no borrar restos huerfanos de copias anteriores "
                        "/ do not delete orphan leftovers from previous copies")
    g.add_argument("--snapshot", nargs="?", const="auto", default="auto",
                   choices=("auto", "always", "never"),
                   help="archivos en uso: auto = instantanea VSS/APFS solo para los "
                        "bloqueados (por defecto); always = todo el origen desde la "
                        "instantanea; never = nunca / locked files: auto (default), "
                        "always, never")
    g.add_argument("--no-snapshot", dest="snapshot", action="store_const",
                   const="never", help="= --snapshot never")
    g.add_argument("--fs-freeze", action="store_true",
                   help="(Linux, root) congelar el FS del origen durante cada "
                        "archivo para una imagen consistente / (Linux, root) "
                        "freeze the source FS per file for a consistent image")

    g = ap.add_argument_group("salida / output")
    g.add_argument("--dry-run", action="store_true",
                   help="simular: mostrar que haria sin cambiar nada "
                        "/ simulate: show what would happen without changing anything")
    g.add_argument("--compare-only", action="store_true",
                   help="solo comparar e informar; no copiar ni crear nada / compare "
                        "and report only; copy or create nothing. "
                        "Ej./E.g.: --compare-only")
    g.add_argument("--lines", action="store_true",
                   help="progreso en lineas nuevas (para logs) "
                        "/ progress on new lines (for logs)")
    g.add_argument("--log", metavar="ARCHIVO",
                   help="ademas de la consola, anadir con fecha/hora a ARCHIVO / "
                        "also append with timestamp to FILE. "
                        "Ej./E.g.:  --log /var/log/copia.log")
    g.add_argument("--ask", action="store_true",
                   help="preguntar antes de sustituir (por defecto sustituye "
                        "sin preguntar) / ask before replacing (default "
                        "replaces without asking). Ej./E.g.:  --ask")
    return ap


BACKUP_ACTIONS = ("backup", "list", "show", "browse", "restore", "prune", "check")


def check_args(ap, args):
    acts = [a for a in BACKUP_ACTIONS if getattr(args, a)]
    if len(acts) > 1:
        ap.error("elige solo una de --" + ", --".join(acts))
    if acts and acts[0] in ("list", "show", "browse", "prune", "check") and args.destino:
        ap.error(f"--{acts[0]} solo lleva el REPOSITORIO (sin DESTINO)")
    if (not acts or acts[0] in ("backup", "restore")) and not args.destino:
        ap.error("falta DESTINO")
    for name in ("keep", "keep_daily", "keep_weekly", "keep_monthly", "depth"):
        v = getattr(args, name)
        if v is not None and v < 0:
            ap.error(f"--{name.replace('_', '-')} no puede ser negativo")
    if not 64 <= args.chunk_kb <= 65536:
        ap.error("--chunk-kb debe estar entre 64 y 65536")
    if args.parity is not None and not 0 <= args.parity <= 256:
        ap.error("--parity debe estar entre 0 y 256")
    if (args.repair or args.repair_from) and not args.check:
        ap.error("--repair y --repair-from van con --check")
    if args.repair_from:
        args.repair = True
    for name, lo, hi in (("threads", 1, 64), ("file_threads", 1, 64),
                         ("block_mb", 1, 1024)):
        v = getattr(args, name)
        opt = "--" + name.replace("_", "-")
        if v is not None and not lo <= v <= hi:
            ap.error(f"{opt} debe estar entre {lo} y {hi}")
    if args.verify_tail is not None and args.verify_tail < 0:
        ap.error("--verify-tail no puede ser negativo")
    if args.mirror_delete_delay < 0:
        ap.error("--mirror-delete-delay no puede ser negativo")
    if (args.max_retry_min or 0) < 0:
        ap.error("--max-retry-min no puede ser negativo")
    if (args.max_retries or 0) < 0:
        ap.error("--max-retries no puede ser negativo")
    if args.timeout < 1:
        ap.error("--timeout debe ser al menos 1 segundo")
    if args.size_only and (args.delta or args.sync):
        ap.error("--size-only y --delta/--sync son incompatibles "
                 "(el modo delta necesita calcular huellas)")
    for raw in (args.origen, args.destino):
        if os.name == "nt" and re.fullmatch(r"[A-Za-z]:", raw or ""):
            ap.error(f"'{raw}' es la carpeta ACTUAL de esa unidad, no su raiz; "
                     f"escribe {raw}\\ o la carpeta completa")
    if args.sync:
        args.delta = True           # sincronizar implica delta por bloques
    if args.fs_freeze:
        if PLATFORM != "linux":
            ap.error("--fs-freeze solo existe en Linux (en Windows/Mac usa "
                     "--snapshot)")
        if not hasattr(os, "geteuid") or os.geteuid() != 0:
            ap.error("--fs-freeze necesita permisos de root (sudo)")
        if not shutil.which("fsfreeze"):
            ap.error("--fs-freeze necesita el comando fsfreeze (util-linux)")


def _read_filter_files(ap, args):
    for fpath in args.filter_file or []:
        try:
            with open(fpath, "r", encoding="utf-8-sig") as fh:
                flines = fh.readlines()
        except OSError as e:
            ap.error(f"no se pudo leer --filter-file {fpath}: {e}")
        for num, line in enumerate(flines, 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            # comentario al final: espacio + '#' + espacio (asi un nombre
            # como "Notas #1.txt" no se corta); en una regex no se toca nada
            if not re.search(r"(?i)^\S+\s+re:", s):
                s = re.sub(r"\s+#(\s.*)?$", "", s)
            parts = s.split(None, 1)
            kw = parts[0].lower()
            rest = parts[1].strip() if len(parts) > 1 else ""
            if kw in ("include", "--include", "+") and rest:
                args.include = (args.include or []) + [rest]
            elif kw in ("exclude", "--exclude", "-") and rest:
                args.exclude = (args.exclude or []) + [rest]
            else:
                ap.error(f"{fpath}:{num}: la linea debe empezar por include/exclude "
                         f"(include/exclude keyword required): {s!r}")


def main():
    global TTY, COLOR, RETRY_MAX_SEC, MAX_RETRIES, LOG_FH, RATE, DIRECT_IO
    _setup_console()
    ap = build_parser()
    args = ap.parse_args()
    check_args(ap, args)
    if args.max_retry_min is not None:
        # solo --max-retry-min: manda el tiempo, no el numero de intentos
        RETRY_MAX_SEC, MAX_RETRIES = args.max_retry_min * 60, 0
    if args.max_retries is not None:
        MAX_RETRIES = args.max_retries
    if args.buffered_io:
        DIRECT_IO = "off"
    if args.lines:
        TTY = False
    if TTY:
        UI.vt = _enable_vt()
        COLOR = UI.vt and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"
    if args.bwlimit:
        RATE = RateLimiter(args.bwlimit)
    if args.log:
        try:
            LOG_FH = open(args.log, "a", encoding="utf-8", errors="replace")
        except OSError as e:
            ap.error(f"no se pudo abrir --log {args.log}: {e}")
        atexit.register(_close_log)
        atexit.register(_log_footer)        # se ejecuta ANTES de cerrar el log
        _RUN["t0"] = time.time()
        _log_header()
    _read_filter_files(ap, args)
    try:
        flt = Filters(args.include, args.exclude)
    except ValueError as e:
        ap.error(str(e))
    log(f"CopyResume {__version__} | Sistema: {PLATFORM} | Python {sys.version.split()[0]}"
        f" | Huellas: {BLOCK_HASH_NAME.upper()}")
    try:
        rc = run_main(ap, args, flt)
    except (KeyboardInterrupt, Interrupted):
        # Aqui los hilos de copia ya han parado (cada parte espera a los suyos
        # tras el Ctrl+C) y los bloqueos estan liberados. Se sale ya: sin
        # esperar a hilos ociosos ni mostrar errores internos de Python.
        announce_stop()
        log("\nInterrumpido. Ejecuta el mismo comando para continuar donde se quedo.")
        _RUN["rc"] = EXIT_INTERRUPTED
        exit_now(EXIT_INTERRUPTED)
    except RemoteError as e:
        log(f"ERROR remoto: {e}")
        rc = EXIT_FAILED
    except OSError as e:
        log(f"ERROR: {e}")
        rc = EXIT_FAILED
    _race_memo_expire()
    _RUN["rc"] = rc
    sys.exit(rc)


def _smb_mode(args, side):
    """--src-smb-client / --dst-smb-client, o --smb-client (auto)."""
    return (getattr(args, f"{side}_smb_client", None)
            or getattr(args, "smb_client", None) or "auto")


def _unc_split(path):
    """(servidor, recurso, resto) de una ruta \\\\servidor\\recurso\\resto de
    Windows, o None."""
    if os.name != "nt" or not path:
        return None
    p = path.replace("/", "\\")
    if p.upper().startswith("\\\\?\\UNC\\"):
        p = "\\\\" + p[8:]
    elif p.startswith(("\\\\?\\", "\\\\.\\")):
        return None
    if not p.startswith("\\\\"):
        return None
    parts = p[2:].split("\\")
    if len(parts) < 2 or not parts[0] or not parts[1]:
        return None
    return parts[0], parts[1], "\\".join(x for x in parts[2:] if x)


def tcp_rtt(host, port, tries=3, timeout=3.0):
    """Lo que tarda en abrirse una conexion TCP con el servidor (un viaje de
    ida y vuelta), en segundos: la mejor de unas pocas, o None si no
    conecta. Ninguna cache puede contestar por el servidor (con consultas
    SMB, el cliente de Windows responde a veces desde su cache y una VPN
    parece la red local). El nombre se resuelve una sola vez y no cuenta (no
    es un viaje al servidor); con _socket, porque el modulo socket arrastra
    selectors e idna (~15 ms al arrancar entre todo)."""
    import _socket as sock_c
    try:
        addrs = sock_c.getaddrinfo(host.encode() if host.isascii() else host,
                                   port, 0, sock_c.SOCK_STREAM)
    except (OSError, UnicodeError):
        return None
    best = None
    for _ in range(tries):
        for addr in addrs:
            try:
                s = sock_c.socket(*addr[:3])
            except OSError:
                continue
            try:
                s.settimeout(timeout)
                t0 = time.perf_counter()
                s.connect(addr[4])
                dt = time.perf_counter() - t0
            except OSError:
                continue
            finally:
                s.close()
            addrs = [addr]           # las siguientes, directas a la que contesto
            break
        else:
            return best
        best = dt if best is None else min(best, dt)
    return best


_RTT_SEEN = {}


def response_time(fs, root):
    """Ida y vuelta a un lado de la copia: TCP al servidor si es de red; si
    no (disco local), una consulta. Se mide una vez por ejecucion."""
    key = (id(fs), str(root))
    if key not in _RTT_SEEN:
        _RTT_SEEN[key] = _response_time(fs, root)
    v = _RTT_SEEN[key]
    if isinstance(v, Future):
        v = _RTT_SEEN[key] = v.result()
    return v


def response_time_ahead(fs, root):
    """Empieza ya, en otro hilo, la medida de un lado que va por TCP (ruta
    UNC, smb://), para que se haga mientras se recorre el origen: en una VPN
    son unos cuantos viajes de ida y vuelta que asi no se esperan. Las otras
    (una consulta por la misma conexion que el recorrido) se miden cuando
    hacen falta."""
    key = (id(fs), str(root))
    if key not in _RTT_SEEN and (isinstance(fs, SMBVFS)
                                 or (fs is LOCAL and _unc_split(root))):
        fut = _RTT_SEEN[key] = Future()

        def measure():
            try:
                fut.set_result(_response_time(fs, root))
            except BaseException as e:
                fut.set_exception(e)
        # un hilo suelto y no un _Pool: si el programa sale antes de usar la
        # medida (un error, Ctrl+C), no espera a que termine
        try:
            _thread.start_new_thread(measure, ())
        except RuntimeError:
            del _RTT_SEEN[key]                  # se mide cuando haga falta


def _response_time(fs, root):
    if fs is LOCAL:
        unc = _unc_split(root)
        if unc:
            return tcp_rtt(unc[0], 445)
        return probe_latency(lambda: fs.stat(root))
    if isinstance(fs, SMBVFS):
        return tcp_rtt(fs.host, fs.port)
    # sftp://: una consulta por la conexion que ya se usa (paramiko no tiene
    # cache que conteste por el servidor). Una conexion TCP suelta no: sshd
    # la anota como cliente que se fue sin identificarse, y las
    # protecciones del servidor (PerSourcePenalties...) acaban bloqueando la IP
    # si el mismo comando se repite seguido.
    return probe_latency(lambda: fs.stat(root))


def no_limit(args):
    """Sin limite de reintentos (no puesto, o 0)."""
    return not (args.max_retries or args.max_retry_min)


def watch_net(args, fs, root):
    """Un lado de la copia que ya ha respondido: se empieza a medir su tiempo
    de respuesta y, si es de red, mientras no responda se reintenta sin
    limite (salvo que se haya puesto uno)."""
    response_time_ahead(fs, root)
    if not no_limit(args) or not fs.is_network(root):
        return
    if isinstance(fs, SMBVFS) or (fs is LOCAL and _unc_split(root)):
        # si el puerto 445 no respondio ni al empezar (otro transporte), que
        # no responda no quiere decir nada
        NET_DOWN.append(lambda: response_time(fs, root) is not None
                        and _response_time(fs, root) is None)
    elif fs is LOCAL:
        # unidad de red o montaje: al caerse puede decir "no existe"
        NET_DOWN.append(lambda: not fs.exists(root))
    else:
        NET_DOWN.append(lambda: _response_time(fs, root) is None)


def watch_end(args, end):
    """watch_net para un lado del ejecutor de flujos (FTP, WebDAV u otro)."""
    if isinstance(end, FSEnd):
        watch_net(args, end.fs, end.root)
    elif no_limit(args):
        NET_DOWN.append(lambda: tcp_rtt(end.info["host"], end.port) is None)


def _smbprotocol_installed():
    import importlib.util
    try:
        return importlib.util.find_spec("smbclient") is not None
    except (ImportError, ValueError):
        return False


def _smb_url_as_unc(ap, args, side, info):
    """--smb-client windows con una URL smb://: la misma ruta por el cliente
    SMB de Windows (\\\\servidor\\recurso\\...)."""
    who = "Origen" if side == "src" else "Destino"
    if os.name != "nt":
        ap.error("--smb-client windows solo existe en Windows (en Linux y macOS, "
                 "smb:// siempre usa smbprotocol)")
    if (info.get("user") or info.get("pw") is not None
            or getattr(args, f"{side}_user", None)
            or getattr(args, f"{side}_password", None)
            or getattr(args, f"{side}_password_file", None)):
        ap.error(f"{who.lower()}: con el cliente SMB de Windows se usan las credenciales "
                 f"de Windows (las de la sesion o las guardadas); quita el usuario y la "
                 f"clave, o usa --{side}-smb-client python")
    if info.get("port") not in (None, 445):
        ap.error("el cliente SMB de Windows solo usa el puerto 445")
    path = info["path"].strip("/")
    if not path:
        ap.error("falta el recurso en la URL: smb://servidor/RECURSO/ruta")
    unc = "\\\\" + info["host"] + "\\" + path.replace("/", "\\")
    log(f"{who}: {unc} (cliente SMB de Windows)")
    return os.path.abspath(unc)


_RACE_CHUNK = 2 * 1024 * 1024
# El cliente de Windows se mide como copia sin la cache: un bloque detras de
# otro, cada uno con varias peticiones en camino a la vez. Con trozos de 2 MB
# de uno en uno por hilo salia hasta 3 veces mas lento que al copiar (medido
# con una ruta UNC: 41 MB/s frente a 137 MB/s de smb://) y ganaba smb://,
# que gastaba 5 veces mas CPU (1 GB: 7,3 s frente a 1,4 s).
_RACE_WBLOCK = DIRECT_CHUNK * DIRECT_DEPTH_NET
_RACE_RBLOCK = DIRECT_CHUNK_LOCAL * DIRECT_DEPTH


def _measure_speed(nthreads, secs, make_worker, chunk=_RACE_CHUNK):
    """Velocidad (bytes/s) de varios hilos trabajando a la vez durante secs.
    make_worker() -> (paso(posicion) -> bytes hechos, cerrar()). Cada hilo
    pide la siguiente posicion, de chunk en chunk (todos avanzan juntos por
    el archivo)."""
    lock = threading.Lock()
    st = {"off": 0, "bytes": 0, "err": None}
    t_end = time.perf_counter() + secs

    def run():
        try:
            step, close = make_worker()
        except Exception as e:           # no se pudo ni abrir
            st["err"] = e
            return
        try:
            while time.perf_counter() < t_end and not STOP.is_set():
                with lock:
                    off = st["off"]
                    st["off"] += chunk
                n = step(off)
                if not n:
                    break
                with lock:
                    st["bytes"] += n
        except Exception as e:
            st["err"] = e
        finally:
            with contextlib.suppress(Exception):
                close()
    t0 = time.perf_counter()
    ths = [threading.Thread(target=run, daemon=True, name="prueba-smb")
           for _ in range(max(1, nthreads))]
    for t in ths:
        t.start()
    for t in ths:
        t.join(secs + 120)
    el = max(time.perf_counter() - t0, 1e-6)
    if not st["bytes"]:
        raise st["err"] or OSError(errno.EIO, "la prueba no movio datos")
    return st["bytes"] / el


def _find_big_file(root, min_size=128 * 1024 * 1024, budget=400):
    """Un archivo grande del origen para medir la lectura (busqueda corta)."""
    best, seen = None, 0
    todo = deque([(root, 0)])
    while todo and seen < budget:
        d, depth = todo.popleft()
        try:
            with os.scandir(lp(d)) as it:
                for e in it:
                    seen += 1
                    if e.name in INTERNAL_NAMES:
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if depth < 4:
                                todo.append((os.path.join(d, e.name), depth + 1))
                        elif e.is_file(follow_symlinks=False):
                            size = e.stat(follow_symlinks=False).st_size
                            if size >= min_size and (best is None or size > best[1]):
                                best = (os.path.join(d, e.name), size)
                    except OSError:
                        continue
        except OSError:
            continue
    return best


def _race_memo_path():
    """Donde se recuerda que cliente SMB gano hace poco (de este usuario)."""
    d = os.environ.get("COPYRESUME_STATE_DIR") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "CopyResume")
    return os.path.join(d, "cliente-smb.json")


def _race_key(side, host, share, user, rtt):
    """Clave del ganador recordado. La distancia entra en ella: el mismo
    servidor por la red local o por la VPN puede tener otro ganador."""
    far = ("?" if rtt is None else "cerca" if rtt < 0.002
           else "lejos" if rtt >= FAR_RTT else "medio")
    return "|".join((side, host.lower(), share.lower(), (user or "").lower(), far))


def _race_memo_live(now):
    """Lo recordado que aun vale (medido hace menos de SMB_RACE_KEEP_SEC)."""
    try:
        with open(_race_memo_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in (d.items() if isinstance(d, dict) else ())
            if isinstance(v, dict) and isinstance(v.get("t"), (int, float))
            and 0 <= now - v["t"] < SMB_RACE_KEEP_SEC
            and v.get("choice") in ("windows", "python")}


def _race_memo_get(key):
    """{'choice', 'win', 'py', 't'} si se midio hace menos de
    SMB_RACE_KEEP_SEC (15 min). Si ya no queda nada vigente, el archivo (y
    su carpeta, si queda vacia) se borra: pasado ese rato no sirve."""
    if SMB_RACE_KEEP_SEC <= 0:
        return None
    live = _race_memo_live(time.time())
    if not live:
        _race_memo_drop()
    return live.get(key)


def _race_memo_drop():
    """Borra lo recordado (y su carpeta, si queda vacia)."""
    p = _race_memo_path()
    try:
        os.remove(p)
    except OSError:
        return
    if not os.environ.get("COPYRESUME_STATE_DIR"):
        with contextlib.suppress(OSError):
            os.rmdir(os.path.dirname(p))


def _race_memo_expire():
    """Al terminar cualquier copia: si lo recordado ya caduco (se escribe
    al anotar el ultimo ganador), se borra; si no, se quedaria hasta la
    proxima copia que vuelva a medir el cliente SMB."""
    try:
        old = time.time() - os.stat(_race_memo_path()).st_mtime >= SMB_RACE_KEEP_SEC
    except OSError:
        return
    if old:
        _race_memo_drop()


def _race_memo_put(key, choice, win, py):
    """Anota el ganador (y quita los que ya caducaron)."""
    if SMB_RACE_KEEP_SEC <= 0:
        return
    p = _race_memo_path()
    tmp = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp"
    now = time.time()
    try:
        d = _race_memo_live(now)
        d[key] = {"choice": choice, "win": win, "py": py, "t": now}
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, p)
    except OSError:                      # no se pudo guardar: se medira otra vez
        with contextlib.suppress(OSError):
            os.remove(tmp)


def _race_memo_note(e, side):
    when = time.strftime("%H:%M", time.localtime(e["t"]))
    speeds = ""
    if isinstance(e.get("win"), (int, float)) and isinstance(e.get("py"), (int, float)):
        speeds = f": Windows {human(e['win'])}/s, smb:// {human(e['py'])}/s"
    return (f"medido a las {when}{speeds}; se vuelve a medir pasados "
            f"{SMB_RACE_KEEP_SEC // 60:.0f} min; para fijarlo: "
            f"--{side}-smb-client windows|python")


def _smb_race(args, side, path, fs):
    """--smb-client auto: mide el cliente SMB de Windows y el de Python con
    la misma ruta y devuelve el mas rapido ('windows' o 'python'). Destino:
    escribe unos segundos en un temporal dentro de .copyresume (se borra);
    origen: lee unos segundos de un archivo grande (cada cliente una mitad,
    para que la cache del servidor no favorezca a ninguno)."""
    who = "Origen" if side == "src" else "Destino"
    n_win = args.threads or 4            # lo que usaria cada uno al copiar
    n_py = args.threads or 8
    buf = os.urandom(_RACE_CHUNK)
    log(f"{who}: comparando la velocidad del cliente SMB de Windows y de smb:// "
        f"(unos {2 * SMB_RACE_SEC:.0f} s)...")
    if side == "dst":
        if not os.path.isdir(lp(path)):
            if not getattr(args, "sync", False):
                return "windows", None, None
            os.makedirs(lp(path), exist_ok=True)
        name = f"prueba-{os.urandom(16).hex()}.tmp"
        wdir = os.path.join(path, MANIFEST_DIR)
        wfile = os.path.join(wdir, name)
        vfile = fs.join(fs.base, MANIFEST_DIR, name)
        try:
            os.makedirs(lp(wdir), exist_ok=True)
            with open(lp(wfile), "wb"):
                pass

            def stepper(f):
                def step(off):
                    f.seek(off)
                    f.write(buf)
                    return _RACE_CHUNK
                return step, f.close

            direct = _direct_wanted(LOCAL, wfile)

            def win_worker():
                if not direct:
                    return stepper(open(lp(wfile), "r+b"))
                w = _DirectWriter(wfile, DIRECT_CHUNK, DIRECT_DEPTH_NET)
                blk = mmap.mmap(-1, _RACE_WBLOCK)       # alineado a pagina
                blk.write(buf * (_RACE_WBLOCK // _RACE_CHUNK))
                mv = memoryview(blk)

                def step(off):
                    w.write_at(off, mv, 0, _RACE_WBLOCK)
                    return _RACE_WBLOCK

                def close():
                    w.close()
                    mv.release()
                    blk.close()
                return step, close

            def py_worker():
                return stepper(fs.open(vfile, "r+b"))
            try:
                win = (_measure_speed(1, SMB_RACE_SEC, win_worker, _RACE_WBLOCK)
                       if direct else _measure_speed(n_win, SMB_RACE_SEC, win_worker))
            except Exception:
                win = 0.0
            with open(lp(wfile), "r+b") as f:     # el de Python empieza de cero
                f.truncate(0)
            try:
                py = _measure_speed(n_py, SMB_RACE_SEC, py_worker)
            except Exception:
                py = 0.0
        finally:
            with contextlib.suppress(OSError):
                os.remove(lp(wfile))
            with contextlib.suppress(OSError):  # la carpeta, solo si quedo vacia
                os.rmdir(lp(wdir))
    else:
        big = _find_big_file(path)
        if big is None:
            log(f"  {who.lower()}: no hay archivos grandes para medir la lectura; "
                f"se usa el cliente SMB de Windows")
            return "windows", None, None
        bpath, size = big
        half = (size // 2) // _RACE_CHUNK * _RACE_CHUNK
        rel = os.path.relpath(bpath, path)
        vpath = fs.join(fs.base, *rel.split(os.sep))

        def reader(open_fn, base):
            def make():
                f = open_fn()

                def step(off):
                    f.seek(base + off % max(half, _RACE_CHUNK))
                    return len(f.read(_RACE_CHUNK))
                return step, f.close
            return make
        span = max(half // _RACE_RBLOCK * _RACE_RBLOCK, _RACE_RBLOCK)

        def win_direct():
            r = _DirectReader(bpath, DIRECT_CHUNK_LOCAL, DIRECT_DEPTH)
            blk = mmap.mmap(-1, _RACE_RBLOCK)           # alineado a pagina
            mv = memoryview(blk)

            def step(off):
                return r.readinto_at(off % span, mv, _RACE_RBLOCK)

            def close():
                r.close()
                mv.release()
                blk.close()
            return step, close
        try:
            win = (_measure_speed(1, SMB_RACE_SEC, win_direct, _RACE_RBLOCK)
                   if DIRECT_IO != "off" else
                   _measure_speed(n_win, SMB_RACE_SEC,
                                  reader(lambda: open(lp(bpath), "rb"), 0)))
        except Exception:
            win = 0.0
        try:
            py = _measure_speed(n_py, SMB_RACE_SEC, reader(lambda: fs.open(vpath, "rb"), half))
        except Exception:
            py = 0.0
    choice = "python" if py > win * SMB_RACE_MARGIN else "windows"
    return choice, win, py


def _unc_as_smb(ap, args, side, path, unc, mode):
    """Ruta \\\\servidor\\recurso por smb:// (smbprotocol). Con --smb-client
    python siempre. Con auto, se prueban los dos clientes unos segundos y se
    usa el mas rapido: el de Windows usa UNA sola conexion por servidor y
    smb:// una por hilo, pero gasta mas CPU. Sin usuario, smb:// entra con
    el de la sesion de Windows. Devuelve (fs, ruta, info) o None para el
    cliente de Windows."""
    who = "Origen" if side == "src" else "Destino"
    host, share, rest = unc
    if mode == "auto" and (getattr(args, "dry_run", False)
                           or getattr(args, "compare_only", False)):
        return None                      # simular: sin pruebas de escritura
    if not _smbprotocol_installed():
        if mode == "python":
            ap.error("--smb-client python necesita la libreria smbprotocol: "
                     "python -m pip install smbprotocol")
        rtt = tcp_rtt(host, 445)
        if rtt is not None and rtt >= FAR_RTT:
            log(f"  aviso: {who.lower()} {path}: responde en {_ms(rtt)} (lejos, VPN?) y "
                f"smb:// podria ir mas rapido, pero falta la libreria smbprotocol "
                f"(python -m pip install smbprotocol); se usa el cliente SMB de Windows")
        return None
    memo_key = memo = None
    if mode == "auto":
        # el mismo comando hace un momento (mismo servidor, recurso, usuario
        # y distancia): sin repetir la prueba (~8 s)
        memo_key = _race_key(side, host, share, getattr(args, f"{side}_user", None),
                             tcp_rtt(host, 445))
        memo = _race_memo_get(memo_key)
        if memo is not None and memo["choice"] == "windows":
            log(f"{who}: cliente SMB de Windows ({_race_memo_note(memo, side)})")
            return None
    info = {"scheme": "smb", "user": None, "pw": None, "host": host, "port": None,
            "path": "/" + share + ("/" + rest.replace("\\", "/") if rest else "")}
    try:
        info = resolve_credentials(info, args, side)
        fs = make_vfs(info, args.timeout, {"auth": args.smb_auth,
                                           "encrypt": args.smb_encrypt,
                                           "ssh_key": args.ssh_key})
    except (RemoteError, OSError) as e:
        if mode == "python":
            ap.error(f"{who.lower()}: no se pudo entrar por smb:// en "
                     f"{describe_url(info)}: {e}")
        hint = (f"; para que smb:// pueda entrar (y comparar cual va mas rapido): "
                f"--{side}-user USUARIO --ask-password" if not info.get("user") else "")
        log(f"  aviso: {who.lower()} {path}: no se pudo entrar por smb:// con "
            f"{'el usuario ' + info['user'] if info.get('user') else 'el usuario de la sesion de Windows'}"
            f" ({e}); se usa el cliente SMB de Windows{hint}")
        return None
    user = (f"usuario {info['user']}" if info.get("user")
            else "usuario de la sesion de Windows")
    if mode == "auto" and memo is not None:      # smb:// gano hace un momento
        log(f"{who}: {describe_url(info)} por smb:// con una conexion por hilo "
            f"({user}; {_race_memo_note(memo, side)})")
    elif mode == "auto":
        try:
            choice, win, py = _smb_race(args, side, path, fs)
        except Exception as e:           # la prueba fallo: lo de siempre
            choice, win, py = "windows", None, None
            log(f"  aviso: {who.lower()}: no se pudo comparar la velocidad ({e})")
        if win and py:                   # medidos los dos: se recuerda un rato
            _race_memo_put(memo_key, choice, win, py)
        if win is not None:
            log(f"  {who.lower()}: cliente de Windows {human(win)}/s, smb:// {human(py)}/s "
                f"-> se usa {'smb://' if choice == 'python' else 'el cliente de Windows'}"
                f" (para fijarlo: --{side}-smb-client windows|python)")
        if choice != "python":
            fs.close()
            return None
        log(f"{who}: {describe_url(info)} por smb:// con una conexion por hilo ({user})")
    else:
        log(f"{who}: {describe_url(info)} (smb:// de Python, {user})")
    return fs, fs.base, info


def _endpoint(ap, args, raw, side):
    """(fs, ruta, info) de un argumento. info = URL analizada (sin clave en
    los mensajes) o None si es local; fs = None si es FTP/WebDAV."""
    mode = _smb_mode(args, side)
    if not _is_url(raw):
        path = os.path.abspath(raw)
        unc = _unc_split(path)
        if unc and mode != "windows" and not any(
                getattr(args, a, False) for a in BACKUP_ACTIONS):
            got = _unc_as_smb(ap, args, side, path, unc, mode)
            if got is not None:
                return got
        return LOCAL, path, None
    try:
        parsed = parse_remote(raw)
    except RemoteError as e:
        ap.error(str(e))
    if parsed["scheme"] == "smb" and mode == "windows":
        return LOCAL, _smb_url_as_unc(ap, args, side, parsed), None
    try:
        info = resolve_credentials(parsed, args, side)
    except RemoteError as e:
        ap.error(str(e))
    if info["scheme"] in BLOCK_SCHEMES:
        opts = {"auth": args.smb_auth, "encrypt": args.smb_encrypt,
                "ssh_key": args.ssh_key}
        log(f"{'Origen' if side == 'src' else 'Destino'} remoto: {describe_url(info)}"
            + (f" (usuario {info['user']})" if info.get("user") else ""))
        fs = _first_connection(lambda: make_vfs(info, args.timeout, opts))
        return fs, fs.base, info
    return None, None, info


def _first_connection(connect):
    """Un servidor que no responde al empezar: dos intentos mas (no sin
    limite: puede ser una direccion mal escrita)."""
    for left in (2, 1, 0):
        try:
            return connect()
        except (OSError, RemoteError) as e:
            if not left or not is_transient_io_error(e):
                raise
            log(f"  {e} -> otro intento en 5s")
        if STOP.wait(5):
            raise Interrupted()


def _share_ready(path):
    """Lo mismo con un recurso de red de Windows (o montado): si no se ve ni
    la ruta ni ninguna carpeta por encima, dos intentos mas."""
    if not is_network_path(path):
        return
    for left in (2, 1, 0):
        cur, up = None, os.path.abspath(path)
        while up != cur:
            if LOCAL.isdir(up) or LOCAL.exists(up):
                return
            cur, up = up, os.path.dirname(up)
        if left:
            log(f"  no responde: {path} -> otro intento en 5s")
            if STOP.wait(5):
                raise Interrupted()


def _first_look(look, fs, path):
    """look(path) al empezar, cuando aun no se espera a que vuelva la red: si
    en un recurso de Windows (o montado) no esta, se confirma con el recurso
    a la vista (un corte justo ahora dice lo mismo)."""
    try:
        seen = look(path)
        if seen or fs is not LOCAL:
            return seen
    except OSError:
        if fs is not LOCAL or not is_network_path(path):
            raise
    _share_ready(path)
    return look(path)


IDLE_PASSES = 3         # pasadas seguidas sin avanzar antes de rendirse


def run_passes(one):
    """Hace una copia por red (one) y, si acaba mal y ha habido un corte,
    espera a que vuelva la conexion y la repite sola, como si se lanzara otra
    vez el mismo comando: lo que ya esta no se copia. Deja de repetir cuando
    acaba bien, cuando falla sin cortes o tras IDLE_PASSES pasadas seguidas
    sin avanzar con los dos lados respondiendo (lo que falla es otra cosa)."""
    idle, best = 0, float("inf")
    while True:
        NET_CUT.clear()
        probes, NET_DOWN[:] = NET_DOWN[:], []
        t0, err = PROGRESS.t0, None
        try:
            rc = one()
            if rc == EXIT_OK:
                return rc
        except (OSError, RemoteError) as e:
            if not is_transient_io_error(e):
                raise
            err = e
            NET_CUT.set()
        NET_DOWN[:] = NET_DOWN or probes        # (si no llego ni a empezar)
        down = net_down()
        left = PROGRESS.total - PROGRESS.done if PROGRESS.t0 != t0 else best
        idle = 0 if down or left < best else idle + 1
        best = min(best, left)
        if STOP.is_set() or idle >= IDLE_PASSES or not (down or NET_CUT.is_set()):
            if err is not None:
                raise err
            return rc
        log("\nCorte de red" + (f" ({err})" if err else "") + ": cuando vuelva la conexion "
            "se repasa todo y se copia lo que falte (Ctrl+C para salir)")
        while STOP.wait(5) or net_down():
            if STOP.is_set():
                raise Interrupted()
        section("Ha vuelto la conexion")


def make_vfs(info, timeout, opts):
    if info["scheme"] == "smb":
        return SMBVFS(info, timeout, opts)
    return SFTPVFS(info, timeout, opts)


def run_main(ap, args, flt):
    if any(getattr(args, a) for a in BACKUP_ACTIONS):
        try:
            return main_backup(ap, args, flt)
        except RepoError as e:
            log(f"ERROR: {e}")
            return EXIT_FAILED
    section("Preparacion")
    s_url, d_url = _is_url(args.origen), _is_url(args.destino)
    for raw, url in ((args.origen, s_url), (args.destino, d_url)):
        if not url:
            _share_ready(raw)
    sfs, src, s_info = _endpoint(ap, args, args.origen, "src")
    try:
        dfs, dst, d_info = _endpoint(ap, args, args.destino, "dst")
    except BaseException:
        getattr(sfs, "close", lambda: None)()
        raise
    try:
        if sfs is None or dfs is None:
            # Algun extremo es FTP/WebDAV: ejecutor de flujos (cada archivo,
            # un flujo; varios a la vez, cada uno con su conexion).
            def copy():
                return main_remote(args, flt, s_info if s_url else None,
                                   d_info if d_url else None,
                                   sfs if s_url else None, dfs if d_url else None)
            net = True
        else:
            def copy():
                return main_local(ap, args, flt, sfs, src, dfs, dst, args.destino)
            net = sfs.is_network(src) or dfs.is_network(dst)
        if net and no_limit(args) and not (args.dry_run or args.compare_only):
            return run_passes(copy)
        return copy()
    finally:
        for fs in (sfs, dfs):
            if fs is not None and fs is not LOCAL:
                try:
                    fs.close()
                except Exception:
                    pass


class Job:
    """Un archivo a copiar."""
    __slots__ = ("src", "dst", "rel", "size", "mtime")

    def __init__(self, src, dst, rel, size, mtime):
        self.src, self.dst, self.rel, self.size, self.mtime = src, dst, rel, size, mtime


def _is_fs_root(fs, path):
    """Raiz de una unidad o del sistema (C:\\, /). La raiz de un recurso de
    red (\\\\NAS\\fotos) no cuenta: es la carpeta que el usuario eligio."""
    if getattr(fs, "SHARE_ROOT_OK", False):
        return False                     # smb://servidor/recurso
    if getattr(fs, "remote", False):
        return fs.dirname(path) == path or path.rstrip("/") in ("", "/")
    ap = os.path.abspath(path)
    if os.name == "nt":
        drive, rest = os.path.splitdrive(ap)
        if drive.startswith(("\\\\", "//")) and not drive.startswith(("\\\\?\\", "\\\\.\\")):
            return False                 # \\servidor\\recurso
    return os.path.dirname(ap) == ap


def _require_mount_error(dst_root):
    """--require-mount: mensaje de error si DESTINO no esta en un recurso
    montado (en Windows: si esta en el disco del sistema), o None."""
    if os.name == "nt":
        ap = os.path.abspath(dst_root)
        drive = os.path.splitdrive(ap)[0]
        sysdrive = os.environ.get("SystemDrive", "C:")
        if drive.upper() == sysdrive.upper():
            return (f"El destino esta en el disco del sistema ({sysdrive}), no en un "
                    f"recurso montado: {dst_root}")
        return None
    mp = _mount_of(_nearest_existing(dst_root))
    if mp is None or mp == "/":
        return f"El destino no esta en un recurso montado (esta en {mp or '/'}): {dst_root}"
    return None


def _mount_of(path):
    """Punto de montaje que contiene path (o None)."""
    p = os.path.abspath(path)
    while True:
        if os.path.ismount(p):
            return p
        parent = os.path.dirname(p)
        if parent == p:
            return None
        p = parent


def _nearest_existing(path):
    p = os.path.abspath(path)
    while not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def _src_inside_dest(sfs, src_path, token):
    """ORIGEN dentro de DESTINO aunque se escriban distinto (UNC frente a
    disco local, IP frente a nombre, dos montajes del mismo recurso): se
    busca NUESTRO bloqueo (con su marca unica) en ORIGEN y sus carpetas
    padre."""
    p = src_path
    for _ in range(64):
        cand = sfs.join(p, LOCK_FILE)
        try:
            if sfs.isfile(cand) and _lock_read(sfs, cand).get("token") == token:
                return True
        except OSError:
            pass
        parent = sfs.dirname(p)
        if not parent or parent == p:
            break
        p = parent
    return False


def walk_source(sfs, src_path, dfs, dst_root, flt, token=None, skip_paths=(),
                errors=None):
    """Recorre ORIGEN una vez. Devuelve (jobs, carpetas, protegidas):
    protegidas = enlaces a carpetas, uniones, FIFO y enlaces rotos que no se
    copian; el espejo NO toca lo que haya en esas rutas del destino.
    Una subcarpeta que no se puede leer no para la copia: se anota en
    'errors' (salvo las del sistema) y su ruta queda protegida."""
    jobs, edirs, protected = [], [], []
    skipped_internal, links = 0, []
    skip_keys = {sfs.key(p) for p in skip_paths}

    def walk_err(path, e):
        rel = rel_posix(sfs, path, src_path)
        protected.append(rel)
        if rel.rpartition("/")[2].casefold() in _SYSTEM_DIRS_CF:
            log(f"  aviso: carpeta del sistema sin permiso de lectura, se omite: {rel}")
            return
        log(f"  ERROR: no se puede leer la carpeta {rel}: {e}")
        if errors is not None:
            errors.append((rel + "/", f"no se pudo leer: {e}"))

    for dp, dirs, files, others, meta in fs_walk(sfs, src_path, onerror=walk_err):
        if STOP.is_set():
            raise KeyboardInterrupt
        rd = rel_posix(sfs, dp, src_path)
        keep = []
        for d in dirs:
            rel_d = f"{rd}/{d}" if rd else d
            if not rd and d.casefold() in _INTERNAL_CF:
                continue        # cuarentena/huellas de CopyResume: nunca se copian
            if flt.dir_excluded(rel_d):
                continue
            keep.append(d)
        dirs[:] = keep
        if rd:
            edirs.append(rd)
        for name in others:
            rel_o = f"{rd}/{name}" if rd else name
            # protegido salvo que se EXCLUYA (un --include de archivos no
            # puede dejar sin proteccion la ruta de un enlace)
            if flt.dir_excluded(rel_o) or flt.excluded(rel_o):
                continue
            links.append(rel_o)
            protected.append(rel_o)
        for name in files:
            rel = f"{rd}/{name}" if rd else name
            if name == LOCK_FILE:
                if token and _lock_read(sfs, sfs.join(dp, name)).get("token") == token:
                    raise ValueError(
                        "DESTINO esta dentro de ORIGEN (se ha encontrado su bloqueo "
                        f"en {rel}); elige dos rutas independientes")
                continue
            if not rd and name.casefold() in _INTERNAL_CF:
                continue
            if name.endswith((PART, STATE, PART_LOCK) + LEGACY) or is_gone(name):
                skipped_internal += 1
                continue
            full = sfs.join(dp, name)
            if skip_keys and sfs.key(full) in skip_keys:
                continue
            if not flt.file_ok(rel):
                continue
            size, mtime = meta.get(name, (None, None))
            jobs.append(Job(full, dfs.join(dst_root, rel_to_fs(dfs, rel)), rel,
                            size, mtime))
    if skipped_internal:
        log(f"  aviso: se omiten {skipped_internal} archivos temporales de CopyResume "
            f"(.cpypart*) que hay en el origen")
    if links:
        log(f"  aviso: {len(links)} enlaces/uniones/archivos especiales del origen no se "
            f"copian (y el espejo no toca su ruta en el destino):")
        for r in links[:10]:
            log(f"    - {r}")
        if len(links) > 10:
            log(f"    ... y {len(links) - 10} mas")
    return jobs, edirs, protected


def _file_done_line(rel, size, res, el, console=True):
    """Una linea legible por archivo copiado (consola y --log)."""
    w, r = res.get("written", 0), res.get("reused", 0)
    extra = []
    if r:
        extra.append(f"{human(w)} escritos, {human(r)} iguales")
    if el >= 2:
        extra.append(f"{human_time(el)}, {human(max(w, 1) / max(el, 0.001))}/s")
    log(f"  copiado: {rel} ({human(size)}" + ("; " + "; ".join(extra) if extra else "")
        + ")", console=console)


def _local_paths(paths):
    out = []
    for p in paths:
        if p:
            out.append(os.path.abspath(p))
    return out


def main_local(ap, args, flt, sfs, src_path, dfs, dst_path, dst_raw):
    """ORIGEN y DESTINO locales, UNC, SMB (smb://) o SFTP: motor de bloques
    completo. Devuelve el codigo de salida."""
    # ---- origen
    try:
        sst = _first_look(sfs.stat, sfs, src_path)
    except OSError as e:
        if isinstance(e, FileNotFoundError):
            log(f"El origen no existe o no es accesible: {sfs.display(src_path)}")
        else:
            log(f"No se puede leer el origen {sfs.display(src_path)}: {e}")
        return EXIT_FAILED
    is_dir = statmod.S_ISDIR(sst.st_mode)
    if not is_dir and not statmod.S_ISREG(sst.st_mode):
        log(f"El origen no es un archivo ni una carpeta: {sfs.display(src_path)}")
        return EXIT_FAILED
    if args.mirror and not is_dir:
        ap.error("--mirror solo se puede usar cuando ORIGEN es una carpeta")

    # ---- destino
    trailing = dst_raw.endswith(("/", "\\"))
    if is_dir:
        dst_root, dst_file = dst_path, None
    elif trailing or _first_look(dfs.isdir, dfs, dst_path):
        dst_root = dst_path
        dst_file = dfs.join(dst_root, sfs.basename(src_path))
    else:
        dst_file = dst_path
        dst_root = dfs.dirname(dst_file)
    try:
        ensure_safe_roots(src_path, dst_root if is_dir else dst_file, sfs, dfs)
    except ValueError as e:
        ap.error(str(e))
    local_dst = not getattr(dfs, "remote", False)
    if args.require_mount and local_dst:
        why = _require_mount_error(dst_root)
        if why:
            log(why)
            return EXIT_FAILED
    simulate = args.dry_run or args.compare_only
    if not _first_look(dfs.isdir, dfs, dst_root):
        if args.sync and not simulate:
            log(f"Creando destino: {dfs.display(dst_root)}")
            try:
                dfs.makedirs(dst_root)
            except OSError as e:
                log(f"No se pudo crear el destino {dfs.display(dst_root)}: {e}")
                return EXIT_FAILED
        elif not (args.sync and simulate):
            log(f"El destino no existe (esta montado/conectado?): {dfs.display(dst_root)}")
            return EXIT_FAILED
    if args.mirror and _is_fs_root(dfs, dst_root):
        ap.error("por seguridad, --mirror no permite usar la raiz de una unidad o del "
                 "sistema como destino")
    if args.fs_freeze:
        if getattr(sfs, "remote", False) or not local_dst:
            ap.error("--fs-freeze solo con ORIGEN y DESTINO locales")
        sm, dm = _mount_of(src_path), _mount_of(dst_root)
        if sm and dm and sm == dm:
            ap.error("--fs-freeze: ORIGEN y DESTINO estan en el mismo montaje "
                     "(se bloquearian las escrituras en destino)")
        for f in [args.log] + [getattr(sys.stdout, "name", None)]:
            if f and isinstance(f, str) and os.path.exists(f) and sm \
                    and _mount_of(os.path.abspath(f)) == sm:
                ap.error(f"--fs-freeze: {f} esta en el sistema de archivos del origen "
                         f"y se quedaria bloqueado al congelarlo")

    # ---- hilos: auto segun red/local
    lib = getattr(sfs, "remote", False) or getattr(dfs, "remote", False)
    net = lib or dfs.is_network(dst_root) or sfs.is_network(src_path)
    if net and not simulate:
        watch_net(args, dfs, dst_root)
        watch_net(args, sfs, src_path)
    if args.threads is None:
        # smb:// y sftp://: cada hilo lleva su propia conexion y lo que manda
        # es la latencia -> 8 bloques a la vez. En Windows (disco local, ruta
        # UNC o unidad de red) cada bloque se lee y se escribe sin la cache,
        # en orden y con varias peticiones en camino: con 2 hilos uno lee
        # mientras el otro escribe, y con mas no va mas rapido (medido con
        # 1 GB en disco local, mediana de 5: 2 hilos 6,5 s, 4 hilos 8,0 s;
        # hacia y desde una ruta UNC la diferencia cambiaba de signo de una
        # tanda a otra). Con la cache (Linux, macOS, --buffered-io), 4.
        args.threads = 8 if lib else (2 if os.name == "nt" and DIRECT_IO != "off" else 4)
    if args.verify_tail is None:
        # al reanudar se releen del destino los ultimos bloques del diario
        # (cada uno se anoto despues de forzarlo a disco): en red, 2
        args.verify_tail = 2 if net else 4
    if args.file_threads is None:
        args.file_threads = 8 if net else 4
        if net and (response_time(dfs, dst_root) or 0) >= FAR_FILES_RTT:
            # destino lejos (VPN): cada archivo pequeno es una ristra de viajes
            # de ida y vuelta; con mas a la vez se tapan las esperas
            args.file_threads = 16
    if args.ask or args.fs_freeze:
        args.file_threads = 1       # preguntas/congelado: un archivo a la vez

    # ---- bloqueo (antes de recorrer el origen: asi se detecta DESTINO dentro
    # de ORIGEN aunque se escriban distinto)
    lock = None
    if not simulate:
        lock = DestLock(dst_root, args.force_unlock, dfs)
        try:
            through_cuts(lock.acquire, "bloqueando el destino")
        except RuntimeError as e:
            log(f"ERROR: {e}")
            return EXIT_USAGE
        except OSError as e:
            log(f"ERROR: no se pudo crear el bloqueo en el destino: {e}")
            return EXIT_USAGE
        if is_dir and _src_inside_dest(sfs, src_path, lock.token):
            lock.release()
            ap.error("ORIGEN esta dentro de DESTINO (es la misma carpeta vista por otra "
                     "ruta); elige dos rutas independientes")
        # otra copia en una carpeta que contiene este destino (escribiria los
        # mismos archivos): se mira DESPUES de crear el bloqueo propio
        try:
            up = _ancestor_copy(dfs, dst_root)
        except OSError:
            up = None
        if up:
            where, who = up
            if args.force_unlock:
                log(f"aviso: se ignora (--force-unlock) que otra copia trabaja en "
                    f"{dfs.display(where)} ({who})")
            else:
                lock.release()
                log(f"ERROR: otra copia esta trabajando en {dfs.display(where)}, que "
                    f"contiene este destino ({who}).\nEspera a que termine o, si "
                    f"seguro que no es asi, usa --force-unlock.")
                return EXIT_USAGE
    walk_errors = []
    try:
        log_paths = _local_paths([args.log]) if args.log else []
        if is_dir:
            log("Buscando archivos y carpetas en el origen...")
            try:
                jobs, expected_dirs, protected = walk_source(
                    sfs, src_path, dfs, dst_root, flt,
                    token=lock.token if lock else None,
                    skip_paths=log_paths if not getattr(sfs, "remote", False) else (),
                    errors=walk_errors)
            except ValueError as e:
                ap.error(str(e))
            except OSError as e:
                log(f"ERROR: no se pudo recorrer el origen: {e}")
                return EXIT_FAILED
            total = sum(j.size or 0 for j in jobs)
            log(f"{_n(len(jobs), 'archivo', 'archivos')} ({human(total)}) y "
                f"{_n(len(expected_dirs), 'carpeta', 'carpetas')} en el origen")
            if name_collisions(expected_dirs + [j.rel for j in jobs], args):
                return EXIT_FAILED
        else:
            jobs = [Job(src_path, dst_file, sfs.basename(src_path),
                        sst.st_size, sst.st_mtime_ns)]
            expected_dirs, protected = [], []
        return run_jobs(args, flt, sfs, src_path, dfs, dst_root, jobs,
                        expected_dirs, is_dir, protected, log_paths, simulate,
                        walk_errors=walk_errors)
    finally:
        if lock is not None:
            lock.release()


def _dest_dir_guard(dfs, dst_root):
    """Comprueba (una vez por carpeta) que ninguna carpeta del camino dentro
    de DESTINO es un enlace o union: escribir a traves de ella cambiaria
    archivos FUERA del destino."""
    if getattr(dfs, "remote", False):
        return lambda path: None
    ok = set()
    root = os.path.abspath(dst_root)
    seen = set()                        # carpetas ya comprobadas enteras

    def check(path):
        # Se baja desde la raiz carpeta a carpeta (nunca subiendo con
        # dirname: en la raiz de un recurso de red, \\servidor\\recurso, el
        # padre de "\\servidor\\recurso\\" es el mismo y no se acabaria nunca).
        d = os.path.dirname(os.path.abspath(path))
        if d in seen:
            return
        try:
            rel = os.path.relpath(d, root)
        except ValueError:
            return                      # otra unidad: no es del destino
        if rel == os.curdir or rel == os.pardir or rel.startswith(os.pardir + os.sep):
            seen.add(d)
            return
        cur = root
        for part in rel.split(os.sep):
            cur = os.path.join(cur, part)
            if cur in ok:
                continue
            try:
                st = os.lstat(lp(cur))
            except FileNotFoundError:
                return                  # aun no existe (se creara): nada mas abajo
            if statmod.S_ISLNK(st.st_mode) or (
                    getattr(st, "st_file_attributes", 0) & 0x400):
                raise RuntimeError(
                    f"{cur} es un enlace/union dentro del destino; no se escribe a "
                    f"traves de el (cambiaria archivos fuera del destino)")
            ok.add(cur)
        seen.add(d)
    return check


def run_jobs(args, flt, sfs, src_root, dfs, dst_root, jobs, expected_dirs,
             is_dir, protected=(), log_paths=(), simulate=False, walk_errors=()):
    """Copia todos los archivos y aplica el espejo. Devuelve el codigo de salida.

    El destino se recorre UNA sola vez (scan_destination): restos, sobrantes,
    carpetas y tamano/fecha de cada archivo. Plan automatico segun el tamano:
    los archivos pequenos (un bloque) van en paralelo de --file-threads en
    --file-threads; los grandes van uno detras de otro, cada uno con --threads
    bloques en paralelo (el siguiente empieza cuando al anterior solo le
    quedan sus ultimos bloques); y las dos colas trabajan A LA VEZ.
    """
    t_start = time.time()
    failed_list = []          # [(rel, motivo)] -> se listan al final y en --log
    orphans, extras, dirpaths, dmeta = [], [], [], {}
    scan_ok = True
    bs = args.block_mb * 1024 * 1024
    SIDES.reset()
    if not simulate:
        # que lado esta lejos (VPN): un viaje de ida y vuelta a cada uno
        log(f"Respuesta (una consulta): origen {_ms(response_time(sfs, src_root))}, "
            f"destino {_ms(response_time(dfs, dst_root))}")

    # (con el bloqueo creado dentro, el destino existe: no se pregunta)
    if is_dir and (not simulate or dfs.isdir(dst_root)):
        log("Escaneando el destino...")
        partials, nested = [], []
        try:
            orphans, extras, dirpaths, dmeta = scan_destination(
                dst_root, flt, [j.rel for j in jobs],
                want_orphans=not args.no_cleanup, want_extras=args.mirror,
                dfs=dfs, protected=protected,
                skip_paths=log_paths if not getattr(dfs, "remote", False) else (),
                partials=partials, locks=nested)
            set_dest_mtime_hint([m for _s, m in dmeta.values()])
        except OSError as e:
            scan_ok = False
            log(f"  aviso: no se pudo escanear el destino: {e}")
        # otra copia trabajando en una subcarpeta del destino (escribiria los
        # mismos archivos): nuestro bloqueo ya existia al escanear
        for lpath, lrel in (nested if scan_ok and not simulate else ()):
            who = _other_copy(dfs, lpath)
            if not who:
                continue
            where = lrel.replace("\\", "/").rpartition("/")[0]
            if args.force_unlock:
                log(f"  aviso: se ignora (--force-unlock) que otra copia trabaja en "
                    f"{where} ({who})")
                continue
            log(f"ERROR: otra copia esta trabajando en {where}, dentro de este "
                f"destino ({who}).\nEspera a que termine o, si seguro que no es "
                f"asi, usa --force-unlock.")
            return EXIT_USAGE
        if scan_ok and partials and not simulate:
            # archivos movidos en el origen con su copia a medias: el parcial
            # se va con ellos (antes de limpiar restos y aplicar el espejo)
            keep = move_partials(sfs, dfs, dst_root, jobs, partials, dmeta)
            if keep:
                orphans = [(p, r) for p, r in orphans if dfs.key(p) not in keep]
                extras = [(p, r) for p, r in extras if dfs.key(p) not in keep]
    for pat in flt.unused():
        log(f"  aviso: el patron {pat} no coincide con nada (revisa como esta escrito)")

    # candado por archivo solo si el escaneo no ha podido mirar los bloqueos
    # de otras copias en las subcarpetas
    file_locks = not (is_dir and scan_ok)

    # ---- decidir que hay que copiar (sin tocar el destino archivo a archivo)
    def src_meta(j):
        if j.size is None or j.mtime is None:
            try:
                st = sfs.stat(j.src)
                j.size, j.mtime = st.st_size, st.st_mtime_ns
            except OSError:
                return False
        return True

    renames = []
    if args.mirror and extras and scan_ok:
        renames, extras = plan_moves(sfs, dfs, jobs, extras, dmeta)

    if scan_ok and dfs.is_network(dst_root):
        fix_dates(args, sfs, dfs, dst_root, jobs, dmeta, is_dir, simulate)

    if simulate:
        return _report_only(args, flt, sfs, dfs, dst_root, jobs, expected_dirs,
                            dirpaths, dmeta, orphans, extras, renames, is_dir, src_meta)

    if orphans and scan_ok:
        n = apply_orphans(orphans, dfs)
        if n:
            log(f"Limpieza: {n} restos huerfanos eliminados")

    # Movidos/renombrados (--mirror): se mueven en el destino en vez de
    # volver a copiarlos.
    moved_rels = set()
    for src_rel, path, rel in renames:
        target = dfs.join(dst_root, rel_to_fs(dfs, src_rel))
        try:
            st = through_cuts(lambda: dfs.stat(path), "moviendo en el destino")
            through_cuts(lambda: dfs.makedirs(dfs.dirname(target)), "moviendo en el destino")
            rename_sure(dfs, path, target, st.st_size, st.st_mtime_ns, threading.Event(),
                        "moviendo en el destino")
            dmeta.pop(_rel_key(dfs, rel), None)
            dmeta[_rel_key(dfs, src_rel)] = (st.st_size, st.st_mtime_ns)
            # su huella de bloques le acompana: la comprobacion del contenido
            # (abajo) lee solo el origen
            if not args.no_manifest:
                try:
                    dfs.replace(manifest_path(dfs, dst_root, rel),
                                manifest_path(dfs, dst_root, src_rel))
                except OSError:
                    pass
            moved_rels.add(src_rel)
            log(f"  movido en el destino (en vez de copiarlo otra vez): {rel} -> {src_rel}")
        except OSError as e:
            log(f"  aviso: no se pudo mover {rel} ({e}); se copiara")
            extras.append((path, rel))

    # --mirror: un archivo donde el origen tiene una carpeta (o al reves) se
    # retira ANTES de copiar; si no, la copia fallaria siempre y el espejo
    # nunca se aplicaria
    if args.mirror and scan_ok and extras:
        rk = (lambda r: _rel_key(dfs, r))
        sep = "/" if getattr(dfs, "remote", False) else os.sep
        exp_dirs = {rk(d) for d in expected_dirs}
        job_keys = {rk(j.rel) for j in jobs}
        dir_keys = {rk(r) for _p, r in dirpaths}
        as_dirs = {k for k in dir_keys if k in job_keys}
        early = [(p, r) for p, r in extras if rk(r) in exp_dirs
                 or any(rk(r).startswith(k + sep) for k in as_dirs)]
        if early:
            early_dirs = [(p, r) for p, r in dirpaths
                          if any(rk(r) == k or rk(r).startswith(k + sep) for k in as_dirs)]
            log(f"  {len(early)} elementos del destino cambiaron de archivo a carpeta (o "
                f"al reves) en el origen: se retiran primero")
            try:
                apply_mirror(dst_root, early, early_dirs, expected_dirs, flt,
                             args.mirror_delete_delay, dfs=dfs)
            except OSError as e:
                log(f"  ERROR: {e}")
            gone = {r for _p, r in early}
            extras = [(p, r) for p, r in extras if r not in gone]
            gone_d = {r for _p, r in early_dirs}
            dirpaths = [(p, r) for p, r in dirpaths if r not in gone_d]
            for r in gone:
                dmeta.pop(rk(r), None)

    # Carpetas que ya existen en el destino (del escaneo, o creadas aqui): no
    # se vuelven a crear archivo a archivo (en red, un viaje cada vez)
    known_dirs = {dfs.key(p) for p, _r in dirpaths}
    if scan_ok:
        known_dirs.add(dfs.key(dst_root))
    # Crear todas las carpetas del origen, incluidas las vacias (--no-empty-dirs).
    folder_failed = 0
    if not args.no_empty_dirs:
        have = {_rel_key(dfs, r) for _p, r in dirpaths}
        for rel_dir in expected_dirs:
            if _rel_key(dfs, rel_dir) in have:
                continue
            try:
                retry_io(lambda rd=rel_dir: makedirs_dest(
                             dfs, dfs.join(dst_root, rel_to_fs(dfs, rd)), dst_root),
                         threading.Event(), f"creando carpeta {rel_dir}")
                known_dirs.add(dfs.key(dfs.join(dst_root, rel_to_fs(dfs, rel_dir))))
            except OSError as e:
                log(f"  ERROR: no se pudo crear la carpeta {rel_dir}: {e}")
                folder_failed += 1
                failed_list.append((rel_dir + "/", "carpeta"))

    ask_mode = {"v": "ask"}   # --ask: "ask"=preguntar, "replace"/"skip" fijados
    fz_warn = {"once": False}  # --fs-freeze: aviso una sola vez
    totals = {"written": 0, "reused": 0}
    tlock = threading.Lock()
    guard = _dest_dir_guard(dfs, dst_root)
    snap_mode = args.snapshot if not getattr(sfs, "remote", False) else "never"
    if snap_mode == "always" and PLATFORM == "linux":
        log("aviso: en Linux los archivos en uso se leen directamente; "
            "--snapshot always no hace nada (usa --fs-freeze para congelar)")
        snap_mode = "never"

    # bloques a la vez entre TODOS los archivos grandes en marcha (al solapar
    # el final de uno con el principio del siguiente nunca hay mas de --threads)
    big_gate = threading.Semaphore(args.threads)
    counted = {}        # {rel: bytes de su parcial ya sumados al TOTAL}

    def do_job(job, on_tail=None):
        """Copia un archivo. Devuelve 'copied', 'skipped', 'failed' o 'stopped'.
        on_tail: se avisa cuando a este archivo solo le quedan sus ultimos
        bloques en marcha (o ha terminado). Un archivo grande se ve en la
        linea de estado desde que empieza (y en que fase va)."""
        if STOP.is_set():
            return "stopped"
        ftick = (Ticker(label=job.rel, weight=job.size or 0)
                 if (job.size or 0) > bs else None)
        try:
            if ftick:
                ftick("preparando...")
            return _do_job(job, on_tail, ftick)
        finally:
            if ftick:
                ftick.end()

    def _do_job(job, on_tail, ftick):
        def phase(msg):
            if ftick:
                ftick(msg)
        rel, dst = job.rel, job.dst
        # un archivo movido en el destino se comprueba bloque a bloque (con
        # su huella: se lee solo el origen) antes de darlo por bueno
        moved = rel in moved_rels
        use_delta = (bool(args.delta) or moved) and (job.size or 0) > bs
        pcount = {"n": counted.get(rel, 0)}
        known_new = False            # el escaneo vio que no existe en el destino
        # huellas de bloques solo con --sync/--delta (o para comprobar un
        # archivo movido): sin ellas, una copia normal no las calcula y borra
        # las que describian la version anterior
        keep_manifest = not args.no_manifest and (bool(args.delta) or moved)
        drop_manifest = not keep_manifest

        def lost():
            # fallo o parada: lo que faltaba de este archivo ya no se hara
            PROGRESS.adjust(-max(0, (job.size or 0) - pcount["n"]))
            PROGRESS.file_done()

        def present():
            # ya estaba al dia (o el usuario no quiso sustituirlo): hecho
            PROGRESS.add(max(0, (job.size or 0) - pcount["n"]), present=True)
            PROGRESS.file_done()
        try:
            if not src_meta(job):
                raise FileNotFoundError(errno.ENOENT, "el origen ya no esta")
            st = FStat(job.size, job.mtime)
            if moved and not use_delta:
                dst_exists = True
                if same_sha256(job.src, dst, job.size or 0, args, rel, sfs=sfs, dfs=dfs):
                    present()
                    return "skipped"
                drop_manifest = True
            elif moved:
                dst_exists = True
                # ya coincide en tamano, fecha y primer y ultimo MB; si
                # tambien coinciden trozos de todo el archivo, esta bien (como
                # cualquier archivo al dia). Releerlo entero del destino solo
                # con --verify-existing-sha256.
                phase("comprobando en su nuevo sitio (por muestras)")
                if (not args.verify_existing_sha256
                        and same_by_samples(job.src, dst, job.size or 0, sfs, dfs)):
                    log(f"  {rel}: comprobado en su nuevo sitio (no se copia)",
                        console=show_each)
                    present()
                    return "skipped"
            elif is_dir and scan_ok:
                # El escaneo ya dijo que hay en el destino: sin consultas.
                dm = dmeta.get(_rel_key(dfs, rel))
                dst_exists = dm is not None
                known_new = not dst_exists
                if dst_exists and up_to_date(job.src, st, dst, args, rel, sfs, dfs,
                                             dmeta=dm):
                    present()
                    return "skipped"
                if (dst_exists and args.verify_existing_sha256
                        and meta_up_to_date(args, job.size, job.mtime, dm[0], dm[1])):
                    # mismo tamano y fecha pero OTRO contenido: su huella de
                    # bloques no describe lo que hay (no se puede fiar de ella)
                    drop_manifest = True
            else:
                if up_to_date(job.src, st, dst, args, rel, sfs, dfs):
                    present()
                    return "skipped"
                dst_exists = dfs.exists(dst) if args.ask else False
            if args.ask and dst_exists:
                if ask_mode["v"] == "skip":
                    log(f"  omitido por el usuario: {rel}")
                    present()
                    return "skipped"
                if ask_mode["v"] == "ask":
                    ans = ask_replace(rel)
                    if ans == "no":
                        log(f"  omitido por el usuario: {rel}")
                        present()
                        return "skipped"
                    if ans == "skip":
                        ask_mode["v"] = "skip"
                        log(f"  omitido por el usuario (no se sustituiran mas): {rel}")
                        present()
                        return "skipped"
                    if ans == "always":
                        ask_mode["v"] = "replace"
            guard(dst)
            # la carpeta ANTES del bloqueo por archivo (que vive en ella)
            parent = dfs.dirname(dst)
            if dfs.key(parent) not in known_dirs:
                retry_io(lambda: makedirs_dest(dfs, parent, dst_root),
                         threading.Event(), f"creando carpeta de {rel}")
                known_dirs.add(dfs.key(parent))
        except Interrupted:
            lost()
            return "stopped"
        except (SourceGone, SourceChanged) as e:
            why = ("origen desaparecido" if isinstance(e, SourceGone)
                   else "origen cambio durante la comprobacion")
            failed_list.append((rel, why))
            log(f"  ERROR: {rel}: {why}")
            lost()
            return "failed"
        except (OSError, RuntimeError) as e:
            failed_list.append((rel, str(e)))
            log(f"  ERROR: {rel}: {e}")
            lost()
            return "failed"
        except Exception as e:              # nada imprevisto para toda la copia
            failed_list.append((rel, f"{type(e).__name__}: {e}"))
            log(f"  ERROR: {rel}: {type(e).__name__}: {e}")
            lost()
            return "failed"
        # Bloqueo POR ARCHIVO: dos ejecuciones nunca escriben el mismo archivo.
        # Si el destino se escaneo, las copias que se solapan ya se vieron al
        # empezar (bloqueos de carpetas superiores e inferiores) y no hace
        # falta: en red eran unos 8 viajes de ida y vuelta por archivo.
        lock_path = dst + PART_LOCK if file_locks else None
        # el escaneo ya dice si hay parcial o diario de este archivo (solo
        # vale para el primer intento: un reintento puede haber dejado algo)
        fresh0 = is_dir and scan_ok and not any(
            _rel_key(dfs, rel + sfx) in dmeta for sfx in (PART, STATE) + LEGACY)
        if (fresh0 and not lock_path and not moved and job.size is not None
                and job.mtime is not None and job.size <= bs
                and not args.fs_freeze and snap_mode != "always"
                and _native_small_ok(sfs, dfs, args)):
            # Archivo pequeno con el escaneo claro: directo por el camino
            # corto, con el tamano y la fecha del escaneo (sin otra consulta
            # del origen). Si algo falla o el origen cambio desde el escaneo,
            # el camino normal lo repite y trata el error como siempre.
            t_file = time.time()
            try:
                if _native_small(job.src, dst,
                                 known_new and not getattr(args, "update", False),
                                 job.size, job.mtime, sfs, dfs):
                    # una huella de cuando era grande ya no lo describe
                    manifest_drop_of(dfs, dst_root, rel)
                    PROGRESS.add(job.size)
                    pcount["n"] += job.size
                    res = {"written": job.size, "reused": 0}
                    with tlock:
                        totals["written"] += job.size
                    PROGRESS.file_done()
                    _file_done_line(rel, job.size, res, time.time() - t_file,
                                    console=show_each)
                    return "copied"
            except Interrupted:
                lost()
                return "stopped"
            except (OSError, SourceChanged, SourceGone):
                pass
        if lock_path:
            phase("preparando: bloqueo del archivo")
            try:
                retry_io(lambda: acquire_file_lock(lock_path, rel,
                                                   force=args.force_unlock, fs=dfs),
                         threading.Event(), f"bloqueo de {rel}")
            except (RuntimeError, OSError) as e:
                log(f"  ERROR {rel}: {e}")
                failed_list.append((rel, str(e)))
                lost()
                return "failed"
        status = "failed"
        fz = None
        try:
            if args.fs_freeze:
                fz = fs_freeze_begin(job.src, fz_warn)
            manifest = manifest_path(dfs, dst_root, rel) if keep_manifest else None
            if drop_manifest:
                # una huella vieja no puede quedar describiendo otro contenido
                if manifest:
                    manifest_drop(dfs, manifest)
                else:
                    manifest_drop_of(dfs, dst_root, rel)
            read_path = job.src
            if snap_mode == "always":
                read_path = snapshot_path(job.src, fallback=True)

            fresh = {"v": fresh0}

            def go():
                PROGRESS.add(-pcount["n"], present=True)
                pcount["n"] = 0
                first, fresh["v"] = fresh["v"], False
                return copy_file(read_path, dst, rel, args, sfs, dfs, manifest,
                                 use_delta, pcount,
                                 gate=big_gate if (job.size or 0) > bs else None,
                                 on_tail=on_tail, tick=ftick, fresh=first,
                                 new=first and known_new)
            t_file = time.time()
            try:
                res = retry_io(go, threading.Event(), f"copiando {rel}")
            except OSError as e:
                if not (snap_mode == "auto" and PLATFORM == "windows"
                        and is_locked_error(e, job.src)):
                    raise
                log(f"  {rel}: en uso por otro programa; se copia desde una "
                    f"instantanea VSS")
                read_path = snapshot_path(job.src)
                res = retry_io(go, threading.Event(), f"copiando {rel}")
            with tlock:
                totals["written"] += res.get("written", 0)
                totals["reused"] += res.get("reused", 0)
            PROGRESS.file_done()
            _file_done_line(rel, job.size or 0, res, time.time() - t_file,
                            console=show_each or (job.size or 0) > bs)
            status = "copied"
            return "copied"
        except Interrupted:
            status = "stopped"
            return "stopped"
        except SourceGone:
            log(f"  ERROR {rel}: el origen ha desaparecido"
                + ("; se conserva el parcial (base de --delta)" if use_delta
                   else "; se descartan los restos"))
            remove_leftovers(dst, dfs, keep_part=use_delta)
            failed_list.append((rel, "origen desaparecido"))
            return "failed"
        except SourceChanged:
            log(f"  ERROR {rel}: el origen cambio durante la copia"
                + ("; se conserva el parcial (base de --delta)" if use_delta
                   else "; se descartan los restos"))
            remove_leftovers(dst, dfs, keep_part=use_delta)
            failed_list.append((rel, "origen cambio durante la copia"))
            return "failed"
        except RuntimeError as e:
            log(f"  ERROR {rel}: {e}")
            try:
                if dfs.exists(dst + PART):
                    log(f"  (se conserva {rel}{PART} para poder reanudar)")
            except OSError:
                pass
            failed_list.append((rel, str(e)))
            return "failed"
        except MemoryError:
            log(f"  ERROR {rel}: sin memoria; baja --threads o --block-mb")
            failed_list.append((rel, "sin memoria"))
            return "failed"
        except OSError as e:
            if is_transient_io_error(e):
                log(f"  ERROR {rel}: red/E/S no recuperado: {e}; se conserva el parcial")
                failed_list.append((rel, f"red/E/S no recuperado: {e}"))
            else:
                hint = ""
                if is_locked_error(e, job.src):
                    hint = (" (archivo en uso por otro programa: ejecuta como "
                            "administrador para copiarlo con una instantanea VSS)")
                elif isinstance(e, PermissionError):
                    hint = " (permisos)"
                log(f"  ERROR {rel}: {e}{hint}")
                failed_list.append((rel, f"permanente: {e}"))
            return "failed"
        except Exception as e:              # nada imprevisto para toda la copia
            log(f"  ERROR {rel}: {type(e).__name__}: {e}")
            failed_list.append((rel, f"{type(e).__name__}: {e}"))
            return "failed"
        finally:
            if lock_path:
                _release_file_lock(lock_path, dfs)
            if fz:
                fs_freeze_end(fz)
            if status == "failed":
                lost()

    # ---- que hay que copiar (con lo que ya se sabe; sin tocar el destino):
    # asi el contador global conoce el total desde el principio.
    pre_skipped = pre_bytes = 0
    if is_dir and scan_ok and not args.verify_existing_sha256 and not args.ask:
        pending = []
        for j in jobs:
            dm = dmeta.get(_rel_key(dfs, j.rel))
            if (dm is not None and j.size is not None and j.mtime is not None
                    and j.rel not in moved_rels
                    and meta_up_to_date(args, j.size, j.mtime, *dm) is True):
                pre_skipped += 1
                pre_bytes += j.size or 0
            else:
                pending.append(j)
        jobs = pending
    n_todo = len(jobs)
    todo_bytes = sum(j.size or 0 for j in jobs)
    # el TOTAL es todo el origen: lo que ya esta al dia cuenta como hecho
    PROGRESS.start(todo_bytes + pre_bytes, n_todo + pre_skipped,
                   present_bytes=pre_bytes, present_files=pre_skipped)
    if pre_skipped:
        log(f"Ya al dia en el destino: {_n(pre_skipped, 'archivo', 'archivos')} "
            f"({human(pre_bytes)}); por copiar: {n_todo} ({human(todo_bytes)})")
    # una linea por archivo copiado en la consola si son pocos; con muchos,
    # solo los grandes (el --log los anota todos)
    show_each = n_todo <= 500

    # ---- plan automatico por tamano
    small = [j for j in jobs if (j.size or 0) <= bs]
    big = [j for j in jobs if (j.size or 0) > bs]
    if jobs:
        section("Copia")
    if len(jobs) > 1:
        log(f"Plan: {_n(len(small), 'archivo pequeno', 'archivos pequenos')} "
            f"({human(sum(j.size or 0 for j in small))}), {args.file_threads} a la vez; "
            f"{_n(len(big), 'grande', 'grandes')} "
            f"({human(sum(j.size or 0 for j in big))}), por bloques con "
            f"{args.threads} hilos; las dos cosas a la vez")
    # Que hay ya en el destino de cada archivo grande: lo anotado en su diario
    # cuenta en el TOTAL desde ahora (no cuando le llegue el turno), y si hay
    # uno que no vale tal cual se dice por que
    for j in (big if is_dir and scan_ok else ()):
        if j.size is None or j.mtime is None:
            continue
        if _rel_key(dfs, j.rel + STATE) in dmeta:
            def noted(j=j):
                b = journal_bs(j.dst, bs, dfs)
                return b, *state_load(j.dst, j.size, j.mtime, b, (j.size + b - 1) // b, fs=dfs)
            try:
                jbs, done, why = through_cuts(noted, "leyendo un diario")
            except OSError as e:
                log(f"  {j.rel}: hay una copia a medias y su diario no se lee ahora ({e})")
                continue
            if done is None:
                log(f"  {j.rel}: hay una copia a medias que no se puede seguir ({why})",
                    console=show_each)
            else:
                n = counted[j.rel] = sum(min(jbs, j.size - i * jbs) for i in done)
                PROGRESS.add(n, present=True)
                log(f"  {j.rel}: a medias, {human(n)} de {human(j.size)} ya copiados",
                    console=show_each)
        elif _rel_key(dfs, j.rel) in dmeta and j.rel not in moved_rels:
            size, mtime = dmeta[_rel_key(dfs, j.rel)]
            if size is not None and mtime is not None:
                log(f"  {j.rel}: ya hay uno distinto en el destino ({human(size)}, "
                    f"{_fmt_time(mtime)}; origen: {human(j.size)}, {_fmt_time(j.mtime)})",
                    console=show_each)
    if big and not simulate and (args.delta or args.verify_final):
        blake3_hint()               # (solo entonces se calculan huellas)
    def run_big(js):
        """Archivos grandes uno detras de otro, pero SOLAPADOS: cuando al
        actual solo le quedan sus ultimos bloques en marcha, el siguiente
        prepara su diario, su bloqueo y su carpeta y va ocupando los hilos
        que se quedan libres (big_gate: nunca mas de --threads bloques entre
        los dos). Asi la velocidad no cae al pasar de un archivo al
        siguiente. Como mucho dos archivos grandes a la vez."""
        out, errs, ths = {}, [], []
        slots = threading.Semaphore(2)
        prev = None
        for k, j in enumerate(js):
            while prev is not None and not prev.wait(0.2):
                if STOP.is_set():
                    break
            got = False
            while not STOP.is_set():
                if slots.acquire(timeout=0.2):
                    got = True
                    break
            if not got:
                break
            tail = threading.Event()

            def one(j=j, k=k, tail=tail):
                try:
                    out[k] = do_job(j, tail.set)
                except BaseException as e:      # se propaga al terminar
                    errs.append(e)
                finally:
                    tail.set()
                    slots.release()
            t = threading.Thread(target=one, name=f"grande-{k}", daemon=True)
            t.start()
            ths.append(t)
            prev = tail
        for t in ths:
            t.join()
        if errs:
            raise errs[0]
        return [out[k] for k in sorted(out)]

    sequential = args.file_threads <= 1 or len(jobs) <= 1
    statuses = []
    if sequential:
        for j in jobs:
            statuses.append(do_job(j))
            if STOP.is_set():
                break
    else:
        calls = ([(run_big, big)] if big else []) + [(do_job, j) for j in small]
        for r in run_all(calls, args.file_threads + (1 if big else 0)):
            statuses.extend(r if isinstance(r, list) else [r])
    if STOP.is_set():
        raise KeyboardInterrupt

    copied = statuses.count("copied")
    skipped = statuses.count("skipped") + pre_skipped
    failed = folder_failed + statuses.count("failed")

    if args.mirror:
        section("Espejo")
    if args.mirror and failed == 0:
        # Verificacion final del acceso al origen antes de cualquier operacion destructiva.
        try:
            src_ok = through_cuts(lambda: is_there(sfs, src_root, True), "mirando el origen")
        except OSError:
            src_ok = None
        if not src_ok:
            log("No se aplica mirror: el origen ya no esta accesible.")
            failed += 1
        elif not scan_ok:
            log("No se aplica mirror: no se pudo escanear el destino.")
            failed += 1
        else:
            log("Aplicando espejo: archivando sobrantes y eliminando carpetas vacias...")
            try:
                nf, nd, ne = apply_mirror(dst_root, extras, dirpaths, expected_dirs,
                                          flt, args.mirror_delete_delay, dfs=dfs)
                log(f"Espejo: {nf} archivos a cuarentena/eliminados; "
                    f"{nd} carpetas vacias eliminadas"
                    + (f"; {ne} no se pudieron retirar" if ne else ""))
                failed += ne
            except OSError as e:
                log(f"  ERROR durante el espejo (se detiene sin terminar): {e}")
                failed += 1
    elif args.mirror:
        log("No se aplica la limpieza mirror porque hubo errores; vuelve a ejecutar "
            "cuando se resuelvan.")
    if is_dir and scan_ok and not simulate and not STOP.is_set():
        n = prune_manifests(dfs, dst_root, list(dmeta) + [j.rel for j in jobs])
        if n:
            log(f"  {n} huellas de bloques de archivos que ya no estan en el destino, borradas")
    if walk_errors:
        # carpetas del origen que no se pudieron leer (su copia en el destino
        # no se toco): cuentan como error
        failed += len(walk_errors)
        failed_list.extend(walk_errors)

    UI.finish()
    log_finish(copied, skipped, failed, t_start, totals, failed_list)
    if args.mirror and args.mirror_delete_delay > 0 and extras:
        log(f"Los archivos retirados se conservan en: "
            f"{dfs.display(mirror_trash_root(dst_root, dfs))}")
    return EXIT_FAILED if failed else EXIT_OK


def _release_file_lock(path, fs):
    """Borra el bloqueo por archivo solo si sigue siendo NUESTRO."""
    if _lock_ours(_lock_read(fs, path)):
        remove_quiet(path, fs)


def plan_moves(sfs, dfs, jobs, extras, dmeta):
    """--mirror: archivos que se han movido o renombrado en el origen. Si un
    archivo que falta en el destino coincide en tamano, fecha y huella
    (primer y ultimo MB) con un sobrante, se MUEVE en el destino en vez de
    copiarlo otra vez y mandar el viejo a la cuarentena.
    Devuelve (movimientos [(rel_nuevo, ruta_vieja, rel_viejo)], sobrantes_restantes)."""
    by_meta = {}
    for path, rel in extras:
        m = dmeta.get(_rel_key(dfs, rel))
        if m and m[0] and m[0] >= 1024 * 1024 and m[1] is not None:
            by_meta.setdefault(m[0], []).append((path, rel, m[1]))
    if not by_meta:
        return [], extras
    moves, used = [], set()
    for j in jobs:
        if _rel_key(dfs, j.rel) in dmeta or j.size not in by_meta or j.mtime is None:
            continue
        for path, rel, mt in by_meta[j.size]:
            if rel in used or not mtimes_equal(j.mtime, mt):
                continue
            try:
                if not through_cuts(lambda: file_fingerprints(j.src, j.size, sfs)
                                    == file_fingerprints(path, j.size, dfs),
                                    "comparando un archivo movido"):
                    continue
            except OSError:
                continue
            moves.append((j.rel, path, rel))
            used.add(rel)
            break
    return moves, [(p, r) for p, r in extras if r not in used]


def move_partials(sfs, dfs, dst_root, jobs, partials, dmeta):
    """Copias A MEDIAS de archivos que se han movido o renombrado en el
    origen (otra carpeta, otro nombre): si el diario de un parcial que se ha
    quedado en el sitio viejo describe exactamente un archivo del origen que
    no esta en el destino (tamano, fecha y huella del primer y ultimo MB), el
    parcial y su diario se MUEVEN con el y la copia sigue donde iba, en vez
    de empezar de cero y tirar lo copiado.
    Devuelve las claves (dfs.key) de lo movido, y de lo que un error no ha
    dejado mirar o mover, para no tratarlo despues como resto ni sobrante."""
    keep = set()

    def keep_it(old):
        keep.update(dfs.key(old + x) for x in (PART, STATE, PART_LOCK))
    by_meta = {}
    for spath, rel_base in partials:
        try:
            hdr = _read_json_head(dfs, spath)
        except OSError:
            keep_it(spath[:-len(STATE)])
            continue
        if (not isinstance(hdr, dict) or hdr.get("v") != STATE_VERSION
                or not hdr.get("head") or not hdr.get("tail")):
            continue
        by_meta.setdefault((hdr.get("size"), hdr.get("mtime_ns")), []).append(
            (spath[:-len(STATE)], rel_base, (hdr["head"], hdr["tail"])))
    for j in jobs if by_meta else ():
        cands = by_meta.get((j.size, j.mtime))
        if not cands or _rel_key(dfs, j.rel) in dmeta \
                or _rel_key(dfs, j.rel + PART) in dmeta:
            continue
        try:
            fp = through_cuts(lambda: file_fingerprints(j.src, j.size, sfs),
                              "leyendo huella del origen")
        except OSError:
            for old, _rel, _fp in cands:
                keep_it(old)
            continue
        for cand in list(cands):
            old, rel_old, cfp = cand
            # otra copia trabajando en ese parcial (si no hay bloqueo, nadie)
            if cfp != fp or _other_copy(dfs, old + PART_LOCK):
                continue
            target = dfs.join(dst_root, rel_to_fs(dfs, j.rel))
            try:
                through_cuts(lambda: dfs.makedirs(dfs.dirname(target)),
                             "moviendo la copia a medias")
                if through_cuts(lambda: is_there(dfs, target + PART)
                                or is_there(dfs, target + STATE),
                                "moviendo la copia a medias"):
                    break
                for x in (PART, STATE):
                    st = through_cuts(lambda: dfs.stat(old + x),
                                      "moviendo la copia a medias")
                    rename_sure(dfs, old + x, target + x, st.st_size, st.st_mtime_ns,
                                threading.Event(), "moviendo la copia a medias")
            except OSError as e:
                log(f"  aviso: no se pudo mover la copia a medias de {rel_old} ({e})")
                keep_it(old)
                continue
            remove_quiet(old + PART_LOCK, dfs)
            # su base de --delta (huellas del destino anterior) va con ella
            try:
                dfs.replace(manifest_path(dfs, dst_root, rel_old),
                            manifest_path(dfs, dst_root, j.rel))
            except OSError:
                pass
            keep_it(old)
            for x in (PART, STATE):      # ahora estan en el sitio nuevo
                dmeta[_rel_key(dfs, j.rel + x)] = (None, None)
            cands.remove(cand)
            log(f"  copia a medias movida con su archivo (sigue donde iba): "
                f"{rel_old} -> {j.rel}")
            break
    return keep


def same_by_samples(src, dst, size, sfs, dfs, pieces=64, piece=64 * 1024, ends=0):
    """Compara trozos repartidos por TODO el archivo (64 de 64 KB = 4 MB por
    lado) y, si se pide, los primeros y ultimos 'ends' bytes. Para un archivo
    que ya coincide en lo demas: confirma que el centro tambien es el mismo
    sin releer el archivo entero del destino (en una VPN lenta eso cuesta lo
    mismo que copiarlo otra vez). Un error de lectura cuenta como
    "distinto"."""
    if size <= pieces * piece:
        offs = [(off, piece) for off in range(0, size, piece)]
    else:
        step = (size - piece) / (pieces - 1)
        offs = [(int(k * step), piece) for k in range(pieces)]
        if ends:
            offs[:0] = (0, ends), (max(0, size - ends), ends)
    def compare():
        with sfs.open(src, "rb") as a, dfs.open(dst, "rb") as b:
            for off, n in offs:
                if STOP.is_set():
                    raise Interrupted()
                n = min(n, size - off)
                a.seek(off)
                b.seek(off)
                if read_exact(a, n) != read_exact(b, n):
                    return False
        return True
    try:
        return through_cuts(compare, "comparando por muestras")
    except (OSError, RemoteError):
        return False


def fix_dates(args, sfs, dfs, dst_root, jobs, dmeta, is_dir, simulate):
    """Archivos ya terminados a los que el servidor cambio la fecha: tras un
    corte de red puede seguir con la conexion rota abierta y, al cerrarla (a
    las 2 h y pico), ponerles la de ese momento. Sin esto se copiarian enteros
    otra vez. La fecha se corrige solo si:
    - lo termino CopyResume desde ESTE origen (su huella de bloques dice el
      mismo tamano y fecha);
    - la del destino es de poco despues de guardar esa huella (REDATE_SEC);
    - coinciden el primer y ultimo MB y al menos un trozo de cada GB.
    Si no, se repasa como siempre (los de menos de REDATE_MIN tambien: cuesta
    poco). Pone la fecha buena tambien en dmeta."""
    for j in jobs:
        if STOP.is_set():
            return
        if j.size is None or j.mtime is None or j.size < REDATE_MIN:
            continue
        key = _rel_key(dfs, j.rel)
        mpath = manifest_path(dfs, dst_root, j.rel)
        try:
            if is_dir:
                dm = dmeta.get(key, (None, None))
            else:
                st = dfs.stat(j.dst)
                dm = st.st_size, st.st_mtime_ns
            if (dm[0] != j.size or dm[1] is None
                    or meta_up_to_date(args, j.size, j.mtime, *dm) is not False
                    or dfs.basename(mpath) not in _manifest_names(dfs, dfs.dirname(mpath))):
                continue
            head, saved = through_cuts(lambda: (manifest_head(dfs, mpath), dfs.stat(mpath)),
                                       "leyendo las huellas")
            late = (dm[1] - saved.st_mtime_ns) / 1e9
            if (head.get("size") != j.size or not mtimes_equal(head.get("mtime_ns"), j.mtime)
                    or not -60 <= late <= REDATE_SEC):
                continue
            log(f"  {j.rel}: ya estaba copiado y el servidor le cambio la fecha despues "
                f"(pasa tras un corte de red); comprobando su contenido...")
            if not same_by_samples(j.src, j.dst, j.size, sfs, dfs,
                                   pieces=max(64, j.size >> 30), ends=1024 * 1024):
                log(f"  {j.rel}: no coincide con el origen; se repasa")
                continue
            if not simulate:
                through_cuts(lambda: dfs.utime(j.dst, j.mtime, j.mtime), "poniendo la fecha")
            dmeta[key] = j.size, j.mtime
            log(f"  {j.rel}: contenido comprobado por muestras; fecha corregida, no se copia")
        except Interrupted:
            return
        except (OSError, RemoteError, ValueError, TypeError):
            continue


def _report_only(args, flt, sfs, dfs, dst_root, jobs, expected_dirs, dirpaths,
                 dmeta, orphans, extras, renames, is_dir, src_meta):
    """--dry-run / --compare-only: informar sin escribir nada."""
    if args.compare_only and not args.dry_run:
        log("Modo comparacion: solo se informa, no se copia.")
    total = pend = 0
    for j in jobs:
        if not src_meta(j):
            continue
        dm = dmeta.get(_rel_key(dfs, j.rel)) if is_dir else None
        ok = up_to_date(j.src, FStat(j.size, j.mtime), j.dst, args, j.rel, sfs, dfs,
                        dmeta=dm)
        log(f"{'ya al dia ' if ok else 'COPIAR    '} {human(j.size):>10}  {j.rel}")
        if not ok:
            total += j.size
            pend += 1
    for _path, rel in orphans:
        log(f"BORRAR RESTO  {rel}")
    for new, _path, old in renames:
        log(f"MOVER         {old} -> {new}")
    if not args.no_empty_dirs:
        have = {_rel_key(dfs, r) for _p, r in dirpaths}
        for rel_dir in expected_dirs:
            if _rel_key(dfs, rel_dir) not in have:
                log(f"CREAR CARPETA  {rel_dir}")
    log(f"\n{pend} archivos por copiar ({human(total)}) de {len(jobs)}.")
    if args.mirror and dfs.isdir(dst_root):
        nf, nd, _ne = apply_mirror(dst_root, extras, dirpaths, expected_dirs, flt,
                                   args.mirror_delete_delay, dry_run=True, dfs=dfs)
        log(f"Espejo: {nf} archivos sobrantes y {nd} carpetas vacias sobrantes")
        if args.mirror_delete_delay > 0:
            purge_expired_trash(dst_root, args.mirror_delete_delay, dry_run=True, dfs=dfs)
    return EXIT_OK


def fs_freeze_begin(src, warned):
    """Linux: congela el sistema de ficheros del origen durante la copia
    (fsfreeze) para una imagen consistente. Devuelve el montaje o None.
    Un hilo vigilante lo descongela si algo se queda colgado (max. 6 h por
    archivo), para no dejar el sistema congelado."""
    if not shutil.which("fsfreeze"):
        if not warned["once"]:
            warned["once"] = True
            log("  aviso: fsfreeze no esta instalado; se copia sin congelar")
        return None
    mp = _mount_of(src)
    if not mp or mp == "/":
        if not warned["once"]:
            warned["once"] = True
            log("  aviso: el origen esta en / (no se congela el sistema); sin congelar")
        return None
    try:
        subprocess.run(["fsfreeze", "-f", mp], check=True,
                       capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        if not warned["once"]:
            warned["once"] = True
            log(f"  aviso: no se pudo congelar {mp} ({e}); se copia sin congelar")
        return None
    t = threading.Timer(6 * 3600, fs_freeze_end, args=(mp,))
    t.daemon = True
    t.start()
    _FROZEN[mp] = t
    atexit.register(fs_freeze_end, mp)
    return mp


_FROZEN = {}


def fs_freeze_end(mp):
    if mp:
        t = _FROZEN.pop(mp, None)
        if t is not None:
            t.cancel()
        try:
            subprocess.run(["fsfreeze", "-u", mp], check=False,
                           capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass


if __name__ == "__main__":
    main()
