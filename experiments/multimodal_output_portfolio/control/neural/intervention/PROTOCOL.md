# Frozen-weight cross-modal intervention v1

Frozen before execution. Do not reopen old test seeds 810404/810505. No fitting,
checkpoint selection or label-based deployment choices are performed.

Hold each of all 12 retained adapter checkpoints fixed; change only whether
other modality latents in advance come from latest or initial state. Evaluate
both contexts on identical requests and all 21 paths (STOP, four singles,
sixteen ordered pairs). This identifies a forced-path numerical context effect,
not a retraining effect or the quality of an adaptive policy.

Root, singles and same-modality pairs must be bitwise equal across contexts.
On mixed pairs only the second output channel may change. Failed mechanism
assertions produce an incomplete result, preserving the failure.

All seeds 11/23/37, hepta/ordinary cores and latest/initial_only training arms
are included. Pin original and residual source hashes and both manifests;
verify each checkpoint before weights_only loading. Use new IID seed 910611
and OOD seed 910612, 512 requests each, unchanged dataset equations. These
remain 60 IID/four OOD clean factors with new noise, not new semantic tasks.
There is no selection or subsequent tuning on this diagnostic.

Record every request/path/context U, four losses, four decoded factor IDs,
and per-output infinity norm of context effects. Retain synthetic inputs and
targets and every path's outputs for request zero. Full forward reproduction
requires PyTorch and the frozen weights, while metrics can be reaggregated
independently from retained tables.

A fixed semantic decoder uses all 64 clean (a,b,c) templates: least cross
entropy for text, least squared error otherwise, lexicographic ties. Report
factor recovery, all-four agreement and all-four correct separately. Agreement
can rise through a wrong common output. These are synthetic semantic checks,
not human utility, natural-language, intelligibility or natural-video tests.
Original U remains a reconstruction proxy, not semantic consistency itself.

Primary descriptive contrast is latest minus initial execution averaged over
all twelve mixed paths, within each checkpoint and split. Report every path,
core and training arm, including non-text second actions. No best path is
chosen. Shared requests and three model seeds are different sampling units;
do not count 12*512 rows as independent model replications. This diagnostic
is exploratory; optional confidence bounds must include multiplicity.

Require actual CUDA through HeptaRuntime Colab or admitted Kaggle. Bound source
execution to 480 seconds, provider to 600. Retain device/version, synchronized
times, executed Linear MAC hooks, tensor hashes, raw arrays, source/protocol
hashes, manifest and any traceback. Full-tree enumeration shares parents and
has a separate ledger. Forced path cost is 10368 plus action MACs
[3504,3504,3600,5328], identical across contexts. Nonlinear operations, bias,
memory and semantic-decoder cost are excluded from Linear MACs. No speed claim.

Completion closes this measurement gap only, not all-modality refiner quality,
adaptive superiority, recursive NDU or foundation-model training.
