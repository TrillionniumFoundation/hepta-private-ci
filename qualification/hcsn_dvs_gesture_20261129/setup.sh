#!/usr/bin/env bash
set -eu
mkdir -p hepta_spiking work
fetch() {
  gh api -H 'Accept: application/vnd.github.raw+json' "repos/${GITHUB_REPOSITORY}/contents/$1?ref=$2" > "$3"
}
for n in __init__.py pricing.py network.py; do
  fetch "qualification/hcsn-reference/hepta_spiking/$n" 896a2432ce7170cdd6ee2c39be4b830d3f83ae61 "hepta_spiking/$n"
done
fetch qualification/hcsn_time_consistency_20261129/torch_fv.py 2715eca9c45f9f53c4e8b17c0fb07d55fbc29dff work/torch_fv.py
for n in literal_fv.py put_pricing.py; do
  fetch "qualification/hcsn_literal_put_20261129/$n" "$GITHUB_SHA" "work/$n"
done
for n in prepare.py study.py PROTOCOL.md; do
  fetch "qualification/hcsn_dvs_gesture_20261129/$n" "$GITHUB_SHA" "work/$n"
done
python -m pip install -q numpy==2.2.6 scipy==1.15.3
python -m pip install -q torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
