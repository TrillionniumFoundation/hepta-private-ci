# Finite-horizon raw-channel identification

This module implements a directly invertible subdomain of the zero-drift affine
renewal neuron. Known horizon and reset distance, a point-mass initial form,
and refractory time in `[T/2,T)` allow the raw call/risk/count/rate channels to
identify initial margin, diffusion, refractory time and gain.

- [Derivation, image conditions and LayerNorm ambiguity](THEORY_ZH.md)
- [Independent pre-execution review](INDEPENDENT_REVIEW_ZH.md)
- [Frozen protocol](protocol_v1.json) and [source identities](FROZEN_SOURCES.json)
- [Retained first-run results and scope](RESULTS_ZH.md)
- [Independent raw-arithmetic review](INDEPENDENT_RAW_REVIEW_ZH.md) and [machine-readable review](RAW_REVIEW.json)

Reproduction uses a new empty output path; importing the implementation does
not run the qualification. The recorded run is not repeated for validation.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python research/hcsn_continuation_20261218/affine_identification/qualify.py --protocol research/hcsn_continuation_20261218/affine_identification/protocol_v1.json --output /tmp/hcsn-affine-identification-reproduction
```

The inverse requires raw internal channel targets. It does not infer hidden
targets from activity labels, undo LayerNorm, or replace representation learning.
