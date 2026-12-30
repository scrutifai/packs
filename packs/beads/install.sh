#!/bin/bash
# Beads: An issue tracker made for AI agents: they write tasks down, link them and hand them to each other.
. /packs/lib.sh

# The sha256 is the one the project publishes in checksums.txt of release v1.5.0.
fetch beads tar a228b6b53687bc4cf20b4af9b6519d8dec2e0032ca22715f6f9a1a0bdcccaffb \
    https://github.com/gastownhall/beads/releases/download/v1.5.0/beads_1.5.0_linux_amd64.tar.gz
launcher bd /opt/beads/bd

pack_done
