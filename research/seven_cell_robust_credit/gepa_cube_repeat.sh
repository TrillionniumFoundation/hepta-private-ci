#!/usr/bin/env bash
set -euo pipefail
# Use the private work directory produced by gepa_repeat.sh.
umask 077
work=$1
new=$2
mkdir "$new"
python3 -B -S gepa_boxes.py "$work" | cmp - gepa_boxes.json
g++ -O3 -Wall -Wextra -Werror -std=c++20 gepa_cube.cpp -o "$new/gepa_cube"
python3 -B -S gepa_cube.py "$work" "$new/gepa_cube" | cmp - gepa_cube.json
python3 -B -S cube_make.py "$work" "$new/cube_job.py"
python3 -B cube_review.py "$work" "$new/cube_job.py" | cmp - cube_numpy.json
if [[ -n ${3:-} ]]; then
    python3 -B cube_review.py "$work" "$new/cube_job.py" "$3" | cmp - cube_numpy.json
fi
