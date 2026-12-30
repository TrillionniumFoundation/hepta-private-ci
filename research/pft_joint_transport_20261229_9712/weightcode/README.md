# WeightCode SCAN: completed replay and nine controls

Audit date: **2026-12-29, America/New_York**. The official replay and all nine frozen controls completed on a task-owned Colab CPU through HeptaRuntime. The run used Python 3.13.18, NumPy 2.4.6, and one BLAS thread. The runtime was released after collection at 21:30:25 America/New_York. No external editor/model API was invoked by these scripts.

## Measured result

The official published program reproduced the edited parameters **bit for bit**. It changed **257 of 803,975 entries (0.03197%)**, raising new-command exact match from **0/2,568 to 2,563/2,568 (99.8053%)**. Retained-command accuracy stayed at **996/1,000 (99.6%)**, with zero newly broken and zero newly fixed retained examples in the official reading.

The source is [WeightCode's official implementation](https://github.com/Gen-Verse/Weight-Intelligence), pinned to commit `1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b`. Its [November 2026 paper](https://arxiv.org/abs/2611.25476v2) is a preprint. `official_replay.json` records this independently executed reproduction; `source_manifest.json` identifies the source claims and input bytes separately.

| Frozen variant | Changed entries against its base | New commands correct | New exact match | Retained commands correct | Retained exact match |
|---|---:|---:|---:|---:|---:|
| Published base | 0 | 0 / 2,568 | 0.0000% | 996 / 1,000 | 99.6% |
| Embedding only | 128 | 0 / 2,568 | 0.0000% | 996 / 1,000 | 99.6% |
| Head row and bias only | 129 | 683 / 2,568 | 26.5966% | 996 / 1,000 | 99.6% |
| Embedding and head row, original bias | 256 | 0 / 2,568 | 0.0000% | 996 / 1,000 | 99.6% |
| Full published edit | 257 | 2,563 / 2,568 | 99.8053% | 996 / 1,000 | 99.6% |
| Coordinate-permuted base | 0 | 0 / 2,568 | 0.0000% | 996 / 1,000 | 99.6% |
| Correctly transported full edit | 257 | 2,563 / 2,568 | 99.8053% | 996 / 1,000 | 99.6% |
| Original numerical delta copied into permuted base | 257 | 86 / 2,568 | 3.3489% | 35 / 1,000 | 3.5% |
| Published program reexecuted on permuted base | 257 | 2,563 / 2,568 | 99.8053% | 996 / 1,000 | 99.6% |

The first five rows use the published base; the last four use its coordinate-permuted version. Token accuracy, all parameter hashes, and timings are in `scan_controls_completed.json`.

## What the controls establish

The fixed published edit needs its representation, readout, and bias changes jointly. Keeping 256 of its 257 changes but omitting the bias change gives zero new-command exact-match success. These ablations concern this specific edit; they do not prove that every alternative embedding-only or head-only method must fail.

Seed `20261229` fixes a permutation of the model's 128 residual channels. Embedding columns, LayerNorm entries, projection input columns, residual-producing output rows, and final head input columns are transformed consistently. The construction preserves the function in real arithmetic. The experiment also verified identical predicted token arrays on all held-out rows for both base and edited models after transport.

The reexecuted program produced weights **bit-identical** to the properly transported edited model: maximum absolute difference **0.0**, identical parameter hash, identical predicted token arrays, and 257 changed entries against the permuted base. Both correctly transformed outputs have hash `edb2dffb95e905ff259ebd2e8ce6d39a00033157f54e4937cf69eb8b3f33f90a`.

This isolates a coordinate change within one trained network. It does not test independently trained models or different architectures. It demonstrates why a numerical delta needs a shared coordinate contract or justified transport, and one specific update program that recomputes correctly under this symmetry. Other update programs need their own checks.

## Relation to endpoint inversion, Hepta Neuron, and HIA

The program uses existing trained weights, the forward function, the SCAN grammar, one new primitive example, 64 old training examples, and additional unlabeled grammar-generated forward evaluations. It sets the jump embedding to a known-primitive centroid, constructs an action output row from known action rows, and calibrates the bias from forward margins. The pretrained network already performs much of the compositional processing.

This is a constructive joint capability edit, with information beyond an input/output pair. It does not identify all original weights from endpoints or convert FBSDE state boundary conditions into an inverse-coefficient identification theorem. Equal exact-match accuracy on 1,000 retained commands also does not prove unchanged logits or global preservation.

For Hepta Neuron, the result motivates exchanging a complete update program with base-model identity, coordinate compatibility, coupled edits, and finite-update retention evidence. Independent-model alignment, stale bases, concurrent conflicts, and nonlinear decentralized training remain separate obligations. HIA can express these programs and contracts and drive reproducible execution; this experiment does not establish that HIA supplies the missing inverse solver or that this Transformer edit transfers to HCSN dynamics.

## Execution and cost accounting

| Measurement | Observed wall seconds |
|---|---:|
| Official update function | 155.724 |
| Official replay, including checks and held-out evaluation | 234.951 |
| First Colab window | 550.031 |
| Reexecuted update function in continuation | 155.593 |
| Second Colab window | 228.589 |
| Both complete Colab windows | 778.619 |
| Three incomplete local attempts | 1,064.854 |
| All measured local and cloud attempt windows | 1,843.473 |

The first cloud window completed the official replay and eight controls, then stopped the ninth program at its remaining budget. A second bounded window on the same owned runtime completed only that control. All previous eight records, their timings, the algorithm, data, batch size, and seed were preserved. One full-reference prediction reread was necessary because the first window had saved metrics but not arrays for the frozen equality comparison.

Local failures remain recorded: two 300-second program timeouts and one signal-9 termination during a longer allowed window. The cause of the signal-9 termination was not established. No failed attempt is counted as a successful reproduction. Substage times overlap with whole-window times and must not be added again. These are replay/validation costs; original pretraining, original editor/program synthesis, allocation/orchestration, and research analysis are excluded. They are not an end-to-end comparison against training.

## Reproduction and source identity

Follow `PROTOCOL.md` for the normal two-script reproduction. Its main control script runs all nine cases. The continuation script documents this exact bounded run and validates its original partial-result and source hashes; it is not a generic resume interface for arbitrary results. Published Python files omit two unused `__future__.annotations` imports to meet the destination repository's Python 3 rule. `script_equivalence.json` retains original cloud-executed hashes and published hashes and verifies AST identity after removing those imports, with no annotation nodes. Numerical operations are unchanged. Original cloud hashes in receipts have not been rewritten to pretend that the edited source bytes ran in Colab.

- Official child SHA256: `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`.
- Program SHA256: `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`.
- Test split SHA256: `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`.
- Raw completed-control report SHA256 before machine-path redaction: `1bada5e07396257cf6714800abbc5ae82fa58143dd34307c9b3d734738a03308`.
- Selected model/program/evidence inputs: 3,411,357 bytes; SCAN source inputs: 12,000,393 bytes.

This package redistributes source references, scripts, results, and the upstream code's MIT license. It includes no model weights, dataset, user account, runtime identifier, or absolute machine path. The specific replay and nine-control protocol are complete. General endpoint-to-weight recovery, independent-checkpoint transport, HCSN foundation learning, and decentralized nonlinear training are outside this experiment's demonstrated scope.
