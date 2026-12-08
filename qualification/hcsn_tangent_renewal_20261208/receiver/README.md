# Exact forward sensitivities for the existing audio hidden receiver

This increment replaces the 16-direction, 32-forward central-difference
Jacobian in the retained AudioMNIST direct editor with batched forward
sensitivities of the complete same recurrence. It includes price feedback,
the previous boundary, transported mean, and the frozen classification head.
It does not invoke a reverse pass. It is derivative-based optimization;
removing the backward pass does not make it derivative-free.

## Fixed source and inputs

The original receiver, optimizer, parents, and audio evidence are pinned at
`7dcce23693ad3d8a06283c41acd6715fcdee3990` in
`qualification/hcsn_independent_audiomnist_20261127/`. Its law table is retained
in `qualification/hcsn_continuous_20261127/catalog_evidence/` at that same
commit. Both source archives were restored after checking every part,
archive and extracted-file SHA-256.

`cloud_probe.zip` is a self-contained, unlabelled kernel probe containing the
real law, three restored parents' writable-site/readout parameters, and 240
fixed waveform-derived keys per parent. Its manifest records original source
identities and chosen input indices. The input selection accesses only the
`x` array, not labels or speaker outcomes. It performs no fitting or model
selection. The archive SHA-256 is
`6008caf5fc60aaffa8a3a077b87cfcb02bdb4c286105a3218e23436e87aca6dd`.

Extract that archive into a fresh directory, then run:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python run_cloud_probe.py
```

The entrypoint verifies its input and implementation hashes before running.
It checks primal agreement, exact reverse-mode directional agreement, a
finite-difference step sweep with branch-change counts, and 15 interleaved
timing repetitions. Existing local observations are in `local_probe/`.
They establish a local Jacobian construction comparison on those inputs,
not a training or end-to-end model-quality speedup.

## Matched task experiment

`MATCHED_RECEIVER_PROTOCOL.md` fixes the subsequent 144-weight same-site
experiment. `run_receiver_comparison.py` uses the original calibration and
development data, preserves the original three parent models, retains
target/old-task constraints, and records both process CPU and wall clocks.
All candidates are sealed before a separate process loads test labels.
Historical test data have already been examined in the earlier research;
this replay is not described as a new unexposed generalization study.

The primary mathematical comparison is finite differences versus exact JVP
with the same directions, coefficient solve, step cap, line search and
selection. Original full-site BP is the main optimization comparator;
rank-three LoRA is an additional, narrower writable-subspace comparator.
At interpolation knots and clipping endpoints, a classical derivative may
not exist. The exact within-piece derivative must not be confused with the
original finite-step secant across many pieces.

## Change stages

This source/probe stage is independent of the free-boundary theory additions
and task-result stage. Each stage has its own evidence and does not claim
production adoption or a general multimodal training advantage.
