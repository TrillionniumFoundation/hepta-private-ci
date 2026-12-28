# Fixed-profile HIA Bayes verification

This directory supplies two different forms of evidence for the frozen Q24
Bayes kernel. `exhaustive_native.py` executes every admitted input of the pinned
ELF against an independent u128 oracle. `global_bound.py` derives an exact
rational, arbitrary-history probability-error bound for the declared integer
source semantics relative to the pinned real-valued event law.

Run from the repository root. The first command requires Linux x86_64, a C11
compiler with u128 support, and a Python interpreter exposing the actual memfd
sealing constants. In the retained environment, `/usr/bin/python3` satisfies
those requirements. An output directory must be fresh.

```bash
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.bayes_analysis.exhaustive_native \
  --bundle research/hcsn_direct_programmed_20261227/r2/dynamics/hia_bayes/bundle_v1 \
  --binding-sha256 8ab3564fba24848d5dbf55d065f997ab28c4d336a00538c247221a567aec65b6 \
  --output /tmp/hcsn-bayes-exhaustive-fresh
```

The mathematical bound requires Python with NumPy; all acceptance arithmetic
after reading the FP64 tensors uses `fractions.Fraction`. It also runs under
Python `-O` without disabling its checks.

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -O -m tools.hcsn.direct_programmed_stem_20261227.r2.bayes_analysis.global_bound \
  --bundle research/hcsn_direct_programmed_20261227/r2/dynamics/hia_bayes/bundle_v1 \
  --state-weights research/hcsn_direct_programmed_20261227/r2/dynamics/qualification_v1/model_base/state_weights.npz \
  --output /tmp/hcsn-bayes-global-bound.json
```

The proof, original environment failure, successful native execution, independent
coverage review, source identities and numerical report are retained under
`research/hcsn_direct_programmed_20261227/r2/bayes_analysis/`.

The reported probability bound applies to the same realized action/observation
history with fixed positive event matrices. It does not cover changed physical
laws, counterfactual feedback trajectories, dense FP32 feature reconstruction,
or arbitrary policy-table rounding. Installed Safe Core lowering remains
unsupported for this kernel's checked multiplication operation.
