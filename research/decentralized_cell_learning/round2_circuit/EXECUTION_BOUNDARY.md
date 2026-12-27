# What this Circuit experiment can establish

## Conditional numerical equivalence

Let a feature batch be an immutable value `b`, let the frozen router select an
expert `g(b)`, and let `f[j,k](b)` denote the native Q24 output of expert `j`,
action block `k`. Assume every evaluated head accepts the batch and completes.
An eager implementation computes every `f[j,k](b)` and returns only
`f[g(b),k](b)`. A lazy implementation computes only `f[g(b),k](b)`.

The returned action vectors are identical, including integer truncation, value,
uncertainty, abstention and action digests. This follows because `CellHeadV1`
is immutable, evaluation reads the same bound feature slice, and its arithmetic
and digest construction are deterministic. The irrelevant evaluations do not
change either the router or selected head. This is an equality of executions
of the same frozen functions, not an accuracy theorem for the router.

There are five experts and four native action blocks in the primary panel.
For one query, eager evaluates four router heads and twenty child heads; lazy
evaluates the same four router heads and four child heads. Therefore the
conditional implementation removes sixteen actual child evaluations, or 80%
of child-head calls, and reduces total head evaluations from 24 to 8. The
primary per-policy API path performs four router evaluations. This is not a
mathematical requirement of binding: sharing a pure router evaluation while
constructing four independently bound decisions is a separate optimization.
One policy's decision must still never authorize another policy.

The full sixty-class choice is retained. Every selected expert emits
16 + 16 + 16 + 12 actions in the original class order. Unselected outputs in the
eager arm feed an observable digest sink. Lazy and eager use exactly the same
policies, route decisions, feature batches and selected-child API calls.

The poison control deliberately lies outside the theorem's total-success
assumption. Its unselected head is a valid native model but its output exceeds
the native output range for this particular input. Lazy must still succeed;
eager must report the range error. Selecting that same head must make lazy fail.
This detects a hidden eager evaluation even when a counter alone could miss it.
The unchanged imported route method contains only the selected-child call.

## Physical work and end-to-end cost are separate quantities

Write the actual eager process cost as

`T_eager = T_load + T_batch + T_route + T_journal + T_selected + T_extra + T_reply`.

For the paired lazy path, the corresponding `T_extra` term disappears, but
wall time also depends on CPU scheduling, filesystem behavior, allocation,
cache state and serialization. Five cyclic measured repetitions, with all
observations retained, describe this host and panel. They are not independent
user samples, network latency estimates or a concurrency scaling law.

The direct pooled baseline has neither learned router nor route journal. A
lower cost than eager is insufficient to justify replacing pooled. Adoption
requires the separately frozen development-quality gate and must account for
the pooled baseline's process cost. Every arm loads the same complete model
artifact here, which is convenient for an exact-input comparison; a dedicated
pooled deployment could further reduce model loading and validation.

Byte counters cover input JSON, output JSON and local route journals. They do
not measure packets between machines. The shared encoder driver copies retained
features; its counted invocation is not a measured foundation-model forward.
The dense-mean response retains every child action digest, making its response
larger than selected-only responses; response framing is included in reported
process costs and must not be attributed entirely to arithmetic.

## Durable ordering and its limit

For learned paths, the bounded runner creates every batch and native decision,
appends the decisions to one new journal, calls `sync_all` on that file and its
parent directory, and only then executes children. A failed write or sync
returns an error before the selected-child loop. Journals are on the workspace
filesystem, not the temporary memory filesystem used to compile Rust.

This checks the ordering required by the numerical API. It does not implement
production recovery, current-head arbitration, Fleet authority, distributed
consensus, an effect grant, an economic reward or an attested training lineage.
Numerical decision digests are bindings, not grants of any of those powers.

## A useful router needs an additional, measurable assumption

Let `L[j](x)` be a bounded realized loss for expert `j` on query `x`, and let
`Lhat[j](x)` be the router's predicted loss. If the prediction error is uniformly
at most epsilon across every candidate on this query, choosing the smallest
predicted loss gives

`L[g](x) <= min_j L[j](x) + 2 * epsilon`.

Indeed, for a true best expert `j*`,
`L[g] <= Lhat[g] + epsilon <= Lhat[j*] + epsilon <= L[j*] + 2*epsilon`.
The same statement holds for a loss-plus-known-cost objective if those costs
are included consistently in both the true and predicted objective. It says
nothing about the size of epsilon on new user trajectories. This small public
feature panel does not establish that assumption, and a label-aware oracle
ceiling must never be used as a deployed route or a claimed achieved score.

Grouped cross-fitting limits a particular leakage path: translations of one
source request are assigned to one fold, and that fold's routing target uses
experts fitted without any training translation from it. This does not turn
114 admitted rows into a broad or representative trajectory dataset. Nor does
it prove that squared-score-loss routing optimizes classification accuracy.
That mismatch, weak local experts, and limited training coverage are plausible
failure mechanisms to test in a new preregistered study, not conclusions that
license post-test adjustment of this one.

## Next interfaces that remain outside this experiment

Independent Cells need a shared feature/schema contract or an explicitly
validated translator; matching tensor dimensions alone is insufficient. A
production conditional executor also needs a frozen graph version, deadlines,
resource budgets, replay handling and owner-validated snapshot/currentness
before downstream effects. The present native route policy provides numerical
candidate and batch binding for such an executor, not that complete executor.

Nothing here demonstrates emergent Neural Circuits or organization, useful-work
rewards, a self-improving foundation model, cross-teacher capability synthesis,
or replacement of general backpropagation. Those remain separate hypotheses
requiring broader tasks, executable user outcomes and honest full-cost tests.
