# ALTER official mathematical example: corroborating check

The files here are the original MIT-licensed example and supporting modules from [lzrbit/ALTER](https://github.com/lzrbit/ALTER), verified against the Git blob identities in `SOURCE_MANIFEST.json`. The original license is retained.

The executed example is `examples/minimal_ridge.py`; output is recorded in `run.txt`. It checks the dense/rank-constrained solution identity, residuals, guard monotonicity, generalized-eigenvalue ridge path, zero-space behavior and RegMean equivalence on small synthetic matrices. No Hepta checkpoint, downstream reward or robotics benchmark is evaluated by this example.

The main workstream had already reproduced this mathematical core. This independent run is corroborating evidence and is not counted as another new method reproduction. The source is included so the exact validation scope is reviewable.
