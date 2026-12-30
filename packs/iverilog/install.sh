#!/bin/bash
# Icarus Verilog: Simulates chip designs written in Verilog. Its wave files open in GTKWave.
. /packs/lib.sh

apt_install iverilog

pack_done "$(apt_version iverilog)"
