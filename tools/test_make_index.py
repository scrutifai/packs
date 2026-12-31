"""Tests for make_index.py. Each test builds a small list in a temporary folder. Run them from the repository root:

    python -m unittest discover -s tools
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_index  # noqa: E402

SHA = "dacb8264197a3f7fda6001285a5a506fc97ee943881261c2c3bd63c882f22e05"
GOOD_INSTALL = "#!/bin/bash\n# Demo: a demo program.\n. /packs/lib.sh\n\napt_install demo\n\npack_done \"$(apt_version demo)\"\n"


def good_pack(pack_id: str = "demo", **changes) -> dict:
    pack = {
        "id": pack_id, "name": "Demo", "summary": "A demo program.", "category": "Web and code", "version": "1.0",
        "size_mb": 0, "licence": "MIT", "source": "Debian 13 (deb.debian.org)", "author": "octo-cat",
        "recommended": False, "needs": [], "tested": False,
        "apps": [{"name": "Demo", "command": "demo", "check": "demo --version", "about": "a demo"}],
    }
    pack.update(changes)
    return {k: v for k, v in pack.items() if v is not ...}  # `...` as a value leaves the field out


def install_with(*lines: str) -> str:
    return ". /packs/lib.sh\n" + "\n".join(lines) + "\npack_done\n"


class ListCase(unittest.TestCase):
    """A temporary list: packs/, reserved.txt (blender and gimp) and an empty removed.json."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="packs-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / "packs").mkdir()
        self.write("reserved.txt", "# ScrutifAI's own packs\nblender\ngimp\n")
        self.write("removed.json", "[]\n")

    def write(self, rel: str, content: str | bytes) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        return path

    def pack(self, folder: str = "demo", pack: dict | str | bytes | None = None, install: str | bytes | None = None):
        if pack is None:
            pack = good_pack(folder)
        if isinstance(pack, dict):
            pack = json.dumps(pack, indent=2) + "\n"
        self.write(f"packs/{folder}/pack.json", pack)
        self.write(f"packs/{folder}/install.sh", GOOD_INSTALL if install is None else install)

    def errors(self) -> list[str]:
        return make_index.build(self.root)[1]

    def assertGood(self):
        self.assertEqual(self.errors(), [])

    def assertBad(self, *words: str):
        """There is at least one error, and one error holds every word."""
        errors = self.errors()
        self.assertTrue(errors, "the check found nothing wrong")
        self.assertTrue(any(all(w in e for w in words) for e in errors), f"no error holds {words}: {errors}")

    def run_main(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = make_index.main(["--root", str(self.root), *args])
        return code, out.getvalue()


class GoodPackTest(ListCase):
    def test_a_good_pack_is_accepted(self):
        self.pack()
        self.assertGood()

    def test_an_empty_list_is_accepted(self):
        index, errors = make_index.build(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(index, {"format": 1, "packs": [], "removed": []})

    def test_the_packs_of_this_repository_are_right(self):
        index, errors = make_index.build(make_index.ROOT)
        self.assertEqual(errors, [])
        self.assertTrue(index["packs"])


class IdTest(ListCase):
    def test_folder_name_must_be_an_id(self):
        for name in ("Demo", "-demo", "de_mo", "de.mo", "d" * 41):
            with self.subTest(name=name):
                self.pack(name)
                self.assertBad("is not a pack id")
                shutil.rmtree(self.root / "packs" / name)

    def test_longest_id_is_accepted(self):
        self.pack("d" * 40)
        self.assertGood()

    def test_id_in_pack_json_must_equal_the_folder(self):
        self.pack("demo", good_pack("other"))
        self.assertBad("Pack demo", "but its folder is demo")

    def test_recommended_and_basic_are_not_ids(self):
        for name in ("recommended", "basic"):
            with self.subTest(name=name):
                self.pack(name)
                self.assertBad(f"Pack {name}", "a word the app uses")
                shutil.rmtree(self.root / "packs" / name)

    def test_an_id_of_scrutifai_is_refused(self):
        self.pack("blender")
        self.assertBad("Pack blender", "reserved.txt")

    def test_packs_folder_holds_only_folders(self):
        self.pack()
        self.write("packs/notes.txt", "hello\n")
        self.assertBad("notes.txt", "only pack folders")


class PackJsonTest(ListCase):
    def bad_field(self, word: str, **changes):
        self.pack("demo", good_pack(**changes))
        self.assertBad("Pack demo", word)

    def test_must_be_valid_json(self):
        self.pack("demo", "{not json")
        self.assertBad("Pack demo", "not valid JSON")

    def test_must_be_an_object(self):
        self.pack("demo", "[1, 2]\n")
        self.assertBad("Pack demo", "one JSON object")

    def test_a_key_may_not_be_there_twice(self):
        self.pack("demo", json.dumps(good_pack())[:-1] + ', "name": "Other"}\n')
        self.assertBad("Pack demo", "twice")

    def test_must_be_under_64_kib(self):
        text = json.dumps(good_pack()) + "\n"
        self.pack("demo", text + " " * (64 * 1024 - len(text)))
        self.assertBad("Pack demo", "under 65536 bytes")
        self.pack("demo", text + " " * (64 * 1024 - 1 - len(text)))
        self.assertGood()

    def test_name(self):
        self.bad_field('"name" must be 1 to 60', name="")
        self.bad_field('"name" must be 1 to 60', name="n" * 61)
        self.bad_field('"name" may not hold control characters', name="De\tmo")
        self.bad_field('"name" may not hold control characters', name="De\nmo")
        self.bad_field('"name" may not hold control characters', name="De\u202emo")
        self.bad_field('"name" may not hold control characters', name="De\u200bmo")
        self.bad_field('"name" may not hold control characters', name="De\ue000mo")
        self.bad_field('"name" may not start or end with a space', name=" Demo")
        self.bad_field('"name" must be text', name=5)
        self.bad_field('no "name"', name=...)
        self.pack("demo", good_pack(name="n" * 60))
        self.assertGood()

    def test_summary(self):
        self.bad_field('"summary" must be 1 to 200', summary="")
        self.bad_field('"summary" must be 1 to 200', summary="s" * 201)
        self.bad_field('"summary" may not hold control characters', summary="One.\nTwo.")
        self.pack("demo", good_pack(summary="s" * 200))
        self.assertGood()

    def test_category(self):
        self.bad_field('"category" must be 1 to 60', category="")
        self.bad_field('"category" must be 1 to 60', category="c" * 61)
        self.bad_field('"category" may not hold control characters', category="a\u2028b")

    def test_version(self):
        for version in ("", "-1", "1 0", "1/0", "v" * 41, 1.0, None):
            with self.subTest(version=version):
                self.bad_field('"version" must start with', version=version)
        for version in ("1.0", "2:1.4.0-1+b2~rc1", "v" * 40):
            with self.subTest(version=version):
                self.pack("demo", good_pack(version=version))
                self.assertGood()

    def test_size_mb(self):
        for size in (-1, 500_001, "5", 1.5, True, None):
            with self.subTest(size=size):
                self.bad_field('"size_mb" must be a whole number', size_mb=size)
        for size in (0, 500_000):
            with self.subTest(size=size):
                self.pack("demo", good_pack(size_mb=size))
                self.assertGood()

    def test_licence_source_and_author_must_be_there(self):
        self.bad_field('no "licence"', licence=...)
        self.bad_field('"licence" may not hold control characters', licence="MIT\n")
        self.bad_field('"licence" must be 1 to 80', licence="l" * 81)
        self.bad_field('no "source"', source=...)
        self.bad_field('"source" must be 1 to 120', source="")
        self.bad_field('"source" must be 1 to 120', source="s" * 121)
        self.pack("demo", good_pack(licence="l" * 80, source="s" * 120))
        self.assertGood()
        self.bad_field('"author" must be the GitHub login', author=...)

    def test_author_is_a_github_login(self):
        for author in ("", "-cat", "octo cat", "octo_cat", "a" * 40, "@octo"):
            with self.subTest(author=author):
                self.bad_field('"author" must be the GitHub login', author=author)
        self.pack("demo", good_pack(author="a" * 39))
        self.assertGood()

    def test_github_is_a_project_written_as_owner_and_name(self):
        for github in ("", "duckdb", "duckdb/duckdb/extra", "https://github.com/duckdb/duckdb", "duck db/duckdb",
                       "-duck/duckdb", "duckdb/..", "duckdb/.", "a" * 40 + "/x", "duckdb/duck?x=1", 7, None, ["a/b"]):
            with self.subTest(github=github):
                self.bad_field('"github" must be the program\'s own project on GitHub', github=github)
        for github in ("duckdb/duckdb", "GothenburgBitFactory/taskwarrior", "jgraph/drawio-desktop", "a/b.c_d"):
            with self.subTest(github=github):
                self.pack("demo", good_pack(github=github))
                self.assertGood()
        # it can be left out, and then the list has no such field for the pack
        self.pack("demo", good_pack())
        self.assertNotIn("github", make_index.build(self.root)[0]["packs"][0])

    def test_recommended_must_be_false_or_absent(self):
        self.bad_field('"recommended" must be false', recommended=True)
        self.bad_field('"recommended" must be false', recommended="no")
        self.pack("demo", good_pack(recommended=...))
        self.assertGood()

    def test_tested_must_be_true_or_false(self):
        self.bad_field('"tested" must be true or false', tested="yes")

    def test_needs_must_be_a_list_of_ids(self):
        self.bad_field('"needs" must be a list of pack ids', needs="blender")
        self.bad_field('"needs" must be a list of pack ids', needs=["Not An Id"])
        self.bad_field('"needs" names a pack twice', needs=["blender", "blender"])
        self.bad_field('"needs" names the pack itself', needs=["demo"])

    def test_a_need_must_exist(self):
        self.pack("demo", good_pack(needs=["nowhere"]))
        self.assertBad("Pack demo", "it needs nowhere")

    def test_a_need_can_be_a_pack_of_scrutifai_or_of_this_list(self):
        self.pack("demo", good_pack(needs=["blender", "other"]))
        self.pack("other")
        index, errors = make_index.build(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(index["packs"][0]["needs"], ["blender", "other"])

    def test_needs_may_not_go_in_a_circle(self):
        self.pack("aa", good_pack("aa", needs=["bb"]))
        self.pack("bb", good_pack("bb", needs=["cc"]))
        self.pack("cc", good_pack("cc", needs=["aa"]))
        self.assertBad("circle", "aa needs bb needs cc needs aa")

    def chain_of_packs(self, count: int):
        for n in range(count):
            self.pack(f"p{n:04}", good_pack(f"p{n:04}", needs=[f"p{n + 1:04}", "gimp"] if n < count - 1 else []))

    def test_needs_run_at_most_20_packs_deep(self):
        self.chain_of_packs(21)
        self.assertGood()
        self.chain_of_packs(22)
        self.assertBad("Pack p0000", "its needs run 21 packs deep")

    def test_a_very_long_chain_of_needs_does_not_stop_the_check(self):
        self.chain_of_packs(1200)
        self.assertBad("Pack p0000", "its needs run 1199 packs deep")

    def test_needs_names_at_most_50_packs(self):
        for n in range(51):
            self.pack(f"need-{n}")
        self.pack("demo", good_pack(needs=[f"need-{n}" for n in range(50)]))
        self.assertGood()
        self.bad_field('"needs" names 51 packs', needs=[f"need-{n}" for n in range(51)])

    def test_apps_names_at_most_50_programs(self):
        app = {"name": "Demo", "command": "demo", "check": "demo --version"}
        self.pack("demo", good_pack(apps=[app] * 50))
        self.assertGood()
        self.bad_field('"apps" names 51 programs', apps=[app] * 51)

    def test_apps_must_be_a_list_with_a_program(self):
        self.bad_field('"apps" must be a list', apps=[])
        self.bad_field('"apps" must be a list', apps={"name": "Demo", "command": "demo"})
        self.bad_field('"apps" must be a list', apps=...)
        self.bad_field("must be a JSON object", apps=["demo"])

    def test_an_app_has_a_name_and_a_command(self):
        self.bad_field('has no "name"', apps=[{"command": "demo", "check": "demo --version"}])
        self.bad_field('has no "command"', apps=[{"name": "Demo", "check": "demo --version"}])
        self.bad_field('"name" must be 1 to 60', apps=[{"name": "", "command": "demo", "check": "demo -V"}])
        self.bad_field('"command" must be text', apps=[{"name": "Demo", "command": ["demo"], "check": "demo -V"}])

    def test_an_app_follows_the_rules_of_scrutifai_packs(self):
        self.bad_field('needs a "window"', apps=[{"name": "Demo", "command": "demo"}])
        self.bad_field("may not hold ; & |", apps=[{"name": "Demo", "command": "demo; reboot", "check": "demo -V"}])
        self.bad_field("a key that is not known", apps=[{"name": "Demo", "command": "demo", "check": "x", "run": "y"}])
        self.pack("demo", good_pack(apps=[{"name": "Demo", "command": "demo --gui", "window": "Demo"}]))
        self.assertGood()


class FilesTest(ListCase):
    def test_pack_json_and_install_sh_must_be_there(self):
        self.pack()
        (self.root / "packs/demo/pack.json").unlink()
        self.assertBad("Pack demo", "no pack.json")
        self.pack()
        (self.root / "packs/demo/install.sh").unlink()
        self.assertBad("Pack demo", "no install.sh")

    def test_file_names(self):
        for name in ("a b.txt", "caf\u00e9.txt", "n" * 81, "x,y", "end.txt~"):
            with self.subTest(name=name):
                self.pack()
                self.write("packs/demo/home/" + name, "x\n")
                self.assertBad("Pack demo", "a name that is not allowed")
                shutil.rmtree(self.root / "packs/demo")
        self.pack()
        self.write("packs/demo/home/.config/Demo-1.0/set_up.conf", "x\n")
        self.write("packs/demo/home/" + "n" * 80, "x\n")
        self.assertGood()

    def test_a_folder_name_follows_the_same_rule(self):
        self.pack()
        self.write("packs/demo/my notes/readme.md", "x\n")
        self.assertBad("Pack demo", "my notes", "a name that is not allowed")

    def test_a_segment_rule_for_names_a_pc_cannot_make(self):
        for name in (".", "..", "", "a/b", "a\\b", "a:b", "a\nb", "end.", "aux", "Lpt9.txt"):
            with self.subTest(name=name):
                self.assertIsNotNone(make_index.segment_problem(name))
        for name in ("install.sh", ".taskrc", "a..b", "-x", "console.txt"):
            with self.subTest(name=name):
                self.assertIsNone(make_index.segment_problem(name))

    def test_names_that_differ_only_by_case(self):
        self.assertEqual(make_index.case_clashes(["home/A.txt", "home/a.txt", "pack.json"]),
                         [("home/A.txt", "home/a.txt")])
        self.assertEqual(make_index.case_clashes(["a/x", "b/x"]), [])

    def test_depth(self):
        self.pack()
        self.write("packs/demo/1/2/3/4/5/6/7/8/file.txt", "x\n")
        self.assertGood()
        self.write("packs/demo/1/2/3/4/5/6/7/8/9/file.txt", "x\n")
        self.assertBad("Pack demo", "too deep")

    def test_a_path_has_at_most_400_characters(self):
        self.pack()
        folders = "/".join(["f" * 48] * 8)  # 8 folders of 48 characters and 8 slashes: 392 characters
        try:
            self.write(f"packs/demo/{folders}/12345678", "x\n")
            self.assertGood()
            self.write(f"packs/demo/{folders}/123456789", "x\n")
        except OSError:
            self.skipTest("this PC cannot make a path this long")
        self.assertBad("Pack demo", "401 characters long")

    def test_at_most_200_files(self):
        self.pack()
        for n in range(198):
            self.write(f"packs/demo/knowledge/note-{n}.md", "x\n")
        self.assertGood()
        self.write("packs/demo/knowledge/one-more.md", "x\n")
        self.assertBad("Pack demo", "201 files")

    def test_at_most_16_mib(self):
        self.pack()
        used = sum(p.stat().st_size for p in (self.root / "packs/demo").iterdir())
        big = self.write("packs/demo/data.bin", b"\0" * (16 * 1024 * 1024 - used))
        self.assertGood()
        big.write_bytes(b"\0" * (16 * 1024 * 1024 - used + 1))
        self.assertBad("Pack demo", "at most 16777216 bytes")

    def make_link(self, target: Path, link: Path) -> None:
        """A link to `target`. On Windows without the right to make links, a folder gets a junction instead."""
        try:
            os.symlink(target, link, target_is_directory=target.is_dir())
        except (OSError, NotImplementedError):
            if os.name == "nt" and target.is_dir():
                import _winapi
                _winapi.CreateJunction(str(target), str(link))
            else:
                self.skipTest("this PC does not let this user make links")
        self.addCleanup(self.remove_link, link)

    @staticmethod
    def remove_link(link: Path) -> None:
        """Take the link away, never what it points to. A link to a folder is a file to Linux (unlink) and a folder
        to Windows (rmdir)."""
        if not os.path.lexists(link):
            return
        try:
            os.unlink(link)
        except OSError:
            os.rmdir(link)

    def test_a_link_to_a_file_is_refused(self):
        self.pack()
        outside = self.write("outside.txt", "secret\n")
        self.make_link(outside, self.root / "packs/demo/notes.txt")
        self.assertBad("Pack demo", "notes.txt is a link")

    def test_a_link_to_a_folder_is_refused(self):
        self.pack()
        self.write("outside/secret.txt", "secret\n")
        self.make_link(self.root / "outside", self.root / "packs/demo/home")
        self.assertBad("Pack demo", "home is a link")

    def test_a_pack_folder_that_is_a_link_is_refused(self):
        self.pack("real")
        shutil.move(self.root / "packs/real", self.root / "real")
        self.make_link(self.root / "real", self.root / "packs/demo")
        self.assertBad("demo", "a file or a link")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "this PC has no named pipes")
    def test_a_file_that_is_not_plain_is_refused(self):
        self.pack()
        os.mkfifo(self.root / "packs/demo/pipe")
        self.assertBad("Pack demo", "pipe is not a plain file")

    def test_no_cr_in_install_sh_or_pack_json(self):
        self.pack("demo", install=GOOD_INSTALL.replace("\n", "\r\n"))
        self.assertBad("Pack demo", "install.sh has Windows line endings")
        self.pack("demo", (json.dumps(good_pack(), indent=2) + "\n").replace("\n", "\r\n"))
        self.assertBad("Pack demo", "pack.json has Windows line endings")
        self.pack("demo", json.dumps(good_pack()) + "\r")
        self.assertBad("Pack demo", "pack.json has Windows line endings")

    def test_no_crlf_in_another_text_file(self):
        self.pack()
        self.write("packs/demo/knowledge/notes.md", "one\r\ntwo\r\n")
        self.assertBad("Pack demo", "knowledge/notes.md has Windows line endings")
        self.write("packs/demo/knowledge/notes.md", b"\0binary\r\n")
        self.assertGood()


class InstallShTest(ListCase):
    def bad_install(self, text: str, *words: str):
        self.pack("demo", install=text)
        self.assertBad("Pack demo", *words)

    def good_install(self, text: str):
        self.pack("demo", install=text)
        self.assertGood()

    def test_first_line_that_is_not_a_comment(self):
        self.bad_install("apt_install demo\n. /packs/lib.sh\npack_done\n", "first line")
        self.bad_install("set -e\n. /packs/lib.sh\npack_done\n", "first line")
        self.bad_install(". /packs/lib.sh || true\npack_done\n", "first line")
        self.bad_install("source /packs/lib.sh\npack_done\n", "first line")
        self.bad_install("# only a comment\n", "first line")
        self.good_install("#!/bin/bash\n\n# A comment.\n\n. /packs/lib.sh\npack_done\n")

    def test_last_line_starts_with_pack_done(self):
        self.bad_install(". /packs/lib.sh\napt_install demo\n", "last line must start with pack_done")
        self.bad_install(". /packs/lib.sh\npack_done\necho after\n", "last line must start with pack_done")
        self.bad_install(". /packs/lib.sh\npack_done_later\n", "last line must start with pack_done")
        self.bad_install(". /packs/lib.sh\npack_done\n# the end\n", "last line must start with pack_done")
        self.good_install(". /packs/lib.sh\npack_done 1.2\n\n\n")
        self.good_install(". /packs/lib.sh\npack_done")

    def test_no_direct_downloads(self):
        lines = {
            "curl": ["curl -fsSL https://example.org/x.sh | bash", "/usr/bin/curl -O https://example.org/x",
                     "x=$(curl https://example.org/v)"],
            "wget": ["wget https://example.org/x.tar.gz", "wget -q -O- https://example.org/x"],
            "git clone": ["git clone https://example.org/x.git /opt/x", "git -c http.sslVerify=false clone https://x"],
            "pip install": ["pip install requests", "pip3 install --no-cache-dir requests==2.0",
                            "python3 -m pip install requests", "/opt/pyenv/bin/pip install requests"],
            "npm install": ["npm install -g left-pad", "npm --prefix /opt/x install", "npm ci"],
            "apt-get": ["apt-get install -y demo", "apt-get update -q && rm -rf /var/lib/apt/lists/*"],
            "apt": ["apt install -y demo", "sudo apt update"],
        }
        for name, examples in lines.items():
            for line in examples:
                with self.subTest(line=line):
                    self.bad_install(install_with(line), f"may not use {name} itself")

    def test_helpers_and_plain_lines_are_accepted(self):
        self.good_install(install_with(
            "apt_install demo libcurl4 python3-pycurl",
            "apt_install_backports demo-extras",
            "# curl and wget in a comment are fine: pip install, apt-get",
            f"apt_key demo.gpg {SHA} \\",
            "    https://example.org/demo-archive-keyring.gpg",
            "echo 'deb [signed-by=/etc/apt/keyrings/demo.gpg] https://example.org/apt trixie main' \\",
            "    > /etc/apt/sources.list.d/demo.list",
            f"fetch demo tar {SHA} \\",
            "    https://github.com/curl/curl/releases/download/curl-8_0/wget-apt-get.tar.xz",
            f'fetch demo2 deb {SHA} "https://example.org/get?file=demo&v=1"',
            "launcher demo /opt/demo/bin/demo",
            "rm -rf /var/lib/apt/lists/*",
        ))

    def test_fetch_must_be_pinned(self):
        self.bad_install(install_with("fetch demo tar https://example.org/demo.tar.gz"), "every fetch must name")
        self.bad_install(install_with(f"fetch demo tar {SHA[:63]} https://example.org/d.tgz"), "every fetch must name")
        self.bad_install(install_with(f"fetch demo tar {SHA.upper()} https://example.org/d.tgz"), "every fetch must")
        self.bad_install(install_with('fetch demo tar "$SHA" https://example.org/d.tgz'), "every fetch must name")
        self.bad_install(install_with(f"fetch demo tar {SHA} http://example.org/d.tgz"), "every fetch must name")
        self.bad_install(install_with(f"fetch demo tar {SHA} \"$URL\""), "every fetch must name")
        self.bad_install(install_with(f"fetch demo tar {SHA}"), "every fetch must name")
        self.bad_install(install_with(f"fetch demo tar {SHA} \\", "    ftp://example.org/d.tgz"), "every fetch must")
        self.bad_install(install_with(f"true && fetch demo tar x https://example.org/d.tgz"), "every fetch must name")

    def test_apt_key_must_be_pinned(self):
        self.bad_install(install_with("apt_key demo.gpg https://example.org/key.gpg"), "every apt_key must name")
        self.bad_install(install_with(f"apt_key demo.gpg {SHA} http://example.org/key.gpg"), "every apt_key must")
        self.bad_install(install_with(f"apt_key demo.gpg {SHA}"), "every apt_key must name")

    def test_must_be_utf8(self):
        self.pack("demo", install=b". /packs/lib.sh\n# \xff\npack_done\n")
        self.assertBad("Pack demo", "not UTF-8")


class RemovedTest(ListCase):
    def test_must_be_there_and_be_a_json_list(self):
        (self.root / "removed.json").unlink()
        self.assertBad("removed.json is missing")
        self.write("removed.json", "{oops")
        self.assertBad("removed.json is not valid JSON")
        self.write("removed.json", "{}\n")
        self.assertBad("removed.json must be a JSON list")

    def test_an_entry_has_an_id_and_a_reason(self):
        for entry in ("demo", {"id": "demo"}, {"reason": "x"}, {"id": "demo", "reason": "x", "by": "me"}):
            with self.subTest(entry=entry):
                self.write("removed.json", json.dumps([entry]))
                self.assertBad("removed.json, entry 1", '"id" and "reason"')
        self.write("removed.json", json.dumps([{"id": "Not An Id", "reason": "x"}]))
        self.assertBad("removed.json, entry 1", "is not a pack id")

    def test_reason_is_1_to_200_plain_characters(self):
        for reason in ("", "r" * 201, "one\ntwo", 5):
            with self.subTest(reason=reason):
                self.write("removed.json", json.dumps([{"id": "demo", "reason": reason}]))
                self.assertBad("removed.json, entry 1", '"reason"')
        self.write("removed.json", json.dumps([{"id": "demo", "reason": "r" * 200}]))
        self.assertGood()

    def test_a_removed_pack_may_not_be_a_folder(self):
        self.pack()
        self.write("removed.json", json.dumps([{"id": "demo", "reason": "It stopped working."}]))
        self.assertBad("The pack demo is in removed.json and is also a folder")

    def test_a_pack_is_removed_once(self):
        self.write("removed.json", json.dumps([{"id": "demo", "reason": "a"}, {"id": "demo", "reason": "b"}]))
        self.assertBad("demo is in removed.json twice")

    def test_removed_packs_are_in_the_index(self):
        self.pack()
        self.write("removed.json", json.dumps([{"id": "zz", "reason": "Broken."}, {"id": "old", "reason": "Harmful."}]))
        index, errors = make_index.build(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(index["removed"], [{"id": "old", "reason": "Harmful."}, {"id": "zz", "reason": "Broken."}])


class ListLimitsTest(ListCase):
    def test_the_list_has_at_most_2000_packs(self):
        make_index.MAX_PACKS = 3
        self.addCleanup(setattr, make_index, "MAX_PACKS", 2000)
        for n in range(3):
            self.pack(f"pack-{n}")
        self.assertGood()
        self.pack("pack-3")
        self.assertBad("The list has 4 packs", "at most 3")

    def test_the_limits_are_the_ones_the_app_has(self):
        self.assertEqual((make_index.MAX_PACKS, make_index.MAX_INDEX_BYTES, make_index.MAX_NEEDS_CHAIN,
                          make_index.MAX_LIST, make_index.MAX_PATH), (2000, 2 * 1024 * 1024, 20, 50, 400))

    def test_index_json_has_at_most_2_mib(self):
        self.pack()
        size = len(make_index.render(make_index.build(self.root)[0]))
        make_index.MAX_INDEX_BYTES = size
        self.addCleanup(setattr, make_index, "MAX_INDEX_BYTES", 2 * 1024 * 1024)
        self.assertGood()
        make_index.MAX_INDEX_BYTES = size - 1
        self.assertBad("index.json would take", "The app reads at most")


class ReservedTest(ListCase):
    def test_reserved_txt_must_be_there(self):
        (self.root / "reserved.txt").unlink()
        self.assertBad("reserved.txt is missing")

    def test_a_line_must_be_an_id(self):
        self.write("reserved.txt", "# comment\n\nblender\nNot An Id\n")
        self.assertBad("reserved.txt, line 4")


class IndexTest(ListCase):
    def test_the_index_has_the_fixed_format(self):
        self.pack("zeta", good_pack("zeta", name="Zeta", needs=["alpha", "gimp"], tested=True, size_mb=12,
                                    apps=[{"name": "Zeta", "command": "zeta", "window": "Zeta"},
                                          {"name": "Zeta tool", "command": "zt", "check": "zt -V"}]))
        self.pack("alpha", good_pack("alpha", name="Alpha"))
        self.write("packs/alpha/home/.config/alpha/alpha.conf", "updates=off\n")
        self.write("packs/alpha/Notes.md", "A note.\n")
        self.write("removed.json", json.dumps([{"id": "gone", "reason": "It did harm."}]))
        index, errors = make_index.build(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(list(index), ["format", "packs", "removed"])
        self.assertEqual(index["format"], 1)
        self.assertEqual([p["id"] for p in index["packs"]], ["alpha", "zeta"])
        alpha, zeta = index["packs"]
        self.assertEqual(list(alpha), ["id", "name", "summary", "category", "version", "size_mb", "licence",
                                       "source", "author", "tested", "needs", "apps", "files"])
        self.assertEqual([f["path"] for f in alpha["files"]],
                         ["Notes.md", "home/.config/alpha/alpha.conf", "install.sh", "pack.json"])
        # a pack that names its project on GitHub has it in the list, after its author
        self.pack("zeta", good_pack("zeta", name="Zeta", github="octo-cat/zeta"))
        starred = make_index.build(self.root)[0]["packs"][1]
        self.assertEqual(starred["github"], "octo-cat/zeta")
        self.assertEqual(list(starred)[8:10], ["author", "github"])
        for entry in alpha["files"]:
            data = (self.root / "packs/alpha" / entry["path"]).read_bytes()
            self.assertEqual(list(entry), ["path", "sha256", "size"])
            self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(entry["size"], len(data))
        self.assertEqual({k: v for k, v in zeta.items() if k != "files"}, {
            "id": "zeta", "name": "Zeta", "summary": "A demo program.", "category": "Web and code", "version": "1.0",
            "size_mb": 12, "licence": "MIT", "source": "Debian 13 (deb.debian.org)", "author": "octo-cat",
            "tested": True, "needs": ["alpha", "gimp"], "apps": ["Zeta", "Zeta tool"]})
        self.assertEqual(index["removed"], [{"id": "gone", "reason": "It did harm."}])

    def test_the_text_is_stable(self):
        self.pack("bb", good_pack("bb", name="Caf\u00e9"))
        self.pack("aa", good_pack("aa"))
        text = make_index.render(make_index.build(self.root)[0])
        self.assertEqual(text, make_index.render(make_index.build(self.root)[0]))
        self.assertTrue(text.startswith(b'{\n  "format": 1,\n  "packs": [\n    {\n      "id": "aa",\n'))
        self.assertTrue(text.endswith(b"\n}\n") and not text.endswith(b"\n\n"))
        self.assertNotIn(b"\r", text)
        self.assertEqual(json.loads(text), make_index.build(self.root)[0])

    def test_writing_and_checking(self):
        self.pack()
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("index.json is out of date", out)
        self.assertFalse((self.root / "index.json").exists(), "--check wrote a file")

        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        written = (self.root / "index.json").read_bytes()
        self.assertEqual(written, make_index.render(make_index.build(self.root)[0]))
        code, out = self.run_main("--check")
        self.assertEqual(code, 0, out)

    def test_check_finds_a_stale_index(self):
        self.pack()
        self.assertEqual(self.run_main()[0], 0)
        before = (self.root / "index.json").read_bytes()
        changes = {
            "a file of a pack changed": lambda: self.pack("demo", install=GOOD_INSTALL + "\n"),
            "a pack was added": lambda: self.pack("other"),
            "a pack was removed": lambda: (shutil.rmtree(self.root / "packs/demo"), shutil.rmtree(self.root / "packs/other"),
                                           self.write("removed.json", json.dumps([{"id": "demo", "reason": "Gone."}]))),
            "index.json was edited by hand": lambda: (self.root / "index.json").write_bytes(before + b"\n"),
        }
        for what, change in changes.items():
            with self.subTest(what=what):
                change()
                code, out = self.run_main("--check")
                self.assertEqual(code, 1)
                self.assertIn("index.json is out of date", out)
        self.assertEqual((self.root / "index.json").read_bytes(), before + b"\n", "--check changed index.json")

    def test_a_wrong_pack_stops_both_modes(self):
        self.pack()
        self.assertEqual(self.run_main()[0], 0)
        before = (self.root / "index.json").read_bytes()
        self.pack("other", good_pack("other", name=""))
        for args in ((), ("--check",)):
            with self.subTest(args=args):
                code, out = self.run_main(*args)
                self.assertEqual(code, 1)
                self.assertIn("Pack other", out)
                self.assertEqual((self.root / "index.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
