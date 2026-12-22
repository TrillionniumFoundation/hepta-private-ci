# Exact contribution withdrawal from bounded Cell source sets

This change extends the multi-source numerical profile qualified on commit
`3a001eaa79bdfc149d42afbd3120a327c80a1939` (PR #8000). It does not qualify a
new production training owner, machine unlearning, cross-user model benefit or
useful-work payment.

## Problem and behavior

The existing single-source action-only statistics can subtract an exact admitted
subset. The separate source-set profile can retain and merge different source
contexts but has no corresponding subtraction operation. Its caller previously
had to reconstruct the complete remaining source list itself.

`CellHeadActionOnlySourceSetV1::subtract` now locates the original source context,
calls the original single-source subtraction, and canonically reconstructs the
remaining source set. The existing parent, feature ABI, consumer, action order,
route and target-recipe checks remain in force. Complete row commitments include
the event ID, source assertion, input, feature and target content. Changed rows,
wrong contexts and repeated removal fail before cloning the retained set.

Removing the final rows of one source removes that source context. Removing the
final source returns `None`; there is no empty-statistics fit. Both inputs remain
unchanged on success and failure. Rebuilding moments adds no prior; the fixed
parent prior is still applied exactly once when the original fitter runs.

The same existing bounds remain: at most 16 contexts, 256 rows and 64 non-bias
features. This operation is bounded algebra over privately constructed objects.
It adds no wire parser, arbitrary matrix import or new cryptographic domain.
Moment reconstruction and source hashing remain outside the fit timing budget.

## Connection to the existing update path

The added integration regression uses the actual `CellHeadUpdateLearnerV1`:
after removing one complete source from a two-source set, the remaining original
single-source object is obtained through the existing `contributions()` API.
The original learner rejects the old raw dataset while it still includes the
withdrawn rows. After those rows are also removed, the original constructor,
retention checks, proposal and exact-request replay are exercised. The emitted
artifact must be byte-identical to fitting the rebuilt remainder.

This establishes a usable component connection when the remainder has one
source. It deliberately does not relabel a multi-source aggregate as one source.
The current update constructor still accepts only
`CellHeadActionOnlyStatisticsV1`. A multi-source product adapter must retain every
source's live authorization and row ownership, bind the complete source-set
context into the proposal, and use the existing durable attempt/retention owner.
The fixed-base caller inventory confirms that the dense learner and source set
are currently defined and tested within Neuron, with no external production
caller of these exact symbols. Existing Agentd shared Replay and terminal-cell
code is a separate profile, not implicit authorization for this dense adapter.

The regression invokes the real learner adapter directly, not the outer
`propose_cell_update` state-owner entry. That entry requires the request's base
to equal `CellDefinitionV1::bundle_digest` and its Cell scope to match the
definition. The independent action-head learner intentionally binds a distinct
training-context base and head scope. Product composition needs an explicit
owner admission for that binding; replacing its context digest with an older
bundle identity would remove the distinction and is not a valid bridge.

## Numerical withdrawal is not complete unlearning

If a removed source influenced the common parent, subtracting current moments
does not remove its effect from the ridge prior or encoder. For a two-action
bias-only head with ridge coefficient one, start from the clean prior `(0, 0)`.
One A label `(1, 0)` gives the next prior `(1/2, 0)`. Removing A from the current
statistics and fitting only B's label `(0, 1)` gives `(1/4, 1/2)`. Fitting B from
the clean prior instead gives `(0, 1/2)`. All these values are exact Q24 values.
Equal action choices do not make these parameter distributions identical.

The host must independently authenticate withdrawal, persist lineage, and
invalidate affected published artifacts and descendants. Evaluator exclusion
still covers only rows and inputs represented in that current fit; it is not a
proof of independence from all ancestor training. No source permission, history
or published model is changed by this API.

## Exact algebra and finite bounds

For each source, the privately constructed data moments are `S = sum(z z^T)`
and `T = sum(y z^T)`, including the affine bias coordinate. The constructor
requires disjoint event IDs across sources. A subtraction first verifies that
every removed row's full commitment belongs to the selected original source,
then computes the single-source remainder. Canonical pooling sums precisely the
remaining integer moments, so any order of valid disjoint removals produces
the same source list, context identity and data identity. The same native
fitter then receives identical inputs; no cross-platform FP64 equivalence is
asserted here.
Removing a row twice fails the subset check instead of decreasing a count or
subtracting a second numerical contribution.

With at most 256 rows, `Q = 2^24`, `|z_i| <= 8Q`, and one-hot `y` values in
`{0, Q}`, every Gram entry has magnitude at most `2^62` and every action RHS
entry at most `2^59`. Legitimate subset removal and canonical re-pooling remain
within those bounds. The reused kernel also performs checked integer
arithmetic. Reconstructed data moments exclude the prior; subsequent fitting
adds the same common prior once. This proves an identity for admitted numerical
objects under the fixed representation, not an authorization or efficacy claim.

## Validation protocol

Five new native tests cover all 15 nonempty subsets of a four-row, two-source
fixture in both source-removal orders; exact remainder and refit equality;
restore equality; wrong contexts and changed content; remaining-source holdout
exclusion; all 16 full-source removals at the 256-row limit; and the real
single-source update constructor/proposal/replay path described above.

Qualification uses the complete published base tree, unchanged Cargo graph and
lockfile, and the original `just test -p codex-hepta-neuron --locked --offline`
entry point. The worker is limited to one CPU, 4 GiB and two test/compiler
workers. An independent ordinary-file copy of the existing 117,959,450-byte
target cache was taken while holding its original Cargo lock; the source cache
was not modified and no hard links were used.

The first preparation attempt stopped before compilation because the earlier
native source snapshot lacked the published blob-size allowlist's final
qualification archive entry. Its complete tree mismatch and failure are
retained. All other root subtrees, including `codex-rs`, matched. The exact
published allowlist blob was subsequently restored and the complete tree was
rechecked as `f0d4b5c78263793decb0d66acf9c562afc70679b` before applying this change.

Actual native results and final source identities are recorded in the adjacent
qualification receipts. No result from the parent commit is counted as a test
of this new implementation.

The new original-package run completed with **380 passed, zero failed and zero
skipped**, including all five added tests. Native test execution took 11.749
seconds; the runner including compilation and full-source hashing took 43.843
seconds. All 11,677 admitted source entries were unchanged across the run. These
are component correctness and compatibility results, not measured learning
quality or an end-to-end training-speed comparison.

The required follow-up gates also completed successfully:

| Gate | Elapsed seconds | Candidate source changed |
| --- | ---: | --- |
| Scoped `just fix -p codex-hepta-neuron --locked --offline` | 19.781 | No |
| Strict scoped Clippy with `-D warnings` | 21.349 | No |
| Final `just fmt --base HEAD` | 1.446 | No |

All four candidate source hashes are identical in the original native test,
fix, strict Clippy and final format receipts, and match the staged source.
Tests were not rerun after fix and format. Later qualification Markdown, JSON
and proof files are outside the repository formatter's input scope; no Rust,
dependency, build or formatter input changed afterward. This is a scoped
Neuron package qualification, not a whole-workspace or Bazel qualification.

`native_evidence.tar.xz` retains the full logs, admitted input inventories,
runner, initial patch packet and final source bytes. Its 32 manifested members
were individually checked after transfer. The archive is 507,632 bytes with
SHA256 `9c7a35895806fca4c34a742a6358942ad24c0b9af2343059650fb9a119db92f4`.
The full inventory JSON streams are losslessly decompressed within the archive
to avoid redundant compression; the manifest also records their original
compressed identities. No new blob-size allowlist exception is needed.
`native_summary.json` summarizes those checks, and `native_runtime_status.json`
records confirmed terminal states for the exact original native jobs.
