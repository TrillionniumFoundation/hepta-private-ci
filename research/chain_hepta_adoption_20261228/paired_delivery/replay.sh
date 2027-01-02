#!/bin/sh
# Build in a scratch directory outside the two source trees as described in README.md.
set -eu
umask 077
: "${HEPTA:?absolute Hepta source root}"
: "${PYTHON:?absolute Python interpreter path}"
: "${HAR_RUN:?absolute source run root}"
: "${DSADS:?absolute DSADS study root}"
: "${MHEALTH:?absolute MHEALTH study root}"
: "${PAIR_OUT:?absolute fresh private directory}"
mkdir "$PAIR_OUT"
work="$PAIR_OUT/run"
mkdir "$work"
bin="$PWD/target/debug/cell-readout-trial"
OPENBLAS_NUM_THREADS=1 "$PYTHON" -IB stage.py "$PAIR_OUT/inputs" "$HAR_RUN" "$DSADS" "$MHEALTH"
cp "$PAIR_OUT/inputs/catalog.json" "$work/pins.json"
pin=$(sha256sum "$work/pins.json" |cut -c1-64)
printf '%s\n' "$pin"
run_pair() {
    bwrap --die-with-parent --unshare-net --ro-bind / / --proc /proc --dev /dev --tmpfs /tmp \
        --ro-bind "$PAIR_OUT/inputs" "$PAIR_OUT/inputs" \
        --bind "$work" "$work" --chdir "$work" --clearenv --setenv HOME /tmp \
        --setenv PATH /usr/bin:/bin --setenv LANG C.UTF-8 --setenv PYTHONDONTWRITEBYTECODE 1 \
        --setenv OPENBLAS_NUM_THREADS 1 --setenv MKL_NUM_THREADS 2 --setenv OMP_NUM_THREADS 2 \
        -- "$bin" "$@"
}
run_pair catalog "$pin" "$PAIR_OUT/inputs" > "$work/catalog.json" 2> "$work/setup.log"
for phase in evaluate reopen; do
    run_pair "$phase" "$pin" "$PYTHON" "$HEPTA" "$DSADS" "$MHEALTH" > "$work/$phase.json" 2> "$work/$phase.log"
done
"$PYTHON" -ISB audit.py "$work" > "$PAIR_OUT/summary.json"
cat "$PAIR_OUT/summary.json"
