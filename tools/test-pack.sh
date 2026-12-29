#!/bin/bash
# Build a test image with one pack of this list on the ScrutifAI base image, then start the pack's programs in a
# computer with no network. For people who write packs, and for the automatic check of a pull request.
# Needs Docker and Python 3. Run it from the repository root:
#
#   LIB_DIR=<folder> bash tools/test-pack.sh taskwarrior
#   KEEP=1 LIB_DIR=<folder> bash tools/test-pack.sh taskwarrior    keep the image afterwards
#
# LIB_DIR is a folder that holds lib.sh and finish.sh. They are not in this repository: they are part of ScrutifAI
# (images/packs/ in the ScrutifAI repository). If you have that repository on your PC, LIB_DIR is its images/packs
# folder. A pack that needs one of ScrutifAI's own packs finds that pack in LIB_DIR too.
# BASE is the base image (default: the one ScrutifAI publishes).
#
# It does what ScrutifAI's own images/packs/test-pack.sh does: it builds the image the way a PC builds its own
# desktop image, with a throwaway certificate made inside a container, then runs the image's own test for the
# packs under the options a computer runs with (read-only system, user 1000, no network). The test starts every
# program in "apps": one with a "window" must show its window, one with a "check" must answer.
# The last lines give the pack's version and the disk space it added: put those in pack.json as version and
# size_mb, and set "tested": true.
set -euo pipefail
export MSYS_NO_PATHCONV=1  # Git Bash on Windows must not rewrite the /paths given to docker
id=${1:?give a pack id, for example: bash tools/test-pack.sh taskwarrior}
base=${BASE:-ghcr.io/scrutifai/scrutifai-desktop-base:0.3.2}
lib=${LIB_DIR:?set LIB_DIR to the folder that holds lib.sh and finish.sh (see the top of this file)}
root=$(cd "$(dirname "$0")/.." && pwd)
command -v cygpath >/dev/null && root=$(cygpath -m "$root") && lib=$(cygpath -m "$lib")
python=$(command -v python3 || command -v python)
image=${IMAGE:-scrutifai-community-pack-test:$id}

# Checked before either is used in a path or in the Dockerfile.
[[ $id =~ ^[a-z0-9][a-z0-9-]{0,39}$ ]] || { echo "'$id' is not a pack id" >&2; exit 2; }
[[ $base =~ ^[a-z0-9][a-z0-9._/:@-]{0,199}$ ]] || { echo "BASE is not a valid image name" >&2; exit 2; }
[ -f "$root/packs/$id/install.sh" ] || { echo "there is no pack packs/$id" >&2; exit 2; }
for file in lib.sh finish.sh; do
    [ -f "$lib/$file" ] || { echo "LIB_DIR ($lib) has no $file" >&2; exit 2; }
done

# The pack and the packs it needs, each after the packs it needs: one "id<TAB>folder" line per pack. A pack is
# looked for in this list first, then among ScrutifAI's own packs in LIB_DIR.
order=$("$python" - "$root/packs" "$lib" "$id" <<'EOF'
import json, os, re, sys
here, lib, first = sys.argv[1:4]
sys.stdout.reconfigure(newline="\n")
order = []

def place(pack_id, trail):
    if not isinstance(pack_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", pack_id):
        sys.exit(f"{str(pack_id)[:40]!r} is not a pack id")
    if pack_id in trail:
        sys.exit(f"the packs {', '.join(trail)} need each other in a circle")
    if any(pack_id == placed for placed, _ in order):
        return
    for folder in (os.path.join(here, pack_id), os.path.join(lib, pack_id)):
        if os.path.isfile(os.path.join(folder, "pack.json")) and os.path.isfile(os.path.join(folder, "install.sh")):
            break
    else:
        sys.exit(f"the pack {pack_id} is not in packs/ and not in LIB_DIR. To test a pack that needs one of "
                 "ScrutifAI's own packs, LIB_DIR must be the images/packs folder of the ScrutifAI repository.")
    with open(os.path.join(folder, "pack.json"), encoding="utf-8") as f:
        needs = json.load(f).get("needs", [])
    for need in sorted(needs):
        place(need, trail + (pack_id,))
    order.append((pack_id, folder))

place(first, ())
for pack_id, folder in order:
    print(f"{pack_id}\t{folder}")
EOF
)

# The build folder, laid out as on a PC: Dockerfile, proxy-ca.crt and packs/ (lib.sh, finish.sh, one folder per pack).
work=$(mktemp -d)
command -v cygpath >/dev/null && work=$(cygpath -m "$work")
trap 'rm -rf "$work"' EXIT
mkdir "$work/packs"
cp "$lib/lib.sh" "$lib/finish.sh" "$work/packs/"
ids=()
while IFS=$'\t' read -r pack folder; do
    cp -r "$folder" "$work/packs/$pack"
    ids+=("$pack")
done <<< "$order"

# The Dockerfile has the same steps as the one a PC writes for its own image. The certificate step and the last
# lines are copies of images/local/certificate.dockerfile and images/local/finish.dockerfile in the ScrutifAI
# repository.
{
    echo "# ScrutifAI made this file for this PC's own desktop image. It is written again at every build."
    echo "FROM $base"
    cat <<'EOF'
USER root
COPY proxy-ca.crt /usr/local/share/ca-certificates/scrutifai-egress.crt
RUN ! grep -q "PRIVATE KEY" /usr/local/share/ca-certificates/scrutifai-egress.crt \
    && openssl x509 -in /usr/local/share/ca-certificates/scrutifai-egress.crt -noout \
    && chmod 644 /usr/local/share/ca-certificates/scrutifai-egress.crt \
    && update-ca-certificates \
    && certutil -d sql:/opt/desk/home-skel/.pki/nssdb -A -t "C,," -n scrutifai-egress \
        -i /usr/local/share/ca-certificates/scrutifai-egress.crt \
    && certutil -d sql:/opt/desk/home-skel/.pki/nssdb -L -n scrutifai-egress > /dev/null \
    && chmod -R a+rX /opt/desk/home-skel/.pki
ENV NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/scrutifai-egress.crt
EOF
    for pack in "${ids[@]}"; do
        echo "# pack: $pack"
        echo "RUN --mount=type=bind,source=packs/lib.sh,target=/packs/lib.sh --mount=type=bind,source=packs/$pack,target=/packs/$pack --mount=type=cache,target=/cache bash /packs/$pack/install.sh"
    done
    echo "# what this computer has"
    echo "RUN --mount=type=bind,source=packs/finish.sh,target=/packs/finish.sh bash /packs/finish.sh ${ids[*]}"
    cat <<'EOF'
ENV HTTP_PROXY=http://scrutifai-egress:8080 \
    HTTPS_PROXY=http://scrutifai-egress:8080 \
    http_proxy=http://scrutifai-egress:8080 \
    https_proxy=http://scrutifai-egress:8080 \
    NO_PROXY=localhost,127.0.0.1,::1 \
    no_proxy=localhost,127.0.0.1,::1
USER agent
WORKDIR /home/agent
EOF
} > "$work/Dockerfile"

# A certificate for this test only. Its key is written to /dev/null inside the container and never exists outside.
docker run --rm --entrypoint openssl "$base" req -x509 -newkey rsa:2048 -nodes -keyout /dev/null \
    -subj "/CN=pack test, throwaway" -days 2 2>/dev/null > "$work/proxy-ca.crt"

docker build --progress=plain -t "$image" "$work"

# The programs start in a computer with no network, a read-only system and user 1000.
code=0
docker run --rm --read-only --user 1000:1000 --network none --security-opt no-new-privileges --pids-limit 4096 \
    --shm-size=2g --tmpfs /tmp:rw,noexec,size=2g --tmpfs /home/agent:rw,noexec,size=8g,uid=1000 \
    "$image" bash /opt/desk/smoke.sh app-list packs || code=$?
docker run --rm --network none --entrypoint python3 "$image" -c 'import json
for p in json.load(open("/etc/scrutifai/packs.json"))["packs"]:
    print("%s: version %s, %s MB" % (p["id"], p["version"], p["installed_mb"]))'
[ "${KEEP:-}" = 1 ] || docker image rm "$image" >/dev/null
if [ "$code" -ne 0 ]; then echo "$code check(s) failed"; else echo "all checks passed"; fi
exit "$code"
