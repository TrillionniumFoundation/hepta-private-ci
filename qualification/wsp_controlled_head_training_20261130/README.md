# Original-loss frozen-feature gradient comparison

This controlled baseline uses the same2048 paired TRAIN feature rows as the
direct affine readout proposal. It trains centers only, heads only, or both,
with seeds0/1/2,512 fixed updates and emitted snapshots0/32/128/512.
It never changes an encoder or the original input arrays.

The original objective function's code object is reused. Its globals are
shallow copied and only its target device becomes CPU, matching the declared
one-thread training profile. The original sum of pair losses divided by6 is
preserved; the prior unexecuted baseline used an algebraically equivalent
stack/mean reduction. Each head uses F.linear and the original normalization
epsilon. AdamW and clipping details are explicit in PROTOCOL.json.

This is a new controlled frozen-encoder training recipe, not a replay of the
original GPU full-model optimization trajectory. The common original model
evaluation remains separate. Direct and trained proposals must use the same
complete evaluation caches and stock model forward. Snapshot selection uses
DEV only; held metrics cannot choose a snapshot.

Every actual head call/row, objective call, score-matrix entry, directional
cross-entropy entry, gradient call, clipping and optimizer update is recorded.
A callback failure retains the completed snapshot prefix and positive work
counts. Inputs are copied, callbacks run without gradients, and CPU RNG state
is restored. Outer ownership must still measure imports, validation, transfer,
evaluation, failures and complete process cleanup.

Three controls perform real bounded Torch training on manufactured features
and parameters. They exercise all512 updates with four snapshots, both
factorial frozen-coordinate constraints at32 updates, and wrong-definition/
mid-forward failure handling. The exact public objective excerpt is defined
without running any private source. These controls do not establish original
checkpoint improvement, fresh generalization, trading profit or NDU value.

The original7574 source remains unchanged. This study has not trained an
original checkpoint and does not authorize production adoption.
