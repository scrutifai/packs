#!/bin/bash
# Gantt board: A project board with a Gantt chart for a job that is split into tasks, kept by simple commands.
. /packs/lib.sh

# The tool is one Python file in this pack: gantt.py. It draws the board in LibreOffice Calc and writes the record
# of the job as an Excel file with openpyxl. Both are in the base image, so nothing is downloaded.
#
# A newer base image has the tool already, as /usr/local/bin/gantt. Then the newer of the two stays, with its
# notes: a pack that is older than the image never puts an older tool in its place.
new=$(python3 "$PACK_DIR/gantt.py" --version | cut -d' ' -f2)
old=$(gantt --version 2>/dev/null | cut -d' ' -f2 || true)
[ -n "$new" ] || die "gantt.py did not give its version"
if [ -z "$old" ] || [ "$(printf '%s\n%s\n' "$old" "$new" | sort -V | tail -n 1)" != "$old" ]; then
    install -m 755 "$PACK_DIR/gantt.py" /usr/local/bin/gantt
    mkdir -p /knowledge/gantt
    cp "$PACK_DIR"/notes/*.md /knowledge/gantt/
    echo "gantt: installed version $new${old:+ (the image had $old)}"
else
    echo "gantt: the image has version $old, which is not older than this pack's $new. It stays."
fi

pack_done "$(gantt --version | cut -d' ' -f2)"
