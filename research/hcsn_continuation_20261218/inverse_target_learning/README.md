# Label-driven editing through the HCSN raw-feature inverse

**Sources are frozen; no scientific run has been executed for this module.**
Static review and final source/protocol identity checks are complete. The source
package must be published before the one formal run. `run.py` accepts the
manifest-bound `protocol_v1.json` and rejects `protocol_draft_v1.json`.
AST/JSON parsing checks syntax only; they are not numerical qualification.

The [theory draft](THEORY_DRAFT_ZH.md) connects class labels to a change of the
encoder weights. For a fixed full-row-rank readout, the raw target is
`Y + eta * pinv(B) @ one_hot(y)`. This raises only the correct-class logit in exact
arithmetic. A second route uses distinct readout rows of equal norm 20 and the
raw direction `B.T @ one_hot(y) / 400`. It strictly improves all correct-class
margins even when the number of classes exceeds the raw-feature dimension.

Both routes use the existing two-event physical inverse. The risk coordinate
requires a scalar Brent solve; the remaining inverse structure is explicit.
The algorithm then uses the inverse logistic map and a protected linear solve
to update the encoder. It uses no BP/autograd and no teacher hidden targets.
The source-level role of the fixed label teacher is confined to `data_factory.py`.

## What is being tested

The frozen protocol fixes three seeds and five cases per seed. There are 32 input
coordinates, 12 edit examples, four populations/16 latent coordinates, and
128 heldout examples. Four cases have three classes: full-rank input, protected
rank eight, duplicate input with conflicting labels, and an input colliding with
the protected subspace. The fifth case has a 32-class equal-norm readout over
16 raw coordinates, without protection. Each case begins from its seed's same
initial encoder and permits at most eight accepted updates.

Every update tries `eta=2**(-k)` for `k=0,...,30` in that order. It retains all
failed physical inverses, box failures, projected row-space residuals, failed
forward checks and accepted updates. Exhausting the grid terminates the case
with a recorded stall. The two incompatible controls are expected to reject;
a stalled positive case remains a negative scientific result.

The floating-point acceptance gate requires a resolved decrease in **mean**
training CE. Per-example actual CE changes are retained as diagnostics. The
ideal target's exact-arithmetic per-example theorem is not silently substituted
for a separate numerical gate on every example.

The editor receives only training inputs/labels, the fixed readout/bias, the
protected input basis, and persistence callbacks. Heldout arrays are owned by
the runner. Only after editing terminates does the runner evaluate initial and
final weights on heldout data. These scores are descriptive and do not select
steps, hyperparameters, models or seeds.

## Scope and costs

The physical box is strictly inside `T/2 < r < T`, and raw features have no
LayerNorm. These assumptions differ from the frozen HAR benchmark. The raw
inverse does not identify physical truth from class labels, and finite-sample
input rank still limits exact editing capacity. Protection applies to the
specified input subspace with fixed readout, bias and feature law.

The finite physical box and fixed readout imply bounded logits and a strictly
positive CE lower bound. Successful finite-step training does not imply zero
CE, large-data scalability, generalization or a time advantage over BP. This
module does not claim novelty for target propagation, pseudoinverse editing or
equal-norm class directions.

Cost records include source/import setup, data/teacher construction, QR,
readout and input SVDs, input projection, every candidate and attempted inverse,
weight solves, forward acceptance, protection/heldout evaluation and artifact
I/O. Per-case phase timers are disjoint. Unclassified orchestration remains
visible. Readout SVD is retained as a diagnostic even in the equal-norm mode;
its cost is included, although that mode does not need a pseudoinverse target.

`inverse_completed` means that the physical inverse returned parameters; it
can coexist with a subsequent box rejection. `inverse_box_feasible` and
`inverse_rejected` partition completed pipeline attempts. The unchanged parent
inverse does not expose internal Brent evaluation counts. `inverse_attempts`
must not be interpreted as root-function evaluations.

Each candidate atomically replaces the accumulated arrays and summary.
Uncomputed inverse entries use zeros plus an explicit availability mask; those
zeros are not inferred parameters. `ledger_before_summary_write` is a partial
snapshot. The root result and final completion receipt contain closed per-case
ledgers, including the final scientific save. The completion receipt's own
serialization and Python interpreter startup are outside that timing interval;
an external process wall time can be reported separately.

## Entry point after review and publication

```sh
python -B run.py --protocol protocol_v1.json --output results/run_v1
```

The entry point requires frozen status, exact source bytes and the unchanged
parent inverse identity. It creates a new output directory and refuses to
overwrite a prior run. BLAS is limited to one thread and the actual threadpool
receipt is saved. Negative outcomes and partial exceptions are retained; the
entry point does not retry scientific cases.
