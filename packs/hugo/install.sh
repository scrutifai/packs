#!/bin/bash
# Hugo: Builds a whole website from plain text files: pages, blog posts and menus become ready HTML.
. /packs/lib.sh

apt_install hugo

pack_done "$(apt_version hugo)"
