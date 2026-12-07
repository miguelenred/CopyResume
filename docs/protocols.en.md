# Protocols, credentials and libraries

🇪🇸 [Versión en español](protocols.es.md)

## Summary: what each protocol needs

| Protocol | Bundled with Python? | Engine | Resume | `--delta` |
|---|---|---|---|---|
| Local, UNC, mapped drive or network mount | ✅ | Parallel blocks + journal | Per block | ✅ |
| **SMB2/3** (`smb://`, `smb2://`, `smb3://`) | ❌ **`smbprotocol`** | Parallel blocks, one connection per thread | Per block | ✅ |
| **SFTP** (`sftp://`) / **SCP** (`scp://`, over SFTP) | ❌ **`paramiko`** | Parallel blocks, one channel per thread | Per block | ✅ |
| **FTP** (`ftp://`), **FTPS** (`ftps://` implicit, `ftpes://` explicit) | ✅ (`ftplib`) | Stream per file, several at once | Lossless (`REST`/`APPE`) | ✅ (`REST`+`STOR`) |
| **WebDAV** (`webdav://`, `dav://`, `webdavs://`, `davs://`) | ✅ (`http.client`) | Stream per file, several at once | Downloads always; uploads if the server supports partial updates | ✅ (same condition) |

**The script works with no external dependency as long as you do not use a
protocol that needs one.** The library is only imported when that scheme is
used:

```text
python -m pip install smbprotocol    # for smb://
python -m pip install paramiko       # for sftp:// and scp://
```

If it is missing, CopyResume **copies nothing**, exits with an error and
shows that command. Everything else (local, FTP, WebDAV) keeps working.

Every protocol works as **source or destination** (remote to remote too, for
example `smb://` → `sftp://`) and as a **backup repository** (`--backup`).

## 1. URLs

```text
smb://[DOMAIN;]user[:password]@server[:port]/SHARE/path
sftp://user[:password]@server[:port]/path
scp://user[:password]@server/path            # travels over SFTP
ftp://user[:password]@server[:port]/path
ftps://...                                   # implicit TLS (990)
ftpes://...                                  # explicit TLS (AUTH TLS)
webdav://user[:password]@server/path         # http  (also dav://)
webdavs://user[:password]@server/path        # https (also davs://)
```

- Default ports: SMB 445, SFTP 22, FTP 21, FTPS 990, WebDAV 80/443.
- In `smb://` the **first path segment is the share**.
- Special characters in a URL password (`: / @ # ? %`): encode them
  (`p%40ss` = `p@ss`) or, better, use `--password-file`.

## 2. Credentials

The password **never** appears in the output or in `--log` (only
`scheme://server/path (user ...)`). It is looked up in this order:

1. The URL itself (`user:password@`).
2. `--src-user` / `--src-password` / `--src-password-file` (source) and
   `--dst-user` / `--dst-password` / `--dst-password-file` (destination): for
   remote-to-remote with different users.
3. `--user` / `--password` / `--password-file` (both ends).
4. Environment variables `COPYRESUME_SRC_PASSWORD`, `COPYRESUME_DST_PASSWORD`
   or `COPYRESUME_PASSWORD`.
5. Silent keyboard prompt: with `--ask-password`, and always for SMB when
   there is a user and no password on an interactive console.

`--password` is visible in the machine's process list: for scheduled tasks
use `--password-file` (first line of the file) or the variable.

### SMB with its own credentials (even if Windows is not authenticated)

`smb://` opens **its own connection** with the credentials you give it. It
does not use the Windows session, mapped drives or the credential manager,
so:

- it works even if your Windows session is **not authenticated** on that
  share (or the machine is not in the domain);
- it works even if Windows is already connected to that server **as another
  user** (no error 1219 "multiple connections by different users");
- it behaves the same on Windows, Linux and macOS.

```text
python CopyResume.py D:\vm "smb://CORP;ana@nas/backups/vm" --password-file pass.txt
python CopyResume.py D:\vm smb://nas/backups/vm --user "CORP\ana" --ask-password
python CopyResume.py smb://nas/data smb://nas2/data --src-user ana --dst-user backup --ask-password
```

- Domain user: `DOMAIN;user` in the URL, or `DOMAIN\user` / `user@domain`
  in `--user`.
- `--smb-auth negotiate|ntlm|kerberos` (default `negotiate`);
  `--smb-encrypt` requires SMB3 encryption.
- Without a user: Kerberos / integrated login if the system has it.

### SFTP

- Password or SSH keys: `--ssh-key FILE`, the SSH agent or `~/.ssh/id_*`.
- The server key is checked against `~/.ssh/known_hosts`: a new server is
  accepted and recorded; a **different** key is refused (possible
  impersonation).

## 3. How each protocol works

### SMB and SFTP: the same engine as local

- Parallel blocks (`--threads`) and small files at once (`--file-threads`);
  on SMB **each thread has its own connection** and on SFTP its own channel
  (at most 8 per SSH connection, to stay under the server's session limit; more
  connections are opened if needed), with pipelined writes and reads (much
  faster with high latency).
- Names sent by the server are validated: one with `..`, separators or an
  absolute path is ignored (it cannot write outside the destination).
- Block journal and **block-level resume**, `--delta` with fingerprints,
  mirror with move detection and destination lock (which also protects
  against other machines and sees at the start if another copy works in a
  folder that contains the destination or inside it).
- If the connection drops it reconnects and retries by itself.
- "Up to date": size and date (SMB keeps exact dates; SFTP whole seconds).
- Clear errors: wrong password, missing share, no permission, disk full,
  changed SSH key.

### FTP / FTPS / FTPES

| Aspect | Behaviour |
|---|---|
| Concurrency | Several files at once, each with its own connection (`--file-threads`; 4 by default, 8 if one side takes 10 ms or more). If the server accepts fewer connections, the ones it accepts are used |
| Upload | `.cpypart` partial + `REST`/`APPE`. A big file resumes if its record says it is the same source version and the **tail** of what was uploaded matches; a small one (up to `--block-mb`) is uploaded again in full. Versions are never mixed |
| Download | `REST` + `RETR` |
| `--delta` | Rewrites only differing blocks with `REST`+`STOR`; if the server truncates the file, upload continues from there. Each rewritten block is checked by re-reading its end. An interrupted delta is resumed; if the source changed again, or the server lacks `REST`, that file is uploaded whole (nothing is ever appended by mistake) |
| Dates | Kept with `MFMT`; if the server lacks it, an index in `DEST/.copyresume` remembers which source version is there |
| Server | Must support `SIZE` and `NLST`; otherwise it warns and does not copy |
| `--mirror` | Yes, with a quarantine on the server (moved files are uploaded again and extra folders are left empty). If a source folder cannot be listed, it is an error and its copy is not touched |

### WebDAV

| Aspect | Behaviour |
|---|---|
| Concurrency | Several files at once, each with its own connection (`--file-threads`; 4 by default, 8 if one side takes 10 ms or more) |
| Download | `Range` (resumable); if the server ignores it, downloaded again |
| Resumable upload and `--delta` | If the server supports partial updates: `PATCH` with `X-Update-Range` or `PUT` with `Content-Range`. Otherwise each file is uploaded whole |
| Publish | `MOVE` with `Overwrite: T`; if unsupported, `GET`+`PUT` |
| Folders | `MKCOL` on the fly |
| `--mirror` | Yes, with a quarantine on the server |

### All

- `--dry-run`, `--compare-only`, `--ask`, `--size-only`,
  `--verify-sha256` and `--verify-existing-sha256` work with all of them.
  `--update` needs reliable dates at the destination: local, SMB, SFTP or an
  FTP server with `MFMT`.
- A locked file from a local source on Windows is read from a VSS snapshot
  also when the destination is FTP/WebDAV.
- With an FTP/WebDAV destination, DEST is always a folder (created if
  missing).
- Permissions, owners and ACLs are not copied.
- FTP and WebDAV have no real exclusive lock on the server: do not run two
  copies at once towards the same FTP/WebDAV destination.
- `--fs-freeze` and `--require-mount` only make sense with local paths.

## 4. SMB without libraries

If you already mount shares, you can also use the system path:

1. **Windows**: `\\server\share` or a drive (`net use Z: ...`). Uses your
   Windows session credentials.
2. **Linux/macOS**: `mount -t cifs //server/share /mnt/x` (or the desktop) and copy
   to `/mnt/x/...`; `--require-mount` ensures it is mounted.
3. **With its own credentials, mounting nothing**: `smb://` (needs
   `smbprotocol`).

### Names differing only by case

SMB/Windows is case-insensitive: `Photo.jpg` and `photo.jpg` are the same
file. CopyResume **detects such pairs in the source and does not copy** until
you rename them or pass `--ignore-name-collisions` (only if the destination
is case-sensitive, like Linux).

## 5. Included tests

| File | What it tests |
|---|---|
| `test_CopyResume.py` | Local core: blocks, journal, resume, delta, mirror, filters |
| `test_CopyResume_remote.py` | In-process **FTP and WebDAV** mini-servers: uploads, downloads, resume, servers without `SIZE`/`Range`/`MOVE`, 401, the password never shown, and that without `paramiko`/`smbprotocol` nothing is copied |
| `test_CopyResume_sftp.py` | Real **SFTP** server with paramiko: round trip, delta, resume after killing the process, wrong password, changed host key |
| `test_CopyResume_smb.py` | Against a **real SMB server** (variables `CR_SMB_URL`, `CR_SMB_USER`, `CR_SMB_PASSWORD`) |
| `test_CopyResume_audit.py` | Audit regressions: locks, links, mirror, files in use (VSS) |
| `test_CopyResume_backup.py` | Backups on local, FTP, WebDAV, SFTP and SMB; corruption, parity, repair and salvage |
| `test_CopyResume_audit2.py` | Final audit regressions: interrupted deltas, failing listings, names escaping the destination, credentials |
| `test_CopyResume_audit3.py` | External audit regressions: Ctrl+C with the network down, safe restore, delta without fingerprints |

Continuous integration (GitHub Actions) runs them on Windows, Linux and
macOS with Python 3.9, 3.11 and 3.13, plus against a **real SMB server** on
all three systems (on Windows, with a local user different from the session
user) and with real VSS and APFS snapshots. See
[installation.en.md](installation.en.md).
