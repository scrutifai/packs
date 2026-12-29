**Pack id:**

**What the program is, in one sentence:**

**Licence of the program:**

Checklist for a new pack:

- [ ] The pull request changes only `packs/<id>/` and `index.json`.
- [ ] `pack.json` is filled in, and `author` is my GitHub login.
- [ ] `install.sh` starts with `. /packs/lib.sh` and ends with `pack_done`.
- [ ] Every download uses `apt_install`, `apt_install_backports`, `apt_key` or `fetch`, and every `fetch` and
      `apt_key` names a sha256 and an `https://` address.
- [ ] The program downloads from Debian or from its maker's own site.
- [ ] I ran `python tools/make_index.py` and committed `index.json`.
- [ ] I tested the pack with `tools/test-pack.sh`, or `"tested"` is `false`.
- [ ] I state that the licence above is the program's licence and that I have the right to share this pack.

I understand that a maintainer may remove the pack at any time.
