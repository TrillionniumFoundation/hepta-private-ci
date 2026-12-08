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

The public repository stores inputs as semantic files in `input_bundle/`
and `probe_inputs/`, with identities and reconstruction rules in
`SEMANTIC_ARTIFACTS.json`. The probe contains the real law, three restored
parents' writable-site/readout parameters, and 240 fixed waveform-derived
keys per parent. Its manifest records original source identities and chosen
input indices. Input selection accesses only `x`, not labels or speaker
outcomes, and performs no fitting or model selection.

Verify all stored scientific artifacts, then reconstruct into a fresh
directory **outside the git checkout** (replace the illustrative path):

```sh
python reconstruct_receiver_artifacts.py --verify-only
python reconstruct_receiver_artifacts.py --output /path/outside-checkout/new-evidence
```

Then, from the reconstructed `probe_input/` directory, run:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python run_cloud_probe.py
```

The entrypoint verifies its input and implementation hashes before running.
It checks primal agreement, exact reverse-mode directional agreement, a
finite-difference step sweep with branch-change counts, and 15 interleaved
timing repetitions. Existing local observations are in `local_probe/`.
They establish a local Jacobian construction comparison on those inputs,
not a training or end-to-end model-quality speedup.

## Public scientific storage

No tracked file exceeds the existing 512000-byte policy. The law uses its
existing lossless 16-byte-plane XZ representation. The large replay NPZ is
stored as 58 complete, semantically named NumPy-array ZIP records and its
original central directory. This representation reconstructs the original
NPZ bytes and SHA-256 exactly; it is not arbitrary numbered byte splitting.
Other inputs, checkpoints, statistics and receipts are individual files.

Original transport-archive hashes are retained as provenance in the manifest.
Repacking those archives is **not** claimed to reproduce their container
bytes. Every scientific array and checkpoint does retain its original byte
identity. Original operational receipts remain outside the public tree:
`RUN_MANIFEST.json` and the local probe observations have explicit public
projections removing machine paths, with both original and public hashes in
their `PUBLIC_PROJECTION.json` files. Public projections do not claim to be
the original operational receipt bytes.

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

The completed study and separate statistical weight program are reported in
`PAIRED_AND_STATISTICAL_RESULTS_ZH.md`. Reconstructed `paired_input/` can run
the frozen experiment with `python run_paired_cloud.py`; this creates a new
CPU-budget run rather than replaying previously fitted weights. Reconstructed
`paired_results/` can instead be independently recounted without fitting:

```sh
python recount_receiver_replay.py --results RECONSTRUCTED_PAIRED_RESULTS --out RECOUNT_OUTPUT_JSON
```

The public recount explicitly identifies the original operational manifest
byte check omitted by the path projection. It verifies the public manifest
digest and all original scientific candidates and predictions. The first
unprojected recount source is retained as `recount_receiver_replay_original.py`.

`STATISTICAL_WSP_PROTOCOL.md` and `STATISTICAL_WSP_DERIVATION.md` distinguish
the label-free compiled second-moment program from the derivative-based JVP
editor. Its single development-only execution accepted zero of three parents;
the fast execution is not a successful common-quality training speedup.

## Change stages

This source/probe stage is independent of the free-boundary theory additions
and task-result stage. Each stage has its own evidence and does not claim
production adoption or a general multimodal training advantage.
