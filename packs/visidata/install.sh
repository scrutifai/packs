#!/bin/bash
# VisiData: A terminal tool to look through tables and CSV files.
. /packs/lib.sh

apt_install visidata

# The vd command of the Debian 13 package fails to start (it calls
# visidata.main.vd_cli, and visidata.main is a function there). This one
# starts the same program through its module and comes first on the PATH.
launcher vd /usr/bin/python3 -m visidata

pack_done "$(apt_version visidata)"
