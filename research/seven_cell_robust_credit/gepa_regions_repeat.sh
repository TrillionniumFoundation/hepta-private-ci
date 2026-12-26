#!/usr/bin/env bash
set -euo pipefail
# First run gepa_repeat.sh. Leave the generated A and C inputs unmodified.
gepa=$1
work=$2
export PYTHONHASHSEED=0
python3 -B -S gepa_regions.py solve "$work/A.json" "$work/regions.json"
python3 -B -S gepa_regions.py check "$gepa" "$work/image" "$work/A.json" "$work/regions.json" | cmp - gepa_region_check.json
python3 -B -S gepa_region_report.py "$work/image" "$work" | cmp - gepa_region_report.json
