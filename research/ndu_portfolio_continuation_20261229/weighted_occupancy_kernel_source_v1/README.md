# D=2 weighted occupancy kernel — source-only delivery V1

This packet implements the previously missing policy-specific occupancy-weighted path-TV calculator. The sole mathematical contract is ROOT weighted-occupancy V2 packet ca2c1e9c7ffffc082d29091314f4dade06f8e74a and unchanged contract blob 8eff4e1671ded55f052dcf3fccd07319c09df8e7. Independent theory review is packet 8f7d1c46464ea6c5386a58ec3fe504f3590b4cdd. No theory is rewritten here.

Status: authored and text/identity reviewed; **not compiled, formatted, linted or tested**. Runtime is the sole executor and Git ref writer. The source is based on complete hepta-private-ci commit 0a388cfbdf00ccbcd9adc0450d42b63611de8180. Before/after files are complete; the patch is an isolated overlay for that baseline. A newer checkout requires exact before-image verification or reviewed rebasing.

## Integration

Two existing files change. lib.rs declares a private module and explicitly exports nine data/error types plus two functions. research_moment_graph.rs adds a crate-private wrapper around its existing complete input validator; it does not construct or solve an NDU graph. Four new files hold declarations/entry points, integer validation/contraction, moment binding, and independent tests.

bind_research_occupancy_scope_controlled_v1 validates a complete ResearchMomentTaskV1, a complete visible-history policy, the finite model, and all external identities. evaluate_research_occupancy_controlled_v1 first checks exact expected scope equality and then recomputes it from the supplied task, policy and model. Both accept existing WorkControlV1. Evaluation uses one counter through all phases and the final checkpoint.

The Cell-facing boundary is declared scope/frontier, encoder, stage-model and clock identity. There is no CellKernelV1 implementation, Cell owner operation, native dispatch or new dependency on hepta-neuron. The result returns owner_dispatch_verified() == false and AuthorityPosture::DENY_ALL. These APIs prepare a research error bound; they do not select, admit or execute an online action.

## Exact input and output contract

N and Y are each 1..=4; q is 1..=20; s is 0..=20; Q=2^q; R=2^s. Initial B has four fixed slots; joint T has 4x4x4 fixed slots. Every active initial law and first-stage row is validated by subtraction from Q. Inactive entries must be zero. Every active row is checked even when its B weight is zero. There is no loop over Q or R.

The initial radius d, four first-stage radii, and 4x4 second-stage radii each distinguish Known(k) from Unknown. Known values must lie in [0,R]. Unknown resolves numerically to R and retains its flag. Inactive radius slots must be Known(0). No zero occupancy or old confidence history converts Unknown into Known.

The returned exact ratio is min(Z,Q^2 R)/(Q^2 R), where Z=d Q^2 + Q sum_i B_i e0_i + sum_ijy B_i T_ijy e1_jy. The receipt retains Z before clipping, the unreduced positive denominator, an unknown mask, complete scope, request digest, contraction arithmetic counts and completed work units. It performs no NDU backup or law-error conversion.

Each of the three nonnegative groups is at most Q^2 R <= 2^60, so Z <= 3*2^60 < 2^62. Every product and addition in Z uses checked u64 arithmetic; its final strict 2^62 guard remains explicit. The maximum Z schedule is 135 multiplications and 70 additions. Those figures cover Z only. Normalization, first-visible-law projection, hashes, work counters, denominator construction and all existing validator work are additional.

The new integer contraction and projection contain no floating arithmetic. Reused moment validation retains the existing F64 parameter-domain admission checks. The six parameter bit patterns are bound exactly. Therefore this packet does not claim that the entire moment adapter executes no floating instructions.

## Full identity and visible-history contract

The scope binds the complete existing moment layout plus all six NDU parameter words, the policy, all fixed model words and grid widths, and these declared identities/counters:

| Input | Meaning |
| --- | --- |
| cell[0], cell[1] | Cell scope and source frontier |
| encoder | Encoder/initial-memory interpretation |
| models[0], models[1] | Both complete selected model stages |
| joint_outcomes | Ordered semantic joint outcome/state schema |
| calibration.0, calibration.1 | Active calibration lineage and revision |
| clocks[0], clocks[1] | Physical and decision clock contracts, including epoch/units/mapping |
| at[0], at[1] | The corresponding physical and decision positions |

Every digest above must be nonzero. Scope equality compares all stored fields, not only its digest. The request identity hashes the exact scope and every radius tag/value. Domain tags and fixed-width framing distinguish model, task, policy, scope and request identities. A Known(R) radius and Unknown have equal numerical contributions and different flags/identities.

The policy stores the first action and a 4x4 table indexed by first ACTION and visible OBSERVATION. All actual task histories must have a valid second action, including zero-count and unselected-first-action histories. Nonexistent history slots must be zero. Neither hidden i nor hidden j is passed to an actor callback; no such callback exists in this kernel.

For the selected first action, the exact projected visible mass sum_ij B_i T_ijy / Q^2 must match the moment observation count law. Cross multiplication could require 70 bits because moment count totals may reach 1e9. The adapter instead removes the exact power-of-two gcd, requires the reduced denominator to divide the total count, and then compares the bounded integer count. Nonrepresentable or different laws reject; no rounding occurs.

The second model's complete identity and every supplied moment terminal law/cost/output contract are bound. No second transition matrix appears in the occupancy product, which is measured before that transition. Whether the supplied model identities actually correspond to an external encoder, decoder or calibrated physical system remains an external evidence obligation. A hash is an identity, not a calibration proof.

## Conditional mathematical scope

The returned Gamma is a path-TV bound only under the supplied radii's valid joint calibration event and the V2 contract's common initial-visible-memory, complete-policy and joint-law assumptions. The source does not construct that event, spend statistical alpha, migrate restart history, authenticate natural observations, prove second-model semantic coherence, or supply a cost certificate. Its scope lets a caller reject mixed inputs; it cannot turn declarations into physical evidence.

The original D=2 NDU horizon is unchanged. No extra backup is added for absorbing padding. The anchor returns Z=32 and Q^2 R=4096, hence Gamma=1/128. The already-reviewed conditional NDU conversion 7/256 belongs to the separate theory contract and is not recomputed by this kernel. A policy-specific Gamma is not directly inserted into an ordinary scalar Bellman recursion.

## Review and qualification boundary

Production fields and modules are private; exports are explicit. New data arrays have fixed capacities. The reused existing moment validator bounds the dynamic task tree and its binding bytes before accepting it. Source-only tests exercise exact anchors, domain refusal, identity mismatches, visible-law coherence, unknown flags, and work-control failure. They never invoke an NDU solver or provider.

The authored source delta is divided into three production logic groups and one test file, each below 500 lines. Runtime must perform repository formatting/lint/test gates and freeze any resulting source changes under new identities before claiming executable qualification. Existing crate test assertions are retained in style without adding a dependency solely for colored diffs.

A shared-disk ENOSPC prevented the first attempt to create this artifact directory. No candidate file was created by that failed mkdir. When space became available, complete files were materialized and identity-checked. The earlier unrelated 0-byte peer-review artifact remains preserved and excluded.
