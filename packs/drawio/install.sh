#!/bin/bash
# draw.io: Draws flowcharts, system diagrams and organisation charts, and exports them as pictures or PDF.
. /packs/lib.sh

# The sha256 is the one the project publishes in Files-SHA256-Hashes.txt of release v33.0.9.
fetch drawio deb 906389db3214e431909eff8b882f06cbd28df363fecc77def066b6ce0f4ca8de \
    https://github.com/jgraph/drawio-desktop/releases/download/v33.0.9/drawio-amd64-33.0.9.deb

# Its own sandbox cannot start inside a computer (no new privileges). DRAWIO_DISABLE_UPDATE turns off the daily
# look for a new version, which is the program's only use of the internet.
cat > /usr/local/bin/drawio <<'SH'
#!/bin/sh
export DRAWIO_DISABLE_UPDATE=true
exec /opt/drawio/drawio --no-sandbox "$@"
SH
chmod 755 /usr/local/bin/drawio

pack_done
