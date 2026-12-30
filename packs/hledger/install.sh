#!/bin/bash
# hledger: Keeps the books in a plain text file and prints balance sheets and income statements from it.
. /packs/lib.sh

apt_install hledger

pack_done "$(apt_version hledger)"
