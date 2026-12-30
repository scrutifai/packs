#!/bin/bash
# LilyPond: Writes sheet music from a text file and gives a printable PDF and a MIDI file.
. /packs/lib.sh

apt_install lilypond

pack_done "$(apt_version lilypond)"
