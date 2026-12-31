#!/usr/bin/env python3
"""Checks every pack in packs/ and writes index.json, the list the ScrutifAI app reads.

    python tools/make_index.py            check every pack, then write index.json
    python tools/make_index.py --check    write nothing; exit 1 when a pack is wrong or index.json is out of date

This is a format check, not a safety review. It proves that a pack has the right shape, that its files are plain
files and that its downloads name a sha256. It does not prove that a pack is safe to install: a script can pass
every rule here and still do harm. Nobody at ScrutifAI reads what a pack installs.

Python 3.11 or later, standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import stat
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORMAT = 1
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+~:-]{0,39}")
AUTHOR = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
# A project on GitHub as owner/name. The app shows how many stars it has (api/community_packs.py in the ScrutifAI
# repository has the same rule).
GITHUB = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
SEGMENT = re.compile(r"[A-Za-z0-9._-]{1,80}")
SHA256 = re.compile(r"[0-9a-f]{64}")
# The app reads these two words as choices ("recommended" set, "basic" computer), so no pack may have them as its id.
FORBIDDEN_IDS = {"recommended", "basic"}
MAX_PACK_JSON = 64 * 1024          # pack.json is under this many bytes
MAX_DEPTH = 8                      # folders between the pack's folder and a file
MAX_FILES = 200                    # files in one pack
MAX_BYTES = 16 * 1024 * 1024       # bytes in one pack, all files together
MAX_SIZE_MB = 500_000
# The app reads index.json with limits of its own (cli/src/community.ts and api/community_packs.py in the ScrutifAI
# repository). A list that passes here must pass there, so the same numbers are kept here.
MAX_PATH = 400                     # characters in a file's path inside its pack
MAX_LIST = 50                      # entries in "needs" and in "apps"
MAX_NEEDS_CHAIN = 20               # steps from a pack along its needs, counting packs of this list only
MAX_PACKS = 2000                   # packs in the list, and removed packs
MAX_INDEX_BYTES = 2 * 1024 * 1024  # bytes of index.json
# Text fields of pack.json and their longest length. The app cuts off licence at 80 and source at 120.
TEXT_FIELDS = {"name": 60, "summary": 200, "category": 60, "licence": 80, "source": 120}
APP_KEYS = {"name": 60, "command": 200, "window": 100, "check": 500, "about": 100}
# open_app takes one program and its arguments, nothing a shell would read (the same rule as ScrutifAI's own packs).
SHELL_CHARACTERS = re.compile(r"[;&|<>`]|\$\(")
# Windows cannot hold a file with one of these names, and the app also runs on Windows PCs.
WINDOWS_NAMES = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", re.IGNORECASE)

# What an install.sh may not call itself. Every download goes through lib.sh's helpers, which pin a sha256 (fetch,
# apt_key) or use Debian's signed packages (apt_install, apt_install_backports).
_B = r"(?<![A-Za-z0-9_-])"   # not in the middle of a longer word such as python3-pycurl
_E = r"(?![A-Za-z0-9_-])"
_GAP = r"(?:\s+[^;&|\s]+)*?\s+"  # the words between a program and its sub-command, inside one command
DIRECT_CALLS = [
    ("curl", re.compile(_B + "curl" + _E)),
    ("wget", re.compile(_B + "wget" + _E)),
    ("git clone", re.compile(_B + "git" + _GAP + "clone" + _E)),
    ("pip install", re.compile(_B + r"pip[0-9.]*" + _GAP + "install" + _E)),
    ("npm install", re.compile(_B + "npm" + _GAP + r"(?:install|i|ci)" + _E)),
    ("apt-get", re.compile(_B + "apt-get" + _E)),
    ("apt", re.compile(r"(?<![A-Za-z0-9_/.-])apt(?=\s|$)")),
]
URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s;&|<>()'\"`]*")
# The arguments of the two pinned helpers: fetch NAME KIND SHA256 URL and apt_key NAME SHA256 URL.
PINNED = {"fetch": (2, 3), "apt_key": (1, 2)}
PINNED_WORD = re.compile(_B + "(fetch|apt_key)" + _E)


def show(value: object) -> str:
    """A value from a pack, safe to print: quoted, control characters escaped, cut at 80 characters."""
    return ascii(str(value)[:80])


def plain_problem(value: object, longest: int) -> str | None:
    """Why `value` is not plain text of 1 to `longest` characters, or None when it is."""
    if not isinstance(value, str):
        return "must be text"
    if not 1 <= len(value) <= longest:
        return f"must be 1 to {longest} characters long (it has {len(value)})"
    # The C groups of Unicode: control characters (line breaks are among them), invisible format characters such
    # as the marks that turn the reading direction, and code points with no character. Zl and Zp: the two Unicode
    # line breaks. The app refuses the same characters.
    if any(unicodedata.category(ch)[0] == "C" or unicodedata.category(ch) in ("Zl", "Zp") for ch in value):
        return "may not hold control characters, invisible characters or line breaks"
    if value != value.strip():
        return "may not start or end with a space"
    return None


def segment_problem(name: str) -> str | None:
    """Why `name` cannot be one part of a file's path in a pack, or None when it can."""
    if name in (".", "..") or not SEGMENT.fullmatch(name):
        return "names may hold only letters, digits, '.', '_' and '-', at most 80, and may not be '.' or '..'"
    if name.endswith(".") or WINDOWS_NAMES.fullmatch(name):
        return "a Windows PC cannot hold a file with this name"
    return None


def case_clashes(paths: list[str]) -> list[tuple[str, str]]:
    """Pairs of paths that differ only by upper and lower case. A Windows PC cannot hold both."""
    seen: dict[str, str] = {}
    clashes = []
    for path in sorted(paths):
        key = path.lower()
        if key in seen:
            clashes.append((seen[key], path))
        else:
            seen[key] = path
    return clashes


def is_link(st: os.stat_result) -> bool:
    """A symbolic link, or on Windows a link or a junction."""
    if stat.S_ISLNK(st.st_mode):
        return True
    tag = getattr(st, "st_reparse_tag", 0)
    return bool(tag) and tag in (getattr(stat, "IO_REPARSE_TAG_SYMLINK", None),
                                 getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None))


def pack_files(folder: Path) -> tuple[list[tuple[str, Path, int]], list[str]]:
    """Every file of a pack as (path with forward slashes, where it is, size), and what is wrong with the files."""
    files: list[tuple[str, Path, int]] = []
    problems: list[str] = []

    def visit(directory: Path, parts: tuple[str, ...]) -> None:
        for name in sorted(os.listdir(directory)):
            path = directory / name
            rel = "/".join(parts + (name,))
            problem = segment_problem(name)
            if problem:
                problems.append(f"the file or folder {show(rel)} has a name that is not allowed: {problem}.")
                continue
            st = os.lstat(path)
            if is_link(st):
                problems.append(f"{rel} is a link. A pack holds plain files only.")
            elif stat.S_ISDIR(st.st_mode):
                if len(parts) + 1 > MAX_DEPTH:
                    problems.append(f"the folder {rel} is too deep. A file sits at most {MAX_DEPTH} folders down.")
                else:
                    visit(path, parts + (name,))
            elif stat.S_ISREG(st.st_mode):
                if len(rel) > MAX_PATH:
                    problems.append(f"the path {show(rel)}... is {len(rel)} characters long. A path has at most "
                                    f"{MAX_PATH}.")
                files.append((rel, path, st.st_size))
            else:
                problems.append(f"{rel} is not a plain file. A pack holds plain files only.")

    visit(folder, ())
    for first, second in case_clashes([rel for rel, _, _ in files]):
        problems.append(f"{first} and {second} differ only by upper and lower case. A Windows PC cannot hold both.")
    if len(files) > MAX_FILES:
        problems.append(f"it has {len(files)} files. A pack has at most {MAX_FILES}.")
    total = sum(size for _, _, size in files)
    if total > MAX_BYTES:
        problems.append(f"its files take {total} bytes. A pack takes at most {MAX_BYTES} bytes (16 MiB).")
    return files, problems


def _no_repeats(pairs: list[tuple[str, object]]) -> dict:
    keys = [k for k, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            raise ValueError(f"the key {show(key)} is there twice")
    return dict(pairs)


def read_json(data: bytes) -> object:
    """The JSON value in `data`. Raises ValueError with a plain reason when it cannot be read."""
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_no_repeats)
    except UnicodeDecodeError:
        raise ValueError("it is not UTF-8 text") from None
    except RecursionError:
        raise ValueError("it is nested too deep") from None
    except json.JSONDecodeError as e:
        raise ValueError(f"line {e.lineno}: {e.msg}") from None


def check_pack_json(pack_id: str, data: bytes) -> tuple[dict | None, list[str]]:
    """The pack.json as a dict (None when it cannot be read) and what is wrong with it.

    Everything that needs the other packs (needs that exist, circles) is checked later, in build()."""
    if b"\r" in data:
        return None, ["pack.json has Windows line endings (CR characters). Save it with Unix line endings (LF)."]
    if len(data) >= MAX_PACK_JSON:
        return None, [f"pack.json has {len(data)} bytes. It must be under {MAX_PACK_JSON} bytes (64 KiB)."]
    try:
        pack = read_json(data)
    except ValueError as e:
        return None, [f"pack.json is not valid JSON: {e}."]
    if not isinstance(pack, dict):
        return None, ["pack.json must be one JSON object: { ... }."]

    problems: list[str] = []
    if pack.get("id") != pack_id:
        problems.append(f'pack.json says "id": {show(pack.get("id"))} but its folder is {pack_id}. They must be '
                        "the same.")
    for field, longest in TEXT_FIELDS.items():
        if field not in pack:
            problems.append(f'pack.json has no "{field}".')
        elif problem := plain_problem(pack[field], longest):
            problems.append(f'pack.json: "{field}" {problem}.')
    if "note" in pack and (problem := plain_problem(pack["note"], 200)):
        problems.append(f'pack.json: "note" {problem}.')
    version = pack.get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        problems.append('pack.json: "version" must start with a letter or a digit and then hold only letters, '
                        "digits and . _ + ~ : -, at most 40 characters.")
    size = pack.get("size_mb")
    if type(size) is not int or not 0 <= size <= MAX_SIZE_MB:
        problems.append(f'pack.json: "size_mb" must be a whole number from 0 to {MAX_SIZE_MB}.')
    author = pack.get("author")
    if not isinstance(author, str) or not AUTHOR.fullmatch(author):
        problems.append('pack.json: "author" must be the GitHub login of the person who added the pack: letters, '
                        "digits and -, at most 39 characters.")
    if "github" in pack:
        github = pack["github"]
        if not isinstance(github, str) or not GITHUB.fullmatch(github) or github.split("/", 1)[1] in (".", ".."):
            problems.append('pack.json: "github" must be the program\'s own project on GitHub, written as '
                            'owner/name, for example "duckdb/duckdb". Leave it out when the program has none.')
    if pack.get("recommended", False) is not False:
        problems.append('pack.json: "recommended" must be false or left out. Only ScrutifAI\'s own packs can be '
                        "recommended.")
    if not isinstance(pack.get("tested", False), bool):
        problems.append('pack.json: "tested" must be true or false.')

    needs = pack.get("needs", [])
    if not isinstance(needs, list) or not all(isinstance(n, str) and ID.fullmatch(n) for n in needs):
        problems.append('pack.json: "needs" must be a list of pack ids, for example ["blender"] or [].')
    elif len(needs) > MAX_LIST:
        problems.append(f'pack.json: "needs" names {len(needs)} packs. It names at most {MAX_LIST}.')
    elif len(set(needs)) != len(needs):
        problems.append('pack.json: "needs" names a pack twice.')
    elif pack_id in needs:
        problems.append('pack.json: "needs" names the pack itself.')

    apps = pack.get("apps")
    if not isinstance(apps, list) or not apps:
        problems.append('pack.json: "apps" must be a list with at least one program.')
    elif len(apps) > MAX_LIST:
        problems.append(f'pack.json: "apps" names {len(apps)} programs. It names at most {MAX_LIST}.')
    else:
        for number, app in enumerate(apps, 1):
            where = f'pack.json: program {number} of "apps"'
            if not isinstance(app, dict):
                problems.append(f"{where} must be a JSON object with a name and a command.")
                continue
            for key in ("name", "command"):
                if key not in app:
                    problems.append(f'{where} has no "{key}".')
            for key, value in app.items():
                if key not in APP_KEYS:
                    problems.append(f"{where} has a key that is not known: {show(key)}. The keys are name, "
                                    "command, window, check and about.")
                elif problem := plain_problem(value, APP_KEYS[key]):
                    problems.append(f'{where}: "{key}" {problem}.')
            if isinstance(app.get("command"), str) and SHELL_CHARACTERS.search(app["command"]):
                problems.append(f'{where}: "command" is one program and its arguments. It may not hold ; & | < > '
                                "` or $(.")
            if "window" not in app and "check" not in app:
                problems.append(f'{where} needs a "window" (a pattern its window title matches) or a "check" (a '
                                "command that proves the program answers).")
    return pack, problems


def _code_lines(text: str) -> list[str]:
    """The script's lines without comment lines and empty lines, each with its backslash continuations joined."""
    lines: list[str] = []
    pending = ""
    for raw in text.split("\n"):
        if not pending and raw.lstrip().startswith("#"):
            continue
        if raw.endswith("\\"):
            pending += raw[:-1] + " "
            continue
        lines.append(pending + raw)
        pending = ""
    if pending:
        lines.append(pending)
    return [line for line in lines if line.strip()]


def check_install_sh(data: bytes) -> list[str]:
    """What is wrong with an install.sh. A format check, not a safety review: see the top of this file."""
    if b"\r" in data:
        return ["install.sh has Windows line endings (CR characters). Save it with Unix line endings (LF)."]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return ["install.sh is not UTF-8 text."]
    problems: list[str] = []
    code = _code_lines(text)
    if not code or code[0].rstrip() != ". /packs/lib.sh":
        problems.append("install.sh: the first line that is not a comment must be exactly:  . /packs/lib.sh")
    filled = [line for line in text.split("\n") if line.strip()]
    if not filled or not re.match(r"pack_done(\s|$)", filled[-1]):
        problems.append("install.sh: the last line must start with pack_done, on one line.")

    for line in code:
        # A word inside a download address (https://curl.se/...) is not a call.
        masked = URL.sub(lambda m: "U" * len(m.group()), line)
        for name, pattern in DIRECT_CALLS:
            if pattern.search(masked):
                problems.append(f"install.sh may not use {name} itself. Use apt_install for Debian packages and "
                                f"fetch for one pinned file. The line: {show(line.strip())}")
        for found in PINNED_WORD.finditer(masked):
            word = found.group(1)
            sha_at, url_at = PINNED[word]
            try:
                args = shlex.split(line[found.end():])
            except ValueError:
                args = []
            if len(args) <= url_at or not SHA256.fullmatch(args[sha_at]) or not args[url_at].startswith("https://"):
                shape = "fetch NAME KIND SHA256 URL" if word == "fetch" else "apt_key NAME SHA256 URL"
                problems.append(f"install.sh: every {word} must name the file's sha256 (64 characters, 0-9 and "
                                f"a-f, written out) and an https:// address, as in: {shape}. The line: "
                                f"{show(line.strip())}")
    return problems


def read_reserved(root: Path) -> tuple[set[str], list[str]]:
    path = root / "reserved.txt"
    if not path.is_file():
        return set(), ["reserved.txt is missing. It holds the ids of ScrutifAI's own packs."]
    ids: set[str] = set()
    problems = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not ID.fullmatch(line):
            problems.append(f"reserved.txt, line {number}: {show(line)} is not a pack id.")
        ids.add(line)
    return ids, problems


def read_removed(root: Path, folders: set[str]) -> tuple[list[dict], list[str]]:
    path = root / "removed.json"
    if not path.is_file():
        return [], ["removed.json is missing. With no removed pack it holds: []"]
    try:
        entries = read_json(path.read_bytes())
    except ValueError as e:
        return [], [f"removed.json is not valid JSON: {e}."]
    if not isinstance(entries, list):
        return [], ['removed.json must be a JSON list: [{"id": "...", "reason": "..."}] or [].']
    removed: list[dict] = []
    problems: list[str] = []
    for number, entry in enumerate(entries, 1):
        where = f"removed.json, entry {number}"
        if not isinstance(entry, dict) or set(entry) != {"id", "reason"}:
            problems.append(f'{where} must be a JSON object with "id" and "reason" and nothing else.')
            continue
        pack_id = entry["id"]
        if not isinstance(pack_id, str) or not ID.fullmatch(pack_id):
            problems.append(f"{where}: {show(pack_id)} is not a pack id.")
            continue
        if problem := plain_problem(entry["reason"], 200):
            problems.append(f'{where} ({pack_id}): "reason" {problem}.')
        if any(r["id"] == pack_id for r in removed):
            problems.append(f"{where}: the pack {pack_id} is in removed.json twice.")
            continue
        if pack_id in folders:
            problems.append(f"The pack {pack_id} is in removed.json and is also a folder in packs/. Delete the "
                            "folder, or take the pack out of removed.json.")
        removed.append({"id": pack_id, "reason": entry["reason"]})
    return sorted(removed, key=lambda r: r["id"]), problems


def build(root: Path = ROOT) -> tuple[dict, list[str]]:
    """The index of the packs under `root` and every problem found. The index is right only with no problem."""
    errors: list[str] = []
    reserved, problems = read_reserved(root)
    errors += problems

    packs_dir = root / "packs"
    names = sorted(os.listdir(packs_dir)) if packs_dir.is_dir() else []
    if not packs_dir.is_dir():
        errors.append("The folder packs/ is missing.")
    removed, problems = read_removed(root, set(names))
    errors += problems

    folders: set[str] = set()         # the ids that are pack folders, right or wrong
    packs: dict[str, dict] = {}       # id -> pack.json, for the packs whose pack.json could be read
    entries: dict[str, dict] = {}     # id -> the pack's entry in the index
    bad: set[str] = set()
    for name in names:
        folder = packs_dir / name
        st = os.lstat(folder)
        if is_link(st) or not stat.S_ISDIR(st.st_mode):
            errors.append(f"packs/ holds only pack folders, but {show(name)} is a file or a link.")
            continue
        if not ID.fullmatch(name):
            errors.append(f"The folder name {show(name)} in packs/ is not a pack id. An id starts with a "
                          "lower-case letter or a digit and then holds only lower-case letters, digits and -, at "
                          "most 40 characters.")
            continue
        folders.add(name)
        found: list[str] = []
        if name in FORBIDDEN_IDS:
            found.append(f'the id "{name}" is a word the app uses for something else. Choose another id.')
        if name in reserved:
            found.append("ScrutifAI has a pack of its own with this id (reserved.txt). Choose another id.")
        files, problems = pack_files(folder)
        found += problems
        by_path = {rel: (path, size) for rel, path, size in files}
        for needed in ("pack.json", "install.sh"):
            if needed not in by_path:
                found.append(f"it has no {needed}.")
        listed = []
        if not problems:  # the limits hold, so the files are safe to read
            for rel, (path, _) in sorted(by_path.items()):
                data = path.read_bytes()
                listed.append({"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})
                if rel == "pack.json":
                    pack, more = check_pack_json(name, data)
                    found += more
                    if pack is not None:
                        packs[name] = pack
                elif rel == "install.sh":
                    found += check_install_sh(data)
                elif b"\0" not in data and b"\r\n" in data:
                    # Git stores a text file with LF (.gitattributes), so its sha256 here would not be the
                    # sha256 of the file as committed.
                    found.append(f"{rel} has Windows line endings (CRLF). Save it with Unix line endings (LF).")
        if found:
            bad.add(name)
            errors += [f"Pack {name}: {problem}" for problem in found]
        elif name in packs:
            p = packs[name]
            entries[name] = {
                "id": name, "name": p["name"], "summary": p["summary"], "category": p["category"],
                "version": p["version"], "size_mb": p["size_mb"], "licence": p["licence"], "source": p["source"],
                "author": p["author"], **({"github": p["github"]} if "github" in p else {}),
                "tested": p.get("tested", False), "needs": list(p.get("needs", [])),
                "apps": [app["name"] for app in p["apps"]], "files": listed,
            }

    # What a pack needs: one of ScrutifAI's own packs (reserved.txt) or another pack of this list, and no circle.
    def needs_of(pack_id: str) -> list[str]:
        needs = packs.get(pack_id, {}).get("needs", [])
        return [n for n in needs if isinstance(n, str)] if isinstance(needs, list) else []

    for name in sorted(packs):
        for need in needs_of(name):
            if ID.fullmatch(need) and need != name and need not in reserved and need not in folders:
                errors.append(f"Pack {name}: it needs {need}, which is neither a pack of this list nor one of "
                              "ScrutifAI's own packs (reserved.txt).")
                bad.add(name)

    # A walk along the needs with a list in place of recursion, so a long chain of packs cannot stop the check.
    done: set[str] = set()
    chain: dict[str, int] = {}  # id -> the longest run of needs from this pack, in steps
    for start in sorted(packs):
        if start in done:
            continue
        trail = [start]
        waiting = [iter(needs_of(start))]
        while trail:
            for need in waiting[-1]:
                if need not in packs or need in done:
                    continue
                if need in trail:
                    circle = trail[trail.index(need):] + [need]
                    errors.append(f"Pack {circle[0]}: its needs go in a circle: {' needs '.join(circle)}.")
                    bad.update(circle)
                    continue
                trail.append(need)
                waiting.append(iter(needs_of(need)))
                break
            else:
                last = trail.pop()
                waiting.pop()
                done.add(last)
                chain[last] = max((chain.get(need, 0) + 1 for need in needs_of(last) if need in packs), default=0)
                if chain[last] > MAX_NEEDS_CHAIN:
                    errors.append(f"Pack {last}: its needs run {chain[last]} packs deep (it needs a pack that "
                                  f"needs a pack, and so on). The app follows at most {MAX_NEEDS_CHAIN}.")
                    bad.add(last)

    index = {"format": FORMAT,
             "packs": [entries[name] for name in sorted(entries) if name not in bad],
             "removed": removed}
    if len(folders) > MAX_PACKS or len(removed) > MAX_PACKS:
        errors.append(f"The list has {len(folders)} packs and {len(removed)} removed packs. The app reads at most "
                      f"{MAX_PACKS} of each.")
    elif not errors and len(render(index)) > MAX_INDEX_BYTES:
        errors.append(f"index.json would take {len(render(index))} bytes. The app reads at most {MAX_INDEX_BYTES} "
                      "(2 MiB).")
    return index, errors


def render(index: dict) -> bytes:
    """The bytes of index.json: 2-space indent, line feeds, one line feed at the end, plain ASCII."""
    return (json.dumps(index, indent=2, ensure_ascii=True) + "\n").encode("ascii")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check every pack and write index.json.")
    ap.add_argument("--check", action="store_true",
                    help="write nothing; exit 1 when a pack is wrong or index.json is out of date")
    ap.add_argument("--root", type=Path, default=ROOT, help="the list's folder (default: this repository)")
    args = ap.parse_args(argv)

    index, errors = build(args.root)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        print(f"{len(errors)} problem(s). index.json was not written.", file=sys.stderr)
        return 1
    text = render(index)
    path = args.root / "index.json"
    count = f"{len(index['packs'])} pack(s), {len(index['removed'])} removed"
    if args.check:
        if not path.is_file() or path.read_bytes() != text:
            print("index.json is out of date. Run this and commit the result:  python tools/make_index.py",
                  file=sys.stderr)
            return 1
        print(f"Every pack has the right format and index.json is up to date: {count}.")
        return 0
    path.write_bytes(text)
    print(f"index.json written: {count}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
