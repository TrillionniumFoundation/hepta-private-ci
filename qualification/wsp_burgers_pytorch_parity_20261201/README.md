# Original-framework check for the independent HypoLoop Burgers replay

This is one bounded CPU forward-validation job on the author's five public
checkpoints. The HeptaRuntime Colab/Kaggle path was preferred first; its last
submission timed out without an acceptance identity and remains UNKNOWN. This
independent GitHub Actions job does not replay that provider operation or claim
it completed. It resolves a different concrete risk: whether the NumPy/SciPy
replay agrees with the pinned original PDEBench PyTorch forward.

All 184 inputs are compared for each of five checkpoints. The public E metric
is computed on its 64 previously observed examples. Tolerances, source hashes,
checkpoint archive hash, and resource bounds are fixed in PROTOCOL.json before
the original-framework execution. The original module is fetched at an immutable
commit and hash checked. The exact author weights load strictly. There are no
optimizer steps, new agent editing calls, private market inputs or new quality
holdouts. A tolerance pass does not mean bitwise identity or training replication.

The source and protocol are in the commit; predictions, individual checkpoint
comparisons, dependency versions, and a full file SHA manifest are saved as a
workflow artifact even when a parity decision fails. Both forward timings exclude
dependency installation; overall workflow time must be reported separately.
