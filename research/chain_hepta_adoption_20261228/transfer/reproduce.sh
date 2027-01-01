#!/bin/sh
# Run from the fixed Hepta source root. Use fresh absolute output paths.
set -eu
umask 077
: "${HAR_RUN:?absolute run root containing data and run}"
: "${DSADS_ZIP:?absolute UCI archive path}"
: "${MHEALTH_ZIP:?absolute UCI archive path}"
: "${OUT:?absolute new directory}"
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
mkdir "$OUT"
pin_file() {
    sha256sum "$1" | cut -c1-64
}
test "$(pin_file "$DSADS_ZIP")" = f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e
test "$(pin_file "$MHEALTH_ZIP")" = 16ad0ce709f3f00df18f348610d15bce0884b79e2143f57f446493673f02b8e0
for dataset in dsads mhealth; do
    d="$OUT/$dataset"
    mkdir "$d"
    for file in PLAN_ZH.md prepare.py review.py transfer.py; do
        cp "$here/$dataset/$file" "$d/"
    done
    archive="$DSADS_ZIP"
    [ "$dataset" = dsads ] || archive="$MHEALTH_ZIP"
    (cd "$d" && python3 -IB prepare.py "$archive")
    python3 -sB - "$d" "$HAR_RUN" fit < "$d/transfer.py"
    step=fit
    [ "$dataset" = dsads ] || step=select
    python3 -IB "$d/review.py" "$d" "$HAR_RUN" "$step" > "$d/selection.json"
    sha256sum "$d/study/frozen.json" "$d/selection.json"
    if [ "$dataset" = mhealth ]; then
        sha256sum "$d/study/choices.json"
        python3 -IB "$d/review.py" "$d" "$HAR_RUN" review | cmp - "$d/selection.json"
    fi
    python3 -sB - "$d" "$HAR_RUN" test < "$d/transfer.py"
    python3 -IB "$d/review.py" "$d" "$HAR_RUN" test > "$d/review.json"
done
d="$OUT/dsads"
python3 -ISB "$here/dsads/repin.py" "$d" "$(pin_file "$d/study/frozen.json")" "$(pin_file "$d/study/evaluation.json")"
cp "$here/dsads/mix/DESIGN_ZH.md" "$here/dsads/mix/costs.py" "$d/mix/"
python3 -IB "$d/mix/subsets.py" "$d" select
python3 -IB "$d/mix/subsets.py" "$d" report
python3 -ISB "$here/dsads/repin.py" "$d" "$(pin_file "$d/mix/results.json")"
mkdir "$d/mix/timing"
for pair in 0 1 2 3; do
    case "$pair" in
        0|2) methods="gru_initial mean_8" ;;
        1|3) methods="mean_8 gru_initial" ;;
    esac
    for method in $methods; do
        python3 -sB - "$d" "$HAR_RUN" "$method" "${pair}_$method.json" < "$d/mix/measure.py"
    done
done
python3 -IB "$d/mix/costs.py" "$d" > "$d/mix/costs.json"
