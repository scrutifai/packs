#!/bin/bash
# Calibre: Makes, converts and organises e-books: EPUB, MOBI, PDF, Word and more.
. /packs/lib.sh

apt_install calibre

pack_done "$(apt_version calibre)"
