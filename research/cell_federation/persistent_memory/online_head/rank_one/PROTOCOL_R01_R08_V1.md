# Rank-one controls R01–R08: prospective fixture registry V1

Status: source preparation only. No control, solver, prediction, build or test has
been executed for this registry. ROOT owns R09–R12 and the final combined command,
source freeze and collector review. These controls add no dependency or authority.

## Source scope and execution policy

Implementation under review is the actual V2
`work-memory-rank-one/codex-rs/hepta-neuron/src/memory_ridge_rank_one.rs`
(SHA-256 c30340c0e901c6e80beacbb9b609f2211b996486e6a25de3edeb0d658ff72be4)
and `memory_ridge_proposal.rs`
(f25ca5e1a7224d609baa9cfe0dced0216ce8db19aff10ac47f2705be5586303f).
The exact state, fresh solve, expansion and integer finalizer remain the existing
production methods. Tests will only be written to the three new rank-one
tests/numeric_tests/lifecycle_tests files. ROOT owns core/proposal/trace and bench.

Every test starts both the old six-operation and new three-operation trace scopes
before artifact or fixture construction. Every successful test emits exactly one
`HEPTA_MEMORY_RANK_ONE_CONTROL_V1` JSON record with control, actual, trace and
rank_trace. Both scopes preserve their own partial ABORTED records on panic.
The original tests and these controls will use the eventual registered stock
`just test` command; its actual retries remain visible. There is no custom retry,
replacement fixture, hidden fallback, jitter or change of threshold after results.

Snapshots of counters are observations of the already active trace, not extra
solver calls. No wall phase sum is reported as process CPU. The whole command
retains compilation, setup, failed/accepted calls and collection cost.

All artifact tensors are complete HMCELL3 byte arrays produced and decoded with
the actual parser. Let q=4096. Unless specified otherwise:
D=H=K=1; first layer [q,0] (identity hidden); head [0,0];
lambda_raw=q^2; capacity=16; all epoch/encoder/projection/source identities are
fixed nonzero test digests. They are identity bindings, not Replay grants.
The default hard request has one ReplaceLogitsQ24([0]) row at input [0],
residual allowance 100q, full-head drift allowance 100q, L2 allowance 1,
active_generation=1 and minimum integer objective improvement 1.
These deliberately permissive finite row bounds are the same for both solvers.
Dedicated R05 controls tighten them and use strict PreserveLogits.

Each comparison uses the actual returned candidate artifact bytes, or the exact
active artifact for NoUpdate. It checks whole encoded bytes, original integer
objective, head bound and hard-guard results independently of different solver
profile/request identities and wall times. Actual predictions are made from the
decoded returned artifact, never from a floating surrogate.

## R01: exact add prefixes and real candidate predictions

Construct independent fresh exact state and cached wrapper from the same anchor.
Observe these original rows in this order, weight 1 each:

| ID byte | input Q12 | target Q24 |
|---|---:|---:|
| 1 | q | 6q |
| 2 | -q | 6q |
| 3 | 0 | 8q |

After every row, compare the complete exact state (snapshot, epoch, anchor,
statistics, identities, imports), then call each actual proposal once.
Predetermined integer head words are [2,2], [0,4], [0,5].
These follow respectively from S/q²=[[2,1],[1,2]],
[[3,0],[0,3]], [[3,0],[0,4]] and the corresponding B.
They are safely away from half-word boundaries.
Read each returned artifact on [-q], [0], [q] in each arm, exactly three actual
predictions per prefix per arm. Every update must report two diagonal and one
off-diagonal rank steps. Cached proposal has zero fresh-factor phase time, while
its earlier initialization and mutation costs remain recorded.
No adoption, authority, independent utility or speed conclusion follows.

## R02: removal, including the last positive row

Build both arms using the three R01 rows; keep all setup calls inside traces.
Remove IDs 2,3,1, in that order, using each current revision.
After each removal compare the exact state and actual proposals.
Predetermined integer heads are [1,4], [2,2], [0,0]; the last proposal is NoUpdate.
Read each actual artifact once at [q] per arm per removal.
After the last row, S/B/c must equal the separately retained initial anchor
statistics, active identities=0 and lifetime identities=3; all three identities
remain tombstones. Factor bits need not equal a freshly initialized factor.
This is removal of retained sufficient statistics, not encoder/anchor unlearning.

## R03: zero weight, retries, conflict, tombstones and finite capacity

Use capacity 2. Add ID1 at input 0, target 9q, weight 0.
It consumes a lifetime identity and advances revision but leaves lower-factor bits
unchanged and reports zero rank work. Exact active retry returns AlreadyPresent
without feature or factor work. Changing its target, then source binding, must
separately return IdentityConflict with no state publication.
Remove ID1, then exact removal retry: Applied followed by AlreadyRemoved, no factor
work, retained tombstone. Re-observing ID1 must return RemovedIdentity.
Add positive ID2 at q, target 6q, weight 1; it performs the ordinary rank update.
A new zero-weight ID3 is refused Capacity because the tombstone and ID2 already
use both lifetime slots. Each refused/retried call is retained; state and factor
bit comparisons include the original cache binding. Current factor identity
changes with a revision even when numerical bits stay unchanged.
No cache/factory reset can reclaim an identity slot.

## R04: stale and incompatible requests refuse before solve

Build one positive ID1(q,6q). Try exactly these malformed proposal requests:
wrong expected epoch; stale revision 0; wrong active digest; generation 0;
wrong encoder; wrong objective; negative minimum improvement; and a correctly
digest-bound active artifact with a zero first layer instead of the frozen
identity first layer. Check exact original typed errors, no RidgeSolve entry and
unchanged live state/factor. The active feature-map refusal is not replaced by a
caller-declared digest check.
Also call actual observe/remove with wrong epoch and stale revision, and observe
with a zero source binding. These must fail before hidden extraction/rank work.
The generation value is a required declaration here, not authenticated adoption.

## R05: original hard guards and integer quantizer remain mandatory

The primary fixture observes q->4q and q->8q (weight 1); its ordinary rounded head
is [2,2]. Run both actual solver paths under these fixed refusal requests:
- PreserveLogits at q with a nonzero global residual allowance: still exact zero
  preservation, therefore IntegerResidual.
- Maximum full-head raw drift 0: DriftBudget.
- Maximum floating L2 movement 0: FloatTrustRegion.

A separate zero-hidden artifact [0,0] uses lambda_raw=3q² and one row
input0 ->3q. Its continuous bias is 3/4 word. ReplaceLogitsQ24([q]) at input0
with strict residual0 and L2 allowance (7/8)/q passes floating movement but the
actual rounded word1 must fail QuantizedTrustRegion.

Another zero-hidden artifact uses lambda_raw=q², input0 target2^38, weight1.
The raw soft target is legal; a very large finite L2 allowance 10^6 leaves the
actual integer quantizer to return QuantizationRange. The original full tensor,
hard target range and complete head checks are not expanded to accept it.

Every refusal preserves exact state/factor. Far-from-tie requests require the
same typed refusal in both arms. There is no prediction for a refused candidate.

## R06: private numerical faults, typed errors and atomic failure

These are explicit child-module private injections, not a public factor loader.
Start from a legal cached state containing ID1(q,6q). Independently clone and
inject: missing lower entry; NaN entry; zero pivot; nonzero upper-triangle entry;
wrong cache epoch; wrong cache revision. Call a real observe with ID2 and check
the expected InvalidStatistics/NonFinite/NonPositivePivot/FactorBinding refusal.
Compare the entire original state and every floating bit after each error, so a
NaN does not make equality checks vacuous.

Additional fixed private faults:
- Scale the first diagonal by 2, keeping shape and finiteness valid. A real
  proposal must reach and fail DiagnosticResidual; no candidate is accepted.
- Set lower[0]=f64::MIN_POSITIVE. A real positive observe fails NonFinite in the
  recurrence after its exact candidate state has been prepared; original
  statistics, identity map, revision and factor bits remain unchanged.
- Replace the 2x2 factor by [8192,0,0,1]. Removing the actually present ID1 makes
  the first downdate step positive and the later pivot invalid. It must return
  NonPositivePivot and preserve the original live state/factor despite partial
  changes to the private candidate clone.
- Set exact c=i128::MAX and observe a positive row: ArithmeticOverflow before
  factor publication, with the injected live object unchanged.

No test asserts that these malformed objects can be created through public APIs.
No silent full-factor recovery is allowed on any of these faults.

## R07: registered half-word and low-lambda diagnostics

These two fixtures retain their actual allowed numerical outcomes. They are not
timing arms and do not require fresh/cached candidate equality near a tie.

H: D=H=K=1, zero hidden first layer, zero head, lambda_raw=3q², one row
input0->2q, weight1. Exact optimum bias=1/2. Use minimum improvement0,
ReplaceLogitsQ24([0]) at input0 with residual allowance q, drift2q, L2 allowance1.
Any accepted artifact must have hidden-head word0 and bias word either0 or1;
its exact objective must equal4q². Candidate and NoUpdate are both retained.
A positive improvement is not inferred from equality.

L: D=H=2,K=1, first layer [q,0,0,q,0,0], head[0,0,0],
lambda_raw=1, capacity16. Fixed original rows, each weight65535:
ID1 input[q,q] target8q;
ID2 input[q,q] target10q;
ID3 input[-q,-q] target-8q.
The two hidden columns are dependent and the anchored matrix is positive
definite but highly conditioned. Default zero-input hard request is identical
for both arms and remains the finite 100q residual/drift, L2=1, improvement1.

For each fixture, the fresh arm performs every exact observe and the cached arm
performs each registered rank observe until a typed numerical failure, if any.
After such a cached mutation failure, its remaining mutation/proposal work is
explicitly not attempted; the complete prefix and failure are retained. The
fresh arm is not rerun or replaced.

For each available final arm, run exactly one raw solve and one complete proposal
as separately declared diagnostic calls; both costs and trace entries count.
Raw solves retain actual words, each f64 bit pattern and the diagnostic report.
Accepted proposals retain full candidate identity/objectives and one actual
prediction at the all-zero input. Allow raw numerical refusal NonFinite,
NonPositivePivot or DiagnosticResidual; the corresponding full proposal can
refuse with those Solver errors, IntegerResidual, FloatTrustRegion,
QuantizedTrustRegion, DriftBudget, QuantizationRange or ObjectiveNotImproved.
Unexpected binding/configuration/statistics errors fail the test. No failed arm
is classified as a speed win. All permitted refusal outcomes are printed with
their actual values; no solver is retried with another lambda or fixture.

## R08: explicit reinitialization, expansion/merge and actual factor identity

Build the R01 state and wrapper. Explicitly reconstruct a second wrapper from its
read-only exact-state clone; count a new Initialize and FreshFactor. Both
wrappers must preserve the same exact state and accepted integer candidate.
Record both actual factor identities; equality or inequality of rebuilt bits is
observed rather than assumed.

A separately labeled private one-ULP positive diagonal perturbation keeps all
exact state bindings unchanged. It must change factor_identity and the cached
proposal request digest. The accepted candidate remains the same well-separated
integer result. This checks binding of actual numerical input, not a public
permission to inject a factor.

Disjoint merge: independently create a shard with ID4(input q,target6q,weight1).
Merge it into a read-only exact-state clone, then explicitly initialize a new
wrapper. Old wrapper stays unchanged. The merged wrapper must match a fresh
proposal of that merged state and cannot accept the old revision request.

Expansion: append first-layer column [-q,0] to the R01 state under a new explicit
epoch; use its actual returned padded anchor and state. Initialize a new wrapper
and compare to its fresh proposal. Width changes2->3 and factor bytes32->72.
The old wrapper must reject the new epoch request; a labeled private transplant
of its 2x2 factor into the 3x3 wrapper must refuse InvalidStatistics.
The expansion performs actual retained-input re-extraction and neither discovers
a novel feature nor grants source use/adoption. All old/imported/tombstone
semantics remain the original expansion API.
