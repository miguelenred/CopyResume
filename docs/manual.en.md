# CopyResume 1.0 manual — how it works, honestly

🇪🇸 [Versión en español](manual.es.md)

This manual explains **what each mechanism actually does**, **when it pays
off** and **when it does not**. No gloss.

---

## 1. What CopyResume is

A single Python file (3.9 or later) for Windows, Linux and macOS that does
two things:

1. **Copy and synchronise** files and folders (with mirror mode),
   **resumably**: if the power goes out, the VPN drops or the process is
   killed, run the same command again and it continues where it stopped.
2. **Versioned backups** (`--backup`): block-level incremental versions with
   deduplication, compression, recovery parity and a browser to view and
   extract any version (see section 9).

Source and destination can be local folders, UNC paths (`\\server\share`),
mapped drives or network mounts, or `smb://`, `sftp://`, `scp://`, `ftp://`,
`ftps://`, `ftpes://`, `webdav://`, `webdavs://` URLs (see
[protocols.en.md](protocols.en.md)).

## 2. Automatic plan: the script decides how to copy

Before copying, CopyResume looks at **the size of every file** and the kind
of destination and picks the fastest way:

| Files | How they are copied |
|---|---|
| **Small** (fit in one block, `--block-mb`) | Many at once (`--file-threads`), no journal: per-file latency is what costs |
| **Large** | One after another, each with **several blocks in parallel** (`--threads`), journal and block-level resume |

**Both queues run at the same time**: while a huge file advances block by
block, small files keep flowing. There is no stall between two big files:
when the first one only has its last blocks in flight, the next one is
already prepared (journal, lock, folder) and takes the threads as they free
up, never going over `--threads` blocks at once.

**Few round trips to the destination** (over a VPN each one costs): every
thread keeps its files open while the copy lasts, the journal is written in
groups, the source is checked every few seconds (and always at the end) and,
on Windows, data is written **without the system cache**:
always on UNC paths and mapped drives, and for big files on local
disks. Through the cache, Windows flushes it in small pieces one after
another (over a VPN each piece waits for its round trip) and on local
disks data is first copied to memory and then again to disk. `--buffered-io`
uses the cache again (for reading and writing); if the source or the
destination cannot go without it, it switches by itself.

**Big files are written in order with several requests in flight at once**
(2 MB each, up to 8), also to a UNC path. On Linux and
macOS, between local disks, blocks are also read and written in order (1 GB on
WSL1: from 7.2 s down to 4.8 s); to a CIFS/NFS mount, several at once. One at
a time, the disk or the network sits idle between requests; and if a block jumps
ahead of what is already written, NTFS (this computer's or the server's)
first fills the gap with zeros and that part is written twice. To a UNC
path, writing in order took 1 GB from 10.8 s down to 9.0 s.

**They are also read without the cache**, from a local disk or a UNC path:
in order, with several 4 MB reads in flight at once. Through the cache,
Windows reads ahead in small pieces and a 1 GB file does not stay in memory
(measured on this machine: from a local disk, 30-40 MB/s with the cache and
300-365 MB/s without it; from a UNC path, 1 GB in 11.5 s with it and 7.4 s
without it).

**Small files on Windows: the system's own copy.** Between system folders
(local disk, UNC path or mapped drive) every small file is copied with
`CopyFileEx`, Windows' own copy function: it opens the
destination **only once** (create, write and set the date), while the
engine opened it three times, and over a network every open is a round trip.
Afterwards it is checked like in the engine: the destination has the right
size and the source did not change meanwhile. With or without the cache,
depending on where from and where to:

| Small file | Cache |
|---|---|
| From a local disk, under 256 KB | With it (without it every copy waits for the disk: with 1000 files of 128 KB to 1 MB, 13.7 s without it and 4.7 s with it) |
| From a local disk, 256 KB to 1 MB | Whichever is going faster: both are tried at the start, the better one is kept and now and then the other is tried, in case that changes (after 8 copies and, each time it loses again, after twice as many, up to 64). With a quiet disk the cache usually wins; when other programs write a lot at the same time, without it is almost twice as fast |
| From a local disk, 1 MB or more | Without it (through the cache, a file not in memory is read in small pieces one after another) |
| To a network path | Without it, always (nothing stays in this machine's memory) |
| From a network path | With it (it reads ahead; without it, it was slower) |

It is not used with `--verify-*` or `--bwlimit` (they need to see the data),
nor with `smb://`, `sftp://`, FTP or WebDAV (they are not system paths).

On **Linux and macOS** the same short path uses just the system calls it
needs: open both, read, write, close, look at the source again and set the
date. (Not measured on macOS.)

**Windows.** Measured on this machine (Windows 11 in a virtual machine with 2
cores and a virtual NVMe disk, no other programs working), with the source
out of the cache and until the data is on disk, alternating the order of the
tools: median of 7 or 9 runs. CopyResume, with `python cr.py`. "Dragging" is
the Windows desktop copy (`IFileOperation`, like dragging the folder) and
"Console" the advanced copy command that comes with Windows:

| Copy | CopyResume | Dragging | Console, no cache | Console | Console, 8 threads |
|---|---|---|---|---|---|
| 1 file of 1 GB, local disk | 5.7 s | 6.6 s | 5.6 s | 6.4 s | 7.0 s |
| 1000 files of 5 KB to 1 MB and 6 of 100 MB (1.1 GB), local disk | 9.2 s | 17.2 s | 16.3 s | 13.2 s | 9.7 s |
| 5000 files of 1-16 KB, local disk | 6.3 s | 18.0 s | 12.1 s | 10.2 s | 7.7 s |
| 1500 files of 64 KB to a UNC path | 4.5 s | 11.7 s | 12.8 s | 12.6 s | 6.4 s |
| 150 files of 1 MB from a UNC path | 1.66 s | 3.44 s | 2.34 s | 2.15 s | 1.44 s |
| 1 file of 1 GB to a UNC path | 5.5 s | 6.0 s | 6.2 s | 5.7 s | 5.6 s |
| 1 file of 1 GB from a UNC path | 5.3 s | 5.9 s | 5.3 s | 5.7 s | 6.1 s |

CopyResume is always ahead of dragging the folder. With a single big file and
a quiet machine the disk decides and all of them end up very close. The
console with 8 threads beats it slightly in two cases: 150 files of 1 MB from a UNC path (a few
tenths, partly the time Python takes to start) and the mix, where it came out
behind here but, repeating both 44 times, was faster in 27. On this machine,
differences under 15 % change from one batch to the next.

**Linux.** Same method, on WSL1 on this same machine (not a real Linux
kernel: times will differ elsewhere):

| Copy on the same disk | Runs | CopyResume | Usual sync tool | `cp -a` |
|---|---|---|---|---|
| 1 file of 1 GB | 21 | 4.3 s | 4.7 s | 3.9 s |
| 1000 files of 5 KB to 1 MB and 6 of 100 MB (1.1 GB) | 7 | 7.1 s | 10.9 s | 8.8 s |
| 5000 files of 1-16 KB | 11 | 6.4 s | 8.3 s | 7.1 s |

With 1 GB, CopyResume was faster than the sync tool in 17 of the 21 runs, and
`cp -a` faster than CopyResume in 12. Time is counted until the data is on
disk: `cp` and the sync tool return earlier (2.0 and 3.1 s with that file), with
part of the data still in memory; CopyResume forces it to disk before calling
a big file done.

With another program writing non-stop to the same disk, the 1006-file mix
(median of 3): CopyResume 21.0 s; always using the cache for files of 256 KB
to 1 MB, as before, 36.1 s; the console without cache, 34.1 s; the console
with 8 threads, 44.8 s.

The UNC path was a share on the same machine (`\\localhost`), with no
latency; over a VPN every open saved on a small file is one more round trip
not waited for. And with `smb://` every thread opens its own connection (see
below), while the Windows client sends
everything over a single one.

Thread counts adapt if you do not set them:

| Destination or source | `--threads` | `--file-threads` |
|---|---|---|
| Local | 2 on Windows, 4 on Linux and macOS | 4 |
| UNC path or mapped drive (Windows) | 2 | 8 |
| CIFS/NFS/SSHFS mount (Linux, macOS) | 4 | 8 |
| `smb://`, `sftp://` | 8 | 8 |
| Network destination taking 10 ms or more to answer (VPN) | (same) | 16 |

On Windows (local disk or UNC path) every block is read and written without
the cache, in order and with several requests in flight (see above): with 2
threads one reads while the other writes, and more threads are not faster.
Measured with 1 GB (median of 5, machine busy with other programs): on a
local disk, 2 threads 6.5 s and 4 threads 8.0 s, with almost the same CPU
(0.9 and 0.8 s); to and from a UNC path, the difference between 2 and 4
changed sign from one batch to the next. On `smb://` and `sftp://` every thread has
its own connection and latency is what matters, so more threads help. A
`Plan: ...` line at start shows the decision.

**A UNC path goes over one single connection; `smb://`, over one per
thread.** Windows sends everything for a UNC path (all threads, and whatever
you drag too) through **one single connection** to the server, so `--threads`
changes nothing: that connection is the limit. With `smb://` every thread
opens its own and they add up, but it uses more CPU. Which one is faster
depends on the network.

So, on Windows with `smbprotocol` installed, **with a UNC path both
clients are tried for a few seconds and the faster one is used**: on the
destination by writing a temporary file inside `.copyresume` (deleted), on
the source by reading part of a big file. Each one is measured the way it
copies: the Windows client without the cache, one block after another and
with several requests in flight at once. It looks like this (measured on
this machine, with a UNC path to itself):

```text
Destino: comparando la velocidad del cliente SMB de Windows y de smb:// (unos 8 s)...
  destino: cliente de Windows 109.0 MB/s, smb:// 80.7 MB/s -> se usa el cliente de Windows (para fijarlo: --dst-smb-client windows|python)
```

The winner **is remembered for 15 minutes**, per server, share, user and
distance (local network or VPN), in case you repeat the same command right
away: the test is not repeated (about 8 s and, over a VPN, about 40 MB
written for nothing). After that it is measured again, because the network
changes. If the Windows client won, it does not even connect through
`smb://`. It is kept in `%LOCALAPPDATA%\CopyResume\cliente-smb.json`. To
never measure, set the client with `--dst-smb-client windows|python`.

`smb://` logs in as the Windows session user (or the one from `--user` /
`--dst-user`). Passwords Windows saves for network shares cannot be read by
any program: if the server does not accept the session user, the Windows
client is kept and a warning says so; for `smb://` to log in and compete,
`--dst-user USER --ask-password` (or the password in
`COPYRESUME_DST_PASSWORD`). It can be fixed, for both sides or for one:

| Option | What it does |
|---|---|
| `--smb-client auto` | Default: tries both and uses the faster |
| `--smb-client windows` | Always the Windows client (an `smb://` URL is used as `\\server\share`, with Windows credentials) |
| `--smb-client python` | Always Python `smb://` (a `\\server\share` path too) |
| `--src-smb-client ...` / `--dst-smb-client ...` | The same for the source only / the destination only |

For example, source on the local network through Windows and destination
over a VPN with `smb://`: `--src-smb-client windows --dst-smb-client python`.

To measure which thread count is best on your network:
`python tests/medir_velocidad.py SOURCE DEST --hilos 4,8`.

The destination is also **scanned only once**: each folder listing already
carries every file's size and date, so deciding what is "up to date" does
not cost a round trip per file (over a network that is what dominates a
folder sync). On a system network share (UNC path, network drive or
mount), walking the source and the destination lists **8 folders at once**,
the ones that come next: each listing is at least one round trip, and this
way they are waited for together instead of one after another (measured on
this computer with 25 folders over `\\localhost`: walking the source went
from 33-41 ms to 19-26 ms).

And copying a **new** small file costs the fewest round trips: on `smb://`,
5 (create, write, close, date and rename; the rename goes in a single
request, the library made four); on SFTP, 5 (it is written in the same open
that creates it); on WebDAV, 3, and on FTP, 5 (no question about a partial
the scan already knows does not exist). On FTP and WebDAV **several files go
at once**, each with its own connection (`--file-threads`; 4 by default, 8 if
one side takes 10 ms or more; if the server accepts fewer connections, the
ones it accepts are used).

## 3. How block copying works (the core)

For **each large file**:

1. Data is written straight into `<name>.cpypart` (next to the final
   destination). **No loose chunks and no need for double the space.**
2. The file is divided into blocks (`--block-mb`, 16 MB) and several blocks
   are copied **in parallel**. With `smb://` and `sftp://` every thread uses
   **its own connection**: several TCP streams over the same VPN perform much
   better than one.
3. Written blocks are forced to disk **every 5 to 30 s** (or every 256
   blocks) and only then appended to the **journal** `<name>.cpypart.state`
   with their **CRC32**; if it is cut before, those blocks are copied again.
   Every 5 s when forcing is cheap (a copy over a VPN); every 30 s in a fast
   copy: measured on a local disk, forcing every 128 MB left the copy at a
   third. At the end of every file it is always forced, before the file
   counts as copied. With `smb://` and `sftp://` the server is asked too, so a
   NAS that loses power does not leave lost blocks recorded as copied.
   If the journal is cut by a power loss it is trimmed to the last good line;
   if a line is damaged, that block is copied again. Changing `--block-mb`
   does not affect a half-copied file: it goes on with its own blocks.
4. On resume **nothing is re-read in full**: the last blocks are verified,
   with their hash or, if the copy does not compute them, by comparing them
   with the same bytes of the source (`--verify-tail`: 4, or 2 on network
   destinations; `0` = none; `--verify-all` = all).
5. When done, the `.cpypart` is **renamed** to the final name (atomic) with
   the source date. The final file is never left half-written.

A **new small** file (it fits in one block and there is none with that name
in the destination) is written straight under its own name, with no
`.cpypart` and no rename, as Windows' own copy does: renaming cost more
than writing it (measured on this machine, with the antivirus on, 2.5-5 ms
per file; over a network, one more round trip). If the copy fails or you stop
it, that file is deleted; if the program dies abruptly, it is left with
another size or with today's date (not the source's) and the next run copies
it again. **Replacing a file that already exists always goes through
`.cpypart` and a rename**: the old one is never left half-written. With
`--update` it is not written under its own name either (a half-written one
with today's date would look newer than the source).

Without the cache (Windows, local disk or UNC path) blocks are hashed in
parallel but **written in order**: if one jumps ahead of what is already written, NTFS
first fills the gap with zeros and that part is written twice. Measured with
Windows' own disk write counter, 1 GB written out of order was 1.45 GB written
to the disk; in order, 1.09 GB, the same as dragging the file. Blocks are also **read
in order** and without the cache (section 2). Each block is read into a reused buffer and written from that same
buffer, with no intermediate copies in memory.

### Block hashes: BLAKE3 (optional, faster)

With `--sync` or `--delta` every block carries a **hash** (8 bytes): with them
`--delta` knows which blocks changed without re-reading the destination, and
on resume they prove the last journaled blocks really are in the destination.
`--verify-final` computes them too, to check the destination without
re-reading the source. A plain copy does not compute them, because nothing
would use them: on resume, the last journaled blocks are compared with the
same bytes of the source. The default hash is **blake2b**, which ships with
Python. If you install the **BLAKE3** library, CopyResume uses it
automatically, with nothing to switch on:

```text
python -m pip install blake3
```

Install it with the **same** Python that runs the script. The first line of
every run says which one is in use: `Huellas: BLAKE3` or `Huellas: BLAKE2B`.
Without it, a copy with `--sync` or `--delta` and big files reminds you once
(the message is in Spanish, like all of the program's output):

```text
Consejo: con BLAKE3 las copias con huellas gastan menos de la mitad de CPU (se detecta sola): python -m pip install blake3
```

and `python CopyResume.py --version` says it too, for example
`CopyResume 1.0.0 (huellas de bloque: BLAKE3)`.

**Is it worth it?** blake2b computes about 250-700 MB/s per core depending
on the CPU. On a fast disk (NVMe, several GB/s) that is what holds back a
local copy with hashes. BLAKE3 uses the CPU's vector instructions and is
several times faster. Measured on this machine: 1276 MB/s against 279 MB/s
per core, and copying 1 GB on the same disk with `--sync` the CPU time
(median of 5) went from 2.3 s to 0.72 s (a plain copy, which does not
compute them, 0.39 s). Over a network (VPN, NAS) it makes no difference: the
network is the limit.

**Mixing is safe.** Every journal and every hash file records which algorithm
made it, and hashes from different algorithms are never compared:
- If you resume, on a machine without BLAKE3, a copy started with it, it goes
  on where it was: the blocks that are checked are compared with the source.
- Hashes saved for `--delta` are ignored, and blocks are compared by
  re-reading the destination.
- The first/last MB fingerprints (used to tell whether the source changed)
  are always blake2b.

### Integrity on resume

It resumes only if the source is still **the same file**: same size, same
date and the same **fingerprint of its first and last MB**. If anything
changed, that file starts from zero.

### "Already up to date" comparison

Equal size and date. The date tolerance follows the **real precision** of
each filesystem (2 s on FAT, 1 s on ext3/HFS+/SFTP, 10 ms on exFAT,
microseconds on NTFS/ext4/APFS/SMB): a same-size rewrite 1.9 s later no
longer passes as "up to date" on NTFS. `--size-only` ignores dates;
`--update` does not touch newer destinations; `--verify-existing-sha256`
really compares the content.

### Retries, outages and locks

- Network drops: **while the server does not answer it waits without limit**
  and the copy goes on by itself when it is back; no option is needed. If the
  server answers but a file keeps failing, that file is left after 30 retries
  or 30 minutes and the next one is processed. On local and USB disks, also 30
  retries or 30 minutes. With SMB and SFTP the connection **reconnects by
  itself**. A brief SOURCE outage (a
  network folder vanishing for a few seconds) is retried too: a file is only
  considered "gone" when its folder is visible and it is not there.
- With a **VPN that drops or restarts** and the destination on a UNC path or
  mapped drive, the open file stops being valid (Windows reports `Bad file
  descriptor`) or the share "is no longer available": that is retried too,
  and the copy carries on by itself when the connection is back (it says so:
  `la conexion ha vuelto`). When one thread gets it back, the others go on at
  once.
- To **give up sooner**: `--max-retry-min 60` (minutes) or `--max-retries 50`
  (attempts) also apply while the server is down. `0` = no limit.
- **A network error never counts as an answer.** If a drop prevents knowing
  whether a file is there, whether it is the same or how far it got, it waits
  and asks again: nothing is copied again "just in case". If something was
  still left undone because of a drop, the whole copy is **gone over by
  itself** when the network is back.
- **What is repeated after a drop**: the blocks in flight (one per thread, 16
  MB each) and what was written since the last journal note (about 5 s of
  copying on a slow network; up to 30 s on a fast one). With Ctrl+C, only the
  blocks in flight. FTP goes on from the last byte saved. On WebDAV an upload
  resumes only if the server supports it; if not, that file is sent whole.
- **An outage does not spoil file dates.** After an outage the server may keep
  the broken connection open for hours and, when it closes it, give the files
  it had open the date of that moment (the next run would see them as changed
  and copy them whole). On `smb://`, CopyResume closes the lost connections on
  the server before setting the date. And if it changed anyway, with `--sync`
  it recognises it by itself at the start: if it finished the file from that
  same source, the date changed within the next 3 hours, and the beginning,
  the end and at least one piece of every GB match, it fixes the date and does
  not copy the file again. Only on network destinations and with files of
  256 MB or more (the rest are gone over again: it costs little).
- The console shows the first retries and then one in five (a several-minute
  outage does not fill the screen); the `--log` records them all.
- **Destination lock** (`.copyresume.lock`, also on SMB/SFTP, so it protects
  against other machines). If another copy works in a folder that
  **contains** the destination, or in a folder **inside** it, it is seen at
  the start and nothing is copied (both would write the same files). So no
  lock per file is needed, which over a network cost about 8 round trips per
  file; it is only used (`.cpypart.lock`) when copying a single file. A lock
  from a dead process on this machine is recovered automatically, even if
  another program reused its process number after a reboot. From another
  machine: `--force-unlock`.
- **Ctrl+C** stops within a second or two even with several files in flight
  (also during the retries of a dead network). Everything copied is kept: a
  block that was half done is simply copied again on resume. A **second
  Ctrl+C** exits at once. Exit code 130.
- A **source folder that cannot be read** (no permission) does not stop the
  copy: it is reported, its copy in the destination is left alone (mirror
  too) and the run ends with exit code 1. System folders nobody can read
  (`System Volume Information`, `$RECYCLE.BIN`, `lost+found`) are skipped
  without an error.
- On `smb://` an operation that hangs (server not answering) is cut off and
  retried; on `sftp://` `--timeout` applies.

## 4. `--delta` and `--sync`: only what changed

With `--delta` (or `--sync`, which enables it), if the file already exists at
the destination **only the differing blocks are rewritten**. It works with
**every protocol**:

- **Local, UNC, SMB, SFTP**: the old file becomes the base (instant rename)
  and blocks are compared one by one.
- **Block fingerprints**: with `--sync` or `--delta`, after copying a large
  file its block fingerprints are stored in `DEST/.copyresume/`. The next
  sync knows which blocks changed **by reading only the source**, without
  re-reading the destination over the network. Before trusting them, it
  checks the destination is still that file by reading its first and last
  MB (with fingerprints from earlier versions, two whole blocks). A file's
  fingerprints are deleted when the file leaves the destination (`--mirror`,
  or deleted by hand), and the folder goes too when it is left empty.
  `--no-manifest` does not create them. A copy without `--sync` or `--delta`
  does not compute them and deletes those of the earlier version of the
  file it replaces. So if the first copy is made without `--sync`, the first
  sync of a file that changed compares with the destination (next point).
- **Adaptive delta**: without fingerprints, each block is compared with the
  destination looking at 64 KB first (if they already differ the rest is not
  read); and if almost every compared block differs, it stops reading the
  destination and just writes.
- **Compare only when it pays**: without fingerprints, comparing an equal
  block costs reading it all from the destination, and a different one,
  reading it and also writing it. Reading and writing the destination are
  timed; if reading is not at least 30 % faster (over a VPN it usually costs
  the same), comparing stops and blocks are just written, and it says so.
  Fingerprints are saved at the end: next time no comparing is needed.
- **FTP**: rewrites blocks with `REST`+`STOR`; if the server truncates the
  file, upload continues from there (everything before is already right).
- **WebDAV**: with partial updates (`PATCH` with `X-Update-Range` or
  `PUT` with `Content-Range`); if the server lacks them, full upload.

**Delta safety**: while working, the old file lives in the `.cpypart`. That
partial is **never deleted** (not when the source changes or disappears, not
by leftover cleanup): it is reused on the next run. Delta is not used if the
destination is a symlink or has hard links (it would change other copies);
the file is then copied in full without touching the original.

**When it does NOT pay off**: if almost the whole file changes, or if data
is inserted in the middle (shifts every block): a normal copy is better.

## 5. Files in use: automatic snapshot

By default (`--snapshot auto`) a file **locked by another program** on
Windows (an open mailbox file, a running virtual machine disk, a database)
is copied from a **VSS snapshot** of the volume, created once per run and
deleted at the end (leftovers from a run that died are deleted by the next
one). It needs **running as administrator**; otherwise the warning says so
and the rest is copied.

- `--snapshot always`: the whole source from the snapshot (a consistent
  point-in-time image). On macOS it uses an APFS snapshot (`tmutil` +
  `mount_apfs`, with sudo); if the system does not allow it, it warns once
  and copies directly.
- `--snapshot never` / `--no-snapshot`: disabled.
- On Linux files in use are read without trouble; for a consistent image of a
  filesystem there is `--fs-freeze` (root).

## 6. Mirror mode (`--mirror`)

Makes DEST identical to SOURCE: creates folders (empty ones too) and moves
extras to a **quarantine** `DEST/.mirror-trash/<date>/` for
`--mirror-delete-delay` days (7). Safety rules:

- If the copy had errors, it is **not applied**.
- **Detects moved or renamed files** (local, UNC, SMB and SFTP
  destinations): if a new file matches an extra one in size, date and
  fingerprint, it is **moved inside the destination** instead of being copied
  again (ideal for reorganising folders with big data). Then 64 pieces spread
  over the whole file are compared: there is no need to re-read it all from
  the destination, which on a slow VPN would cost as much as copying it again.
  If any piece differs, it is fixed block by block. With
  `--verify-existing-sha256` it is checked in full.
- A **half-copied** file moved to another folder (or renamed) in the source
  takes its partial and journal to the new place and **carries on where it
  was** (with or without `--mirror`): what was copied is not thrown away.
- If you move **the destination copy as it is** (with its `.cpypart` files,
  journals and the `.copyresume` folder) the same way as the source, or the
  whole destination to another path, it also carries on where it was.
- If something changes from **file to folder (or back)** in the source, the
  old item goes to quarantine before copying.
- Does not follow links or Windows junctions, does not touch excluded
  folders, source link paths that are not copied, or the `--log` file.
- On case-insensitive systems (macOS, exFAT, SMB shares) a case-only change
  is not treated as an extra.
- Purging only deletes quarantines created by CopyResume, never user
  folders; `--mirror-delete-delay 0` does not purge earlier quarantines.
- Works with local, UNC, SMB, SFTP, FTP and WebDAV destinations. On
  FTP/WebDAV moved files are uploaded again and extra folders are left
  (empty).

## 7. Filters

`--include` / `--exclude` / `--filter-file`, case-insensitive:

- Wildcards (`*.tmp`, `~$*`) match the **name** at any level; with `/` they
  match the **path** (`docs/drafts`). In a path, `*` and `?` do not cross
  folders (`docs/*.log` does not include `docs/2024/a.log`); `**` does
  (`docs/**/*.log` includes `docs/a.log` and `docs/2024/a.log`).
- `/x` = root only; `x/` = folders only; `./x` = `x`.
- Brackets also work as literal text (`Photos [2019]`).
- `--include` of a **folder** includes everything inside.
- `re:<regex>`: regular expression on the path (folders end with `/`).
- `--filter-file` accepts trailing comments with a space before and after
  `#` (`exclude tmp/  # note`), so `Notes #1.txt` is not cut. A `re:` line is
  never touched.
- Patterns that match nothing are **reported** (a mistyped pattern would
  protect nothing from the mirror).

## 8. Progress, timing and log

The console has **two status lines** rewritten in place (they never fill
the screen): the total and the file being copied.

```text
TOTAL  37.5% 1.4 TB de 3.7 TB | 21 de 64 archivos | 5.1 MB/s | lleva 3d 02h 10m | quedan ~5d 04h 00m
  copias/maquina.img: 38.8% de 16.1 GB, quedan 33m
```

- The **TOTAL is the whole source**: whatever was already up to date in the
  destination (and the blocks copied in an earlier run) counts as done from
  the start, so on resume the percentage carries on and reaches 100 %. So do
  those of half-copied files whose turn has not come yet.
- At the start, one line for every big file that already has something in the
  destination: `a medias, 12.0 GB de 50.0 GB ya copiados` (half copied), or
  `ya hay uno distinto en el destino` (a different one is there), with the
  size and date of both.
- Speed and **remaining time** come from what is being copied now (average
  of the last minute); the first seconds show `(calculando)`.
- Times over 24 hours are shown in **days** (`3d 02h 10m`).
- The output is split **into phases** (`Preparacion`, `Copia`, `Espejo`,
  `Resultado`: preparation, copy, mirror, result) and, on a console, **in
  colour** with a progress bar: red, errors; yellow, warnings and drops; green,
  what is done; grey, technical detail. Set the `NO_COLOR` environment variable
  to turn colour off.
- With no network the second line says `SIN CONEXION desde hace 1m 35s: la
  copia sigue sola cuando vuelva` (no connection for 1m 35s; the copy carries
  on by itself when it is back).
- The second line tells **which file** is being copied and **what it is
  doing** from the very start: `preparando: leyendo su diario en el destino`
  (reading its journal), `verificando 16 bloques ya copiados` (checking
  copied blocks), `comparando con el destino` (comparing), `38.8% de 16.1 GB`,
  `terminando...`. If several run at once, the biggest and how many more; only
  then is its speed shown (with just one it is the total's).
- In a narrow console the lines are shortened, keeping what matters. In a
  console without control sequences everything goes on one line.
- With `--sync` on a file already in the destination and without block
  fingerprints, it is first compared with what is there and the line says so
  (`comparando con el destino`): on a slow network each block takes a while to
  read before it counts; it is not stuck.

Above that line comes **one line per finished file**
(`copiado: docs/a.pdf (2.1 MB)`), warnings and errors, never interleaved
progress lines. With many files (more than 500 to copy) the console shows
only the big ones; the `--log` records them all.

`--lines` (or redirected output): the status lines are printed every 30 s
as `[progreso] ...`.

**`--log FILE`** keeps a record meant to be read or **sent by email**: a
header with date, machine and the command used (passwords shown as `***`),
one timestamped line for each thing that happens (copied, warnings, errors),
the final summary and a footer with the **result** (CORRECTO, CON ERRORES,
INTERRUMPIDO...) and the duration. It never contains progress lines. It is
appended to: every run is its own block.

At the end: total time, data written, average speed and, with delta, data
reused.

**Which side is slow, the source or the destination?** At start it shows
how long each side takes to answer one request (a NAS on the local network,
~1 ms; one across a VPN, tens of ms). On a UNC path or `smb://` it is
measured by opening a connection to the server while the source is being
walked, so it does not delay the copy. At the end, how much time the threads
spent waiting on each side and which one limits the copy:

```text
Respuesta (una consulta): origen <1 ms, destino 34 ms
...
El limite es el DESTINO (tiempo esperando a cada lado: origen 8 %, ~210 MB/s; destino 92 %, ~18 MB/s)
```

The MB/s are what each side would give if it were the only limit. It tells
where to improve: if the destination over a VPN limits, try `smb://` and
more `--threads`; if the source limits, the same on the source.

## 9. Versioned backups (`--backup`)

```text
python CopyResume.py SOURCE REPOSITORY --backup [--keep 30]
python CopyResume.py REPOSITORY --list
python CopyResume.py REPOSITORY --show [--at BACKUP] [--path folder]
python CopyResume.py REPOSITORY --browse
python CopyResume.py REPOSITORY DEST --restore [--at BACKUP] [--path ...]
python CopyResume.py REPOSITORY --prune --keep 7 --keep-weekly 4 --keep-monthly 12
python CopyResume.py REPOSITORY --check [--verify-sha256] [--repair] [--repair-from FOLDER]
```

The repository can live in a local folder, UNC, `smb://`, `sftp://`,
`ftp://` or `webdav://`, and the source can be remote too.

### How it stores data (minimal space, maximum speed)

- **Block level with global deduplication**: each file is split into blocks
  (`--chunk-kb`, 1024 when the repository is created) and every block is
  stored **only once** in the whole repository (identified by its SHA-256). A
  200 GB virtual disk that changes 30 MB takes about 30 MB more per backup; a
  duplicated or renamed file, nothing.
- **Incremental**: files with the same size and date as in the previous
  backup **are not even read**.
- **Fast compression**: zlib level 1, only for blocks where it saves space
  (tested on a sample: video, photos or zip files do not waste CPU).
- **Packs**: blocks are grouped in ~32 MB files in each file's order (writing
  and restoring are sequential) instead of millions of loose files.
- **Folders** and block lists are deduplicated too: an unchanged folder takes
  no space in the next backup.
- Hashing and compression run in parallel on several cores; uploads in
  parallel.
- **Resumable**: if interrupted, what was stored is reused on the next run.

### Every version is complete

It is not a chain of diffs: each backup points to all its blocks. If a block
gets damaged, only the files containing **exactly** that block are
affected; later backups that no longer use it are not.

### Corruption resilience

1. **Per-pack parity** (`--parity`, 1 parity block per 16, ~6 % space): one
   damaged block per group is **rebuilt on the fly**. Changing `--parity` on
   an existing repository is saved in its configuration (for new packs).
2. **Double copy** of folder trees, block lists, snapshot records and the
   configuration, in different packs.
3. **Self-describing packs**: each pack carries its index at the end;
   `--check --repair` rebuilds the indexes even if they are lost.
4. `--check --repair` rewrites repaired blocks in good condition;
   `--repair-from FOLDER` rescues identical blocks from another folder (for
   example the current source).
5. **Salvage restore**: if a block is unrecoverable the file is not lost:
   everything else is extracted, the gap is zero-filled and it is saved as
   `name.DANADO` with a report `name.DANADO.txt` of the affected bytes.
6. `--backup --verify-sha256` re-reads what was just stored before recording
   the backup; `--check --verify-sha256` re-reads the whole repository.

A file (or folder) that cannot be read during the backup (for example in use
without administrator rights) keeps its previous version and the backup is
marked **INCOMPLETE** (exit 1). A file deleted from the source while the
backup runs is simply not in it.

`--check --verify-sha256` re-reads **every pack in full** once: it checks every
location of every block (copies too), each pack's index, its parity and both
copies of every snapshot record and of the configuration. `--check --repair`
rebuilds whatever is missing or damaged.

When restoring, a name that could write **outside DEST** (`..`, absolute
paths, `C:`...) is not extracted: a tampered repository cannot touch anything
outside the destination folder.

### View and extract

- `--list`: table of all backups (number, id, date, files, size, new data).
- `--show`: **image** of a backup as a tree: only what existed at that
  moment, with marks against the previous one (`+` new, `*` changed). Items
  deleted from the source **no longer appear** in later backups (not in
  `--show`, `--browse` or restores); they remain in earlier backups while
  those are kept (`--at`). `--path` and `--depth` narrow it.
- `--at`: number from the list (`1` the oldest, `-1` the latest, `-2` the one
  before), full id, or date `YYYY-MM-DD[ HH:MM]` (the latest up to then). A
  number is always the list number.
- `--restore`: rebuilds all or part (`--path`, repeatable) into DEST. Files
  already identical are not rewritten (it can be repeated and resumed); with
  `--verify-existing-sha256` their content is checked too. DEST is locked
  while extracting and cannot be the repository nor be inside it (a name
  that could leave DEST is never extracted).
- `--browse`: interactive browser. Pick a backup, walk its folders as they
  were, mark (`m 3,5`), list marks (`l`) and extract (`x DEST`).

### Retention

`--keep N` (the last N) and `--keep-daily/--keep-weekly/--keep-monthly N`
(the last one of each day/week/month). Retention applies to the backups of
**each source separately** (several sources can share one repository: the
deduplication is shared). The latest backup of each source is never deleted,
nor is the one just made. With `--keep*` on every `--backup` pruning is
**automatic** and only affects that source (or run it alone with `--prune`).

Pruning **recompacts** the repository:

- packs with no block in use any more are deleted entirely;
- packs less than 60 % in use are **rewritten** with only what is still live
  (with new parity) and the old one is deleted;
- packs more than 60 % in use are left as they are: rewriting them would
  cost more reading and writing than it saves.

Real example: 6 backups of 30 MB with 5 MB different in each take 62 MB;
pruning to 1 backup leaves 36 MB (the 30 live MB plus parity).

If any part of the repository cannot be read, pruning deletes nothing (run
`--check --repair` first).

## 10. Exit codes

| Code | Meaning |
|---|---|
| 0 | all good |
| 1 | some file had errors (or incomplete backup, or repository damage) |
| 2 | wrong usage or destination locked by another copy |
| 130 | interrupted with Ctrl+C |

## 11. Honest limitations

- FTP/WebDAV remotes: no real exclusive lock on the server (do not run two
  copies at once towards the same FTP/WebDAV destination).
- SFTP stores dates in seconds: a same-size file modified within the same
  second is not detected.
- Permissions, owners and extended attributes are not copied.
- The backup repository is not encrypted: protect it like the source itself.
- Every run takes a few tenths of a second to start (measured copying an
  empty folder: 0.28 s with `python CopyResume.py`, 0.13 s with
  `python cr.py`, which does not recompile the script; the Windows copy
  command, 0.02 s). With many files it does not show; to copy a single small
  file, the Windows one finishes first.
- Small files are not forced to disk one by one (Windows' own copy does
  not do it either: it would cost much more). If the power goes out during a copy
  to a local disk, one of the last files copied may keep its size and date
  but be empty inside; repeat that copy with `--verify-existing-sha256`,
  which compares the contents. Large files are forced (section 3), and on
  network paths all of them are written without this machine's cache.
