#!/usr/bin/env bash
# Execute in this directory with absolute paths from the prior independent builds.
set -euo pipefail
ett=$1
nab=$2
stack=$3
credit=$4
station=$5
traffic=$6
branch=$7
pending=$8
overlap=$9
work=${10}
mkdir -m 700 "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
for group in warm realTraffic realAdExchange realAWSCloudwatch realTweets; do
    data=$nab
    if test "$group" = warm; then data=$ett; fi
    folder="$work/$group"
    python3 -B transfer_stream.py "$group" "$data" "$folder" "$stack" "$credit" \
        "$station/kernel" "$traffic/kernel" "$station/train" "$branch/kernel" "$pending/kernel" \
        > "$folder.json"
    cmp "$folder.json" "transfer_stream_$group.json"
    python3 -B transfer_judge.py "$group" "$data" "$station/train" "$folder" "$overlap/kernel" \
        "$folder.json" | cmp - "transfer_judge_$group.json"
    printf '%s verified\n' "$group"
done
