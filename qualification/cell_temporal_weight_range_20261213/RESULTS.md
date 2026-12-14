# Finite-weight and logit-range follow-up

This is a separate follow-up to `cell_temporal_numerics_20261213`; that directory
and its original evidence remain unchanged. Baseline commit:
`0f7e6e512b94cf93273180b5d02c8756b3315341`. Corrected code commit:
`44c0cc90f795418487a8825b22137dee23bc8e5c`.

Independent review identified two further numerical edge cases, reproduced on
the baseline before changing code:

1. For logits `[[2,0],[2,0]]` and respective single allowed labels 0 and 1,
   sample weights `[1,1]` produce loss `1.1269280110429727`. Weights
   `[1e308,1e308]` are individually finite but their sum overflows. The baseline
   silently returned zero loss and zero gradients after normalization.
2. For finite logits `[1e308,-1e308]` and only the second category allowed,
   common-shift subtraction overflowed, producing infinite loss and gradient
   `[1,nan]` under default NumPy handling.

The correction divides weights by their positive maximum before summation,
preserving their relative contribution without an overflowing total. A common
logit shift whose differences exceed finite float64 representation now raises
an explicit `ValueError`. A large shared offset with finite differences remains
valid; two identical `1e308` logits still yield `log(2)` and `[-0.5,0.5]`.

Two added test methods cover proportionally scaled finite weights from
`1e-308` to `4e307`, an independent 800-digit oracle, three allowed-mask variants
of the unrepresentable range, and the valid common-offset case. Before the
correction the two methods recorded four failing subcases (NumPy floating-point
exceptions under the tests' strict error mode).

The targeted PRED-1 plus temporal numerical suite passed **14 tests** on clean
commit `44c0cc9`, with unchanged before/after tree identity. The complete explicit
four-module suite and workflow now contain **25 tests**, but this follow-up did
not rerun the owner/closure suite. Its earlier 23-test and complete closure
results remain attached to their original commit, not relabeled as this one.
No new scientific task comparison, throughput or RSI benefit is claimed.

`CLEAN_SOURCE_EXECUTION.json` records the local exact-commit run, with no GitHub
run ID. `RAW_TEST_LOGS.tar.xz` retains baseline failures, the first corrected run,
and the exact execution-record log. `SOURCE_IDENTITIES.json` and `MANIFEST.json`
bind source and evidence bytes. The evidence is local CPU execution, not a claim
that GitHub Actions, Colab or Kaggle has run this revision.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts \
  python3 -B -m unittest hepta_pred1.test_models \
  hepta_cells.test_temporal_numerics -v
```
