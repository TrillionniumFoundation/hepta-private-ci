# Inverse-force regression editing

This research experiment fits 32 effective upper-cell force coefficients
using target trajectories, the original probability-law forward update,
and small constrained ridge systems. V2 constructs its target from the
analytic output CE error `e_y - softmax(logits)`. The editing worker has no body JVP,
VJP or automatic-differentiation dependency. `PROTOCOL.json` fixes the
algorithm and selection rule before execution; `METHOD.md` gives its
derivation and limits.

`PROTOCOL_HISTORY.md` explains the purely analytic, pre-execution change
from the unexecuted margin-target v1. The v1 protocol and solver source
remain in `preexec_v1`. The fixed-head target has a finite-step CE descent
bound; fitting and freely running the body still requires the registered
fit-panel acceptance check.

The complete original 5,999-example fit input and the frozen 1,495-example
development input are separate. Candidate selection uses only the fixed
256-example fit panel. The final selected model is evaluated on development
once. This development data has previously been exposed and is not an
independent test. The official test is not accessed.

## Inputs and dependencies

Keep the repository-relative source layout when preparing a remote input
archive. In addition to this directory, compilation uses:

- `codex-rs/hepta-neuron/src/hcsn_qvi.rs`;
- `tools/hcsn/qvi_sensitivity_20261221/training_common.rs`;
- for the baseline only, that directory's `tangent.rs` and `reverse.rs`.

The fixture directory must contain `trained_raw.hcsnq` and
`development_inputs.bin`. Supply the recovered original `fit_inputs.bin`
separately. A fresh checkout can restore and encode this input using
`../qvi_sensitivity_20261221/RESTORE_TRAINING_INPUTS.md` and
`../qvi_sensitivity_20261221/restore_training_inputs.py`. The original
research workspace also retains its normalization receipt at
`audit/hcsn_original_training_inputs/ENCODING_RECEIPT.json`.
The expected data and checkpoint hashes are fixed in
`PROTOCOL.json` and checked by the owner before computation.

The editing owner requires Python 3 and NumPy, with no SciPy or Torch
dependency. It sets the NumPy BLAS thread limits to one before importing
NumPy and records the environment. Rust compilation uses edition 2024.

## Compile and run

From the repository root, use a separate absolute work directory for
binaries and outputs:

```bash
rustc --edition 2024 -O \
  tools/hcsn/inverse_force_20261221/inverse_force.rs \
  -o /absolute/work/inverse_force

python3 tools/hcsn/inverse_force_20261221/run_inverse_force.py \
  --worker /absolute/work/inverse_force \
  --fixtures codex-rs/hepta-neuron/fixtures/hcsn_qvi \
  --fit-inputs /absolute/inputs/fit_inputs.bin \
  --protocol tools/hcsn/inverse_force_20261221/PROTOCOL.json \
  --output /absolute/work/inverse_results
```

The output directory must be new or empty. No candidate is selected from
development metrics. An infeasible target rejects the entire candidate,
without clipping its boundary, velocity or inverse-sigmoid argument.
All four registered scales are considered before a round's selection.

The same-32-raw-parameter reverse-SGD reference is a separate executable:

```bash
rustc --edition 2024 -O \
  tools/hcsn/inverse_force_20261221/baseline_reverse.rs \
  -o /absolute/work/baseline_reverse

/absolute/work/baseline_reverse \
  codex-rs/hepta-neuron/fixtures/hcsn_qvi \
  /absolute/inputs/fit_inputs.bin \
  /absolute/work/baseline_results
```

It uses 24 updates of 32 examples, covering the same fit panel three
times. This is a fixed gradient-query reference, not an assertion of equal
wall time or equal forward-query budgets. It reuses the existing full VJP
and discards gradients outside the 32 mutable raw coordinates, so it does
not establish a lower bound for an optimized upper-only reverse kernel.

## Evidence and timing

The editing owner writes input/source/binary identities, every worker call
with stdout/stderr and elapsed time, every target vector, partial or full
collocation statistics, all constrained-regression active sets, all
feasible candidate checkpoints and fit predictions, and every selection
or rejection. `RESULTS.json` contains the final model and development
metrics and complete counters.

`forced_law_attempts` counts every attempted forced-law update, including
a rejected update; `forced_steps` counts successful updates. Forced phase
calls are counted before invocation. The owner records both native worker
time and subprocess wall time. Candidate fitting, rejected candidates,
input verification, final development evaluation and artifact writes are
included in process timing. Compiler, transfer and orchestration costs
belong in the executor's separate receipt.

Previously computed true fit features can be reused when their candidate
becomes the next round's current model. Repeated metric fields in round
records describe this cached model; use the unique worker-call ledger and
aggregate counters for cost accounting.

The collocation worker calls the public `phase_observations` interface,
which rebuilds its phase fields on each call. The original model forward
shares these fields internally. This first implementation retains and
measures that extra cost; its timing is not an optimized implementation
bound or a general algorithmic speed law.

No accepted candidate is a valid outcome. A fit-panel improvement is not
a guarantee of development improvement, generalization, training from
scratch, or large-model speed advantage.
