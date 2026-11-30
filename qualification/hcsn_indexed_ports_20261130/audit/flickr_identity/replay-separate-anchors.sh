#!/bin/sh
set -eu
DATA=$(cd "$1" && pwd)
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
for side in 0 1
do
    run="$DATA/independent-seed-$side"
    mkdir -p "$run"
    for input in original-panel.npz Flickr8k_text.zip
    do
        if [ ! -e "$run/$input" ]; then ln -s "$DATA/$input" "$run/$input"; fi
        cmp "$run/$input" "$DATA/$input"
    done
    python "$HERE/restore_exact_pairs.py" "$run" --seed-partition "$side"
done
