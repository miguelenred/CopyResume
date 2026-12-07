# Examples and recommendations

🇪🇸 [Versión en español](examples.es.md)

All examples use `python` (on many Linux/macOS systems it is `python3`).
Help for every option: `python CopyResume.py --help`.

**You do not need to tune anything to go fast**: CopyResume looks at each
file's size and the kind of destination and decides by itself (small files
many at once, big ones in parallel blocks, more threads for network
destinations). Performance options are there for special cases.

## 1. Basics

```text
# simple (resumable) copy of a folder
python CopyResume.py D:\data E:\backup\data

# simulate without touching anything (a must before a mirror)
python CopyResume.py D:\data E:\backup\data --dry-run

# mirror: destination becomes identical to source (extras to quarantine,
# moved/renamed files are moved instead of being copied again)
python CopyResume.py D:\data E:\backup\data --mirror

# sync: create destination if missing and copy only differences (enables --delta)
python CopyResume.py D:\data E:\backup\data --sync --mirror

# ask before replacing
python CopyResume.py D:\data E:\backup\data --ask

# only list differences, no copying
python CopyResume.py D:\data E:\backup\data --compare-only
```

If it gets interrupted (network, VPN, power, Ctrl+C), **run the same command
again**: it continues where it was, losing nothing already copied.

## 2. Large files

```text
# virtual machines, databases, videos: only what changed
python CopyResume.py D:\vm \\NAS\vm --sync

# one huge file, checked at the end with SHA-256
python CopyResume.py C:\vm\disk.img \\NAS\vm --verify-sha256

# very flaky VPN: smaller blocks (it waits out the drops by itself)
python CopyResume.py D:\data \\NAS\data --block-mb 4
```

| Option | When |
|---|---|
| `--sync` / `--delta` | The file is already at the destination and changes little: only differing blocks are rewritten. The second time the destination is not even re-read (fingerprints in `DEST/.copyresume`) |
| `--block-mb 4` | A network that drops often: less to redo after each drop (default 16 MB) |
| `--threads 12` | High-latency VPN: more blocks in parallel (default 8 on `smb://`/`sftp://`, 4 on UNC paths) |
| `--verify-sha256` | A multi-GB file deserves the full final check |
| `--max-retry-min 120` | Give up after a 2-hour outage (without it, it waits without limit for the server) |

**When NOT to use `--delta`**: if almost the whole file changes or data is
inserted in the middle (shifts every block). Even then, if it detects that
almost everything differs, it stops comparing and just writes.

## 3. Many small files

```text
python CopyResume.py C:\photos \\NAS\photos --mirror
```

The automatic plan already copies many at once (8 for network destinations)
and the destination is scanned only once. With tens of thousands of files
over a high-latency network you can raise it:

```text
python CopyResume.py C:\photos \\NAS\photos --mirror --file-threads 32
```

## 4. Remotes with their own credentials

```text
# SMB without being authenticated in Windows (needs: python -m pip install smbprotocol)
python CopyResume.py D:\data "smb://CORP;ana@nas/backups/data" --password-file pass.txt
python CopyResume.py D:\data smb://nas/backups/data --user "CORP\ana" --ask-password

# SFTP with an SSH key (needs: python -m pip install paramiko)
python CopyResume.py D:\data sftp://ana@server/backups/data --ssh-key C:\Users\ana\.ssh\id_ed25519 --sync

# download from SMB to local, resumable per block
python CopyResume.py smb://nas/backups/vm D:\restored --user ana --ask-password

# remote to remote with different users
python CopyResume.py smb://nas/data sftp://backup@remote/data --src-user ana --src-password-file a.txt --dst-password-file b.txt

# FTP and WebDAV (no libraries)
python CopyResume.py D:\data ftpes://backup@ftp.example.com/data --password-file pass.txt --sync
python CopyResume.py D:\photos davs://ana@cloud.example.com/remote.php/dav/files/ana/photos --ask-password

# scheduled task without the password in the command
set COPYRESUME_PASSWORD=...        (or export on Linux/macOS)
python CopyResume.py D:\data smb://backup@nas/data --sync --lines --log C:\logs\copy.log
```

Details and credential lookup order in [protocols.en.md](protocols.en.md).

## 5. Versioned backups

```text
# daily backup: keep the last 30 and one per month for the last year
python CopyResume.py D:\data \\NAS\history --backup --keep 30 --keep-monthly 12

# to a remote repository too
python CopyResume.py D:\data smb://nas/history --backup --user ana --password-file pass.txt

# see which backups exist
python CopyResume.py \\NAS\history --list

# see how everything looked on a date (+ new, * changed; deleted items are gone)
python CopyResume.py \\NAS\history --show --at 2026-11-30
python CopyResume.py \\NAS\history --show --at -2 --path docs --depth 2

# extract a folder or a file from the second-to-last backup
python CopyResume.py \\NAS\history D:\recovered --restore --at -2 --path docs/contract.pdf

# extract everything from backup 5
python CopyResume.py \\NAS\history D:\recovered --restore --at 5

# browse, mark and extract interactively
python CopyResume.py \\NAS\history --browse

# manual pruning and monthly check (re-reads everything)
python CopyResume.py \\NAS\history --prune --keep 7 --keep-weekly 4 --keep-monthly 12
python CopyResume.py \\NAS\history --check --verify-sha256

# if something got damaged: repair, and rescue blocks from the current source
python CopyResume.py \\NAS\history --check --repair --repair-from D:\data
```

In the browser (`--browse`): number = enter a folder, `..` = go up,
`m 3,5` = mark, `u 3` = unmark, `a` = mark all, `l` = list marks,
`x D:\recovered` = extract, `c` = another backup, `q` = quit.

## 6. Verification and comparison

```text
# check SHA-256 of everything that looked up to date (slow, for odd changes)
python CopyResume.py D:\data E:\data --verify-existing-sha256

# compare by size only (ignores different dates)
python CopyResume.py D:\data E:\data --size-only

# do not overwrite if the destination is newer
python CopyResume.py D:\data E:\data --update
```

## 7. Filters

```text
python CopyResume.py D:\proj E:\backup --exclude "*.tmp" --exclude "*.log"
python CopyResume.py D:\proj E:\backup --include "*.pdf" --include "*.docx"
python CopyResume.py D:\proj E:\backup --exclude "re:(^|/)node_modules/"
python CopyResume.py D:\proj E:\backup --filter-file filters.txt
```

`filters.txt` (one rule per line; comments allowed):

```text
include *.pdf
exclude re:(^|/)\.git/
exclude *.tmp     # temporary files
```

Filters work the same with `--backup`.

## 8. Files in use / locked

```text
# Windows (as administrator): nothing to add; a locked file (an open mailbox,
# a running VM disk...) is copied from VSS automatically
python CopyResume.py C:\data D:\copy

# consistent image of the WHOLE source at one instant
python CopyResume.py C:\data D:\copy --snapshot always

# macOS: APFS snapshot (sudo); if it cannot be created, copies directly
sudo python3 CopyResume.py /Users/ana/proj /Volumes/backup/proj --snapshot always

# Linux + full consistency (root): freeze the FS during each file
sudo python3 CopyResume.py /var/data /mnt/backup --fs-freeze
```

## 9. Names differing only by case (SMB)

```text
python CopyResume.py /source \\NAS\dest
# -> ERROR: nombres que solo distinguen mayusculas/minusculas...
#    - Photo.jpg  <->  photo.jpg
#    (nothing is touched; rename them or use --ignore-name-collisions if the
#     destination is case-sensitive)
```

## 10. Unlocking and maintenance

```text
# ignore a lock from ANOTHER machine (only if you are sure nobody is copying)
python CopyResume.py D:\data E:\data --force-unlock

# keep leftovers from previous copies (do not clean orphan .cpypart files)
python CopyResume.py D:\data E:\data --no-cleanup

# log to a file with timestamps
python CopyResume.py D:\data E:\data --log E:\copy.log --lines
```

## 11. Quick table: what do I combine?

| Scenario | Base command |
|---|---|
| Sync folders with big files | `--sync` (and `--mirror` to remove extras) |
| One huge file over a flaky VPN | `--sync --block-mb 4 --verify-sha256` |
| SMB share as another user | `smb://DOMAIN;user@server/share/path --password-file pass.txt` |
| Version history | `--backup --keep 30 --keep-monthly 12` |
| Recover a file from a week ago | `--restore --at YYYY-MM-DD --path path/file` |
| Replace with a prompt | `--ask` |
| Just see what would change | `--dry-run` or `--compare-only` |
