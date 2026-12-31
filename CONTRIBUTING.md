# How to add a pack

A pack is a folder `packs/<id>/` with two text files: `pack.json` and `install.sh`. It installs one program, or one
tight group of programs, on a ScrutifAI computer. A ScrutifAI computer is a Linux desktop with Debian 13.

You need Git, Python 3.11 or later, and a GitHub account. To test the pack on your PC you also need Docker.

## The steps

1. Fork this repository and make a branch.
2. Copy an example: `packs/visidata/` or `packs/taskwarrior/`. Name the copy after your program. The folder name is
   the pack's id.
3. Fill in `pack.json` (see "pack.json" below).
4. Write `install.sh` (see "install.sh" below).
5. Run the check. It also writes `index.json`:

   ```
   python tools/make_index.py
   ```

   It tells you in plain words what is wrong. Correct it and run it again.
6. If you have Docker, test the pack (see "Testing a pack on your PC" below).
7. Commit your pack folder and `index.json`. Open a pull request. Change nothing else in the pull request.
8. In the pull request, state the pack's licence and that you have the right to share the pack.

## The id

- Lower-case letters, digits and `-`. It starts with a letter or a digit. At most 40 characters.
- Not `recommended` and not `basic`.
- Not the id of one of ScrutifAI's own packs. Those ids are in `reserved.txt`.
- Not the id of a pack in `removed.json`.

## pack.json

```json
{
  "id": "visidata",
  "name": "VisiData",
  "summary": "A terminal tool to look through tables and CSV files.",
  "category": "Maths, statistics and data",
  "version": "3.0.2",
  "size_mb": 0,
  "licence": "GPL-3.0-only",
  "source": "Debian 13 (deb.debian.org)",
  "author": "your-github-login",
  "recommended": false,
  "needs": [],
  "tested": false,
  "apps": [
    {"name": "VisiData", "command": "vd", "check": "vd --version", "about": "look through tables and CSV files in the terminal"}
  ]
}
```

| Field | What to write |
| --- | --- |
| `id` | The folder's name. |
| `name` | The program's name as people know it. 1 to 60 characters. |
| `summary` | One plain sentence. People who are not engineers read it when they choose. 1 to 200 characters. |
| `category` | A heading for the list, for example "Office and documents" or "Web and code". 1 to 60 characters. |
| `version` | The program's version. Letters, digits and `. _ + ~ : -`, at most 40 characters. |
| `size_mb` | The disk space the pack adds, in MB, as a whole number. Write 0 until the pack is tested. |
| `licence` | The program's licence, for example `MIT` or `GPL-3.0-or-later`. At most 80 characters. |
| `source` | Where the install downloads the program from. At most 120 characters. |
| `author` | Your GitHub login. |
| `github` | Optional. The program's own project on GitHub, written as `owner/name`, for example `duckdb/duckdb`. The app shows how many stars that project has. Leave it out when the program has no project on GitHub. |
| `recommended` | Always `false`. You can leave it out. |
| `needs` | Ids of packs that must be installed first. Usually `[]`. Each id is a pack of this list or one of ScrutifAI's own packs. |
| `tested` | `true` once the pack was built on the base image and its programs started. Otherwise `false`. |
| `apps` | The programs your pack gives a computer. At least one, at most 50. |
| `note` | Optional. A known problem, or why the pack is not tested. At most 200 characters. |

An entry of `apps`:

| Key | What to write |
| --- | --- |
| `name` | The program's name. The agent sees it. |
| `command` | What starts the program, as typed in a terminal: one program and its arguments. No `;`, `&`, `\|`, `<`, `>`, backtick or `$(`. |
| `window` | For a program with a window: a pattern its window title matches. Case does not matter. |
| `check` | A command that proves the program answers, for example `vd --version`. A terminal tool has only this. |
| `about` | A few words for the agent. |

Each entry needs a `name`, a `command`, and a `window` or a `check`.

Text fields are plain text on one line: no line breaks, no control characters and no invisible characters.

## install.sh

```bash
#!/bin/bash
# VisiData: A terminal tool to look through tables and CSV files.
. /packs/lib.sh

apt_install visidata

# The vd command of the Debian 13 package fails to start (it calls
# visidata.main.vd_cli, and visidata.main is a function there). This one
# starts the same program through its module and comes first on the PATH.
launcher vd /usr/bin/python3 -m visidata

pack_done "$(apt_version visidata)"
```

The script runs once, as root, when a PC builds its desktop image. It never runs in a running computer.

The rules the automatic check enforces:

1. The first line that is not a comment is exactly `. /packs/lib.sh`.
2. The last line starts with `pack_done`.
3. The script does not call `curl`, `wget`, `git clone`, `pip install`, `npm install`, `apt-get` or `apt` itself.
4. Every download goes through one of these helpers from `lib.sh`:

   | Helper | What it does |
   | --- | --- |
   | `apt_install PKG...` | Installs Debian 13 packages. Debian signs them. |
   | `apt_install_backports PKG...` | The same from Debian's backports. |
   | `apt_key NAME SHA256 URL` | Fetches a project's apt signing key and checks its sha256. |
   | `fetch NAME KIND SHA256 URL` | Downloads one file, checks its sha256 and unpacks it into `/opt/NAME`. |

5. Every `fetch` and every `apt_key` names the sha256 written out (64 characters, `0-9` and `a-f`) and an
   `https://` address.
6. Unix line endings (LF) only. The `.gitattributes` file of this repository keeps them on Windows.

Other helpers: `apt_version PKG` prints the installed version for `pack_done`. `launcher CMD PATH` writes
`/usr/local/bin/CMD`, which runs `PATH`. `die MESSAGE` stops with a message. The kinds for `fetch` are `appimage`,
`appimage1`, `tar`, `tarnested`, `zip`, `file` and `deb`.

A program from its maker's site looks like this:

```bash
#!/bin/bash
# Pandoc: Converts documents between Markdown, Word, HTML, LaTeX and more.
. /packs/lib.sh

fetch pandoc deb dedb81f20345b76d7168ba551d90abceb707977fece789a79874094fe3833915 \
    https://github.com/jgm/pandoc/releases/download/3.14/pandoc-3.14-1-amd64.deb

pack_done
```

What makes a good pack:

- Only programs that anyone may download without an account, a payment or a click-through licence.
- Download from Debian, or from the project's own site or release page. Take the sha256 the project publishes. If
  it publishes none, compute it from the download and say so in a comment.
- A computer has a read-only system, runs as user 1000, and starts with an empty home folder. Install under `/opt`
  or from Debian. Put launchers in `/usr/local/bin`. Put settings files in a `home/` folder of the pack.
- The program must start with no internet. Turn off update checks in `home/`.
- One program or one tight group of programs per pack.
- Say in a comment why each fix is there.

## Other files in a pack

- `home/`: settings files, laid out as in a home folder. They are copied into every computer's home at start.
- `knowledge/`: short notes for the agent on how to use the program.
- Any other file your script needs. The pack's folder is at `$PACK_DIR` while the script runs.

Limits: plain files only, no links. File and folder names hold only letters, digits, `.`, `_` and `-`, at most 80
characters. A file sits at most 8 folders deep and its path has at most 400 characters. A pack has at most 200
files and 16 MiB in total.

## Testing a pack on your PC

This needs Docker and two files from the ScrutifAI repository: `lib.sh` and `finish.sh`, both in its
`images/packs/` folder. Put them in one folder and name that folder in `LIB_DIR`:

```
LIB_DIR=/path/to/that/folder bash tools/test-pack.sh <id>
```

The script builds an image with your pack on the base image `ghcr.io/scrutifai/scrutifai-desktop-base:0.3.2`, the
way a PC does. Then it starts every program in `apps` in a computer with no network. Its last lines give the
version and the size. Put them in `pack.json` as `version` and `size_mb`, set `"tested": true`, and run
`python tools/make_index.py` again.

## What the automatic checks do

Every pull request gets two checks.

1. **Format.** `python tools/make_index.py --check` checks every rule on this page and that `index.json` is up to
   date. The tests of the tools run too.
2. **Build.** For each pack folder the pull request changes, the check builds the pack on the base image and
   starts its programs in a computer with no network.

These checks test the format of a pack and that its program starts. They are not a safety review. Nobody at
ScrutifAI reads what your pack installs or tests what the program does.

## Who merges, and removal

- A maintainer presses merge. The checks passing does not mean the pack is merged.
- A maintainer may remove a pack at any time, for any reason, for example when it does harm, stops working or
  breaks a rule on this page.
- A removed pack's folder is deleted and its id goes into `removed.json` with the reason. The app then refuses to
  install it.

## Licence and your right to share

- `licence` in `pack.json` is the licence of the program the pack installs.
- The files you write for the pack (`pack.json`, `install.sh` and anything else in its folder) are under the MIT
  licence, the same as the tools. By opening the pull request you agree to that.
- In the pull request you state the pack's licence and that you have the right to share the pack.
- The tools of this list are under the MIT licence (see `LICENSE`).
