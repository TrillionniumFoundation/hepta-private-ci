#!/usr/bin/env bash
# Run after the registered training and calibration artifacts have been reproduced.
set -euo pipefail
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 nine_lock.py
case "$1" in
    forecast)
        python3 syntax_eval.py baseline test
        python3 syntax_eval.py evaluate test
        ;;
    filtered)
        python3 filtered_live.py test "$DEBIT"
        python3 filtered_eval.py test
        python3 -c 'import verify_filtered as f; f.verify("test")'
        python3 shield_live.py test "$DEBIT"
        python3 -c 'import verify_shield as f; f.verify("test")'
        ;;
    exchange)
        python3 exchange_live.py test "$DEBIT" "$CIRCULATE"
        ;;
    value)
        python3 exchange_eval.py test
        python3 exchange_margins.py test
        python3 verify_exchange.py test
        ;;
    gates)
        python3 switching_live.py test "$DEBIT" "$CIRCULATE"
        python3 switching_eval.py test
        python3 verify_switching.py test
        python3 cushion_live.py test "$DEBIT" "$CIRCULATE"
        python3 verify_cushion.py test
        ;;
    messages)
        python3 boundary_live.py test "$DEBIT" "$CIRCULATE"
        python3 boundary_eval.py test
        python3 verify_boundary.py test
        ;;
    decide)
        python3 nine_eval.py test
        python3 verify_nine.py test
        ;;
    *) exit 2 ;;
esac
python3 nine_lock.py
