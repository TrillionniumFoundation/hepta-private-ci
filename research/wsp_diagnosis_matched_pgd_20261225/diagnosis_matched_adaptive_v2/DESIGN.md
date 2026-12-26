# Prospective adaptive stopping, after the fixed-budget study

This is a new run on the same three public checkpoints and six fixed convex
head problems. Previous final states, scalar traces and tests have been seen.
The new schedule and source are frozen before this run; this does not claim
that the whole research program was preregistered before any earlier result.

## Fixed algorithm and candidate rule

Keep the existing exact H/T, full-head or diagnosed-row parameter domain,
shared binary64 R, fixed bias and encoder, initial N-direction, downward
Frobenius step, explicit D@G-N gradient, inward guarded ball projection,
numerical loss gate, and all three durable progress writes per update.
The new loop is source-diffed against that implementation. The old update-loop
AST is an exact prefix of each new iteration before the additional check.

Checks occur only at steps 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 and 1024.
No check occurs at initialization. There is one final candidate per domain:
stop at the first strict F32-cell proof; if no check proves the cells, retain
the sole step-1024 final state and report that the stopping proof did not pass.
No earlier state is selected using loss, validation, test, known direct weights
or the previous final model's hash. Any failed arithmetic or serialization gate
ends the single run; it is not replaced, relaxed, or automatically retried.

## Non-oracle strict proof at the actual current state

Build the original exact Gram G and N once per case. This is a representation
reuse, not a change to the objective. At every check evaluate the current exact
gradient g=DG-N using these fractions. The qualification compares these scalar
results against the separately retained raw-H/T implementation in four small
fixtures, and checks one analytically known scalar problem at two states.
These checks contain no optimizer updates or numerical direct solves.

For any positive dyadic lambda, compute exactly

B = lambda*(R^2-||D||^2)/2 + ||g+lambda*D||^2/(2*lambda).

The old proven helper uses this scalar record, exact Gram/N norms and frozen
eta to bound ||D-Dstar|| by the ideal projected residual divided by 1-q.
Its fixed integer square-root precision is 192 fractional bits. It then checks
strict float32 cells after subtracting both stated float64 round/add error
bounds. Signed-zero cells are one-sided; unsupported neighbors and ties are
not accepted. A false cell result continues to the next frozen check, whereas
a failed mathematical precondition raises an error.

The proof uses the exact original PSD Gram and ||N|| >= 2R||G||F. All six
real radii are positive and are verified before the first update; this run is
not a generic solver for degenerate arbitrary external statistics. The proof
is conditional on the stated IEEE rounding/range assumptions. It identifies
the quantization of the continuous optimum, not a global discrete F32 optimum.

The checker receives a copy of D. The caller verifies the actual iterate's
bytes are unchanged. Each checked D is durably saved before computing its
bound; the exact scalar result, distance, cell margins, state/feature hashes
and timing are also saved. A timeout during a check leaves the saved state and
in-flight intent; it never counts an unfinished proof as successful.

## Separation from retained answers and prediction caches

Before the candidate seal, the process only reads source checkpoints, fixed
H/T banks, their bridge receipts, pinned program sources and this protocol.
It does not read previous edited models, direct multipliers, old test arrays
or prior prediction aggregates. All six new final candidates and complete
four-tensor states are sealed before any reference state is opened.

After that seal, compare all four shapes, dtypes and bytes against the same
domain's retained PGD model. Only exact full-state equality permits reuse of
its already evaluated prediction aggregates. A different model retains unknown
quality; no new forward is allowed to fill that gap. Original validation
choices may be reported as retained records, not newly tuned selections.
The already exposed test remains a repeated audit, never a fresh holdout.

## Finite execution and honest costs

One primary NumPy process, one CPU affinity, one BLAS thread. The hard CPU
limit is 60 seconds (soft signal at 59), wall alarm 90 seconds, address space
2 GiB, maximum single file 32 MiB. All qualification, exact statistics,
checks, state persistence, callbacks, final serialization and cache work fall
inside these limits. There are at most 6144 real updates and 66 real checks;
zero new direct solves, model forwards, Torch/autograd updates or Hepta future
label reads. Progress and completed arms persist on failure. No larger retry
is authorized by this protocol.

Report update/projection time, original durable callback cost, extra check
arithmetic, extra check IO, qualification, common statistics, final validation,
serialization and post-seal cache costs. Checks are not free. The original
fixed 1024-step and same-environment direct timings remain separate historical
observations; a new measured reduction is not a universal speedup statement.
No old intermediate trajectory is reconstructed. Every stopping step claimed
for this revision must have a saved D and an actually executed passing proof.
