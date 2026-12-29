#!/bin/bash
# Taskwarrior: A to-do list in the terminal, for an agent to track its own work.
. /packs/lib.sh

apt_install taskwarrior

pack_done "$(apt_version taskwarrior)"
