# Temporal validation pilot: data isolation and comparison audit

Reviewed `../qvi_temporal_network/train_pilot.py` and the packaged data.
Exact source and data hashes, reconstructed split counts, and duplicate checks
are recorded in `PILOT_DATA_REVIEW.json`. This is a source/data audit, not a
training result. No model was trained by this review.

## Data and task construction

The archive contains one array named `train`, of shape 7494 by 17 and dtype
`uint8`. Its SHA-256 agrees with the parent's `DATA_PROVENANCE.json`. Columns
0 through 15 are coordinates in [0, 100]; column 16 has labels 0 through 9.
The independent review confirms the supplied archive structure and hash;
it does not independently retrieve or re-authenticate the upstream official
archive. The source archive hash remains part of the parent's provenance.

Reconstructing the exact stratified split yields 5999 fit rows and 1495
validation rows. Their index sets are disjoint and cover all packaged rows.
There are no exactly identical 16-coordinate rows across the two partitions,
and no identical complete rows across them. This is a row split; no writer
identifiers are present in the packaged data, so the review cannot certify a
writer-disjoint validation split.

Preprocessing uses only the 16 coordinate columns. Scaling by 50 and
subtracting one is fixed; consecutive coordinate differences and the
deterministic eight-point position channel introduce no extra label
information. Repeating each of eight spatial points ten times gives 80
model-clock steps. All resulting features are finite and lie in [-2, 2].
No normalization statistics or learned transformation are fitted using the
validation partition. The sequence is a constructed model input; its
internal clock is not a recovered physical pen-timing measurement.

The MLP reconstructs the same 16 coordinates from every tenth repeated
frame. The temporal models additionally receive deterministic differences
and position codes derived from those coordinates, so both have the same
underlying information, but different representations and inductive biases.

## Training and model selection

All four arms use the same fit/validation partition, epoch count, batch
size, Adam learning rate, gradient clipping threshold, and validation
selection rule. Each arm resets the same shuffle RNG, so their ordered
training batches match. The three temporal arms use the same parameter
schema and initialization procedure. Counts are 166 for `qvi`, `frozen`,
and `memory`, and 172 for the small MLP.

The optimizer sees only fit rows and fit labels. Validation is executed
under `torch.no_grad()`, and checkpoints are selected by the lowest
validation cross entropy among epochs 0, 5, 10, 15, and 20, with the first
tie retained. The source saves initial, periodic, and selected checkpoints.
Any reported selected accuracy should be read from the history row at
`selected_epoch`, rather than silently substituting the final epoch.

The pilot requires a successful source-matched qualification result before
training. It records the qualification/training/model/data source hashes,
hardware, precision controls, elapsed times, and gradient-clipping counts.
Validation rejects nonfinite metrics, excessive probability-mass error,
negative probability beyond tolerance, or excessive upper-cap escape. These
are finite numerical gates; they do not establish generalization.

## What a comparison can support

This protocol supports a single-seed mechanism-development comparison under
the stated common optimizer/epoch/sample protocol. `frozen` specifically
freezes reset-dependent risk amplitude and age pricing; active relative-grid
Call and psi fields already have no explicit boundary argument. `memory`
replaces the local full-law observations with two low-dimensional boundary
memories. They are specific ablations, not comprehensive alternative neuron
families.

The following claims would exceed the protocol:

- Equal training epochs are not equal wall time, memory, energy, or floating
  point work. The full-law model has a substantially larger state than its
  166 trainable parameters suggest. Sequential arm timing includes framework
  and validation overhead and is not a standardized systems benchmark.
- A common optimizer and learning rate do not establish that every
  architecture has received comparable hyperparameter tuning.
- A single development split and seed do not give a final held-out score,
  seed uncertainty, writer-independent generalization, or a reliable
  statistical superiority claim. Validation is used for selection.
- These small MLP/memory/price ablations are not trained modern Transformer,
  SNN, or multimodal-encoder baselines.
- Repeated spatial points are not evidence of native event-stream or
  physical-time modeling superiority.

No source or data issue found in this review blocks running the explicitly
declared validation-only pilot. Its empirical outcome remains to be observed.
