# Independent review of R16 residual certificates

Reviewer: literature/math agent, independent of the R16 implementation author.
Status: protocol, residual-certificate implementation, replay control flow and
fallback accounting reviewed. No blocking numerical finding on the versions
below. This review covers proof, source and independent small-system checks;
the complete real-data measurements are separately reported. No large replay
was rerun by this reviewer.
Reviewed `residual_guard.py` SHA256:
`03c2efcd0eb7a7a34401e04247aa2b93a450b564ac05b8a68008322beacd8227`.
Reviewed `replay.py` SHA256:
`a7b454f62499e5692f79cb34fa920aa6fceb25f16297d6454087faa76138094d`.

## Mathematical result

Let `G=λI+Σ_live x_i x_iᵀ`, `λ>0`, and `T=Σ_live x_i y_iᵀ` be exact.
Thus `G≽λI` and the ideal ridge solution is `W*=G⁻¹T`.
For an integer candidate matrix `Q`, positive denominator `D`, and exact
integer residual `R=GQ−DT`,

`Q−DW*=G⁻¹R`.

For two output columns `a,b`, let `m=xᵀ(Q_a−Q_b)` and `r=R_a−R_b`.
The ideal score gap obeys

`D xᵀ(W*_a−W*_b)=m−xᵀG⁻¹r`.

By the spectral norm bound and Cauchy–Schwarz,

`|xᵀG⁻¹r| ≤ ||x||₂ ||r||₂ / λ`.

Therefore the protocol's condition `m>0` and

`m² λ² > (xᵀx)(rᵀr)`

rigorously certifies a strictly positive ideal score gap. The positive-gap
check is essential before squaring. Equality at the squared boundary is
insufficient for strict dominance.

When `m=0` and `r=0`, the ideal scores are exactly equal. A claimed argmax
must compare against every competing column and apply the stated first-index
rule to ties. Merely certifying one competitor or allowing an arbitrary
tie winner would not certify the full argmax.

When `T=0`, positive definiteness gives the exact solution `W*=0`.
Returning action zero under the first-index rule is directly justified even
if a floating recursive candidate has drifted. This certifies a decision;
it does not repair or certify the candidate weights/inverse covariance.

## Numerical semantics that must be preserved

1. Binary64 transcription must use each finite float's exact dyadic ratio
   and a common power-of-two denominator. Arbitrary precision integers are
   required for `GQ−DT`, score products and squared comparisons.
2. Q24 nearest rounding with ties away from zero must be computed from the
   exact ratio, rather than using binary floating multiplication followed by
   Python's ties-to-even `round`.
3. The Q24 certificate compares the quantized candidate's argmax with the
   ideal real-valued ridge argmax. It does not solve or certify the optimum
   of the different integer-constrained Q24 training objective.
4. Exact integer scoring of binary features plus bias corresponds to an
   unbounded integer accumulator, or a specified accumulator proved not to
   overflow. It must not be equated with arbitrary saturating/wrapping native
   arithmetic. The protocol already disclaims native CellHeadV1 execution.
5. The λ bound comes from exact nonnegative live-row accounting. A caller-
   supplied λ or a rounded floating Gram matrix alone does not establish it.
   Add/remove membership, duplicate IDs and row binding matter to this premise.
6. The supplied `X` is actually `uint8`. It must be widened before matrix
   multiplication to construct exact sufficient statistics; NumPy `uint8`
   dot products otherwise wrap. The fixed data dimensions bound int64
   statistics safely, but not arbitrary candidate/residual big integers.
7. A Cholesky solution or BLAS argmax is a measurement comparator. Fallback
   remains uncertain unless the same independent residual certificate passes
   for the fallback candidate or an exact special case applies.

## Independent algebra check already run

`review_certificate_oracle.py` shares no certificate code with the R16 author.
It constructs 250 small positive-definite integer ridge systems and solves
them using independent `fractions.Fraction` Gaussian elimination. Across
3,750 perturbed dyadic candidates with denominators `2^0`, `2^4`, `2^24`,
`2^53`, and `2^1074`, it accepted 2,234 decisions and refused 1,516;
all accepted decisions matched the exact rational first-index argmax.
The systems included 19 with exact maximum ties and seven with positive
top-two gaps below 0.01. No false certificate was observed.

This numerical check supports the implementation plan but is not the proof;
the algebra above is the proof under its assumptions. Full results:
`certificate_oracle_results.json`.

## Implementation review and independent checks

The implementation matches the reviewed proof. Binary inputs are validated
and widened before sufficient-statistic matrix products. Row identities are
unique and current membership is checked before removals. At most one million
live rows and ridge at most one million keep Gram/RHS entries in int64 range.
The residual multiplication uses signed limbs: each individual int64 dot has
an absolute-sum bound below `2^63−1`, then contributions are recombined with
Python integers. Norms and squared margin comparisons use Python integers.

Binary64 transcription uses exact integer ratios. Q24 uses exact rational
rounding with ties away from zero. The actual implementation restricts
quantized coefficient magnitude to eight and width to 128; binary sums are
therefore at most `128·8·2^24=2^34`, safely within signed int64. This justifies
the stated research reference arithmetic, without implying a native backend
was executed.

The standalone independent `test_residual_guard.py` solves 100 small systems
with Fraction Gaussian elimination and exercises full, partial-withdrawal and
complete-withdrawal states. It checked 14,400 candidate decisions: 12,372 were
accepted, 2,028 refused, and every acceptance matched the exact rational
first-index argmax. The acceptance count includes 4,800 exact-zero-RHS
decisions. It separately confirmed uint8 inputs with count 600, positive and
negative Q24 half cases and their adjacent floats, exact transcription of the
smallest positive subnormal and largest finite binary64 values, NaN/infinity
rejection, refusal on equality at the strict squared threshold, and limb
products through 2,100-bit numerators against independent Python-int sums.

Results are in `test_residual_guard_results.json`. This is finite regression
coverage alongside the proof, not a statistical estimate that every possible
implementation behavior was tested.

Witnesses explicitly certify a stored snapshot. Their `version` records the
state version; `decide` does not enforce freshness against a later state.
The replay builds/uses each witness for its intended state with no mutation
between certification and fallback. The final witness dataclass is frozen,
its internal arrays are read-only, and diagnostic properties return copies.
This improves ordinary snapshot discipline. The Python reference is still
not a tamper-resistant or production authorization boundary, as its module
header states; no authenticity claim is made.

## Replay and fallback accounting

The runner verifies the inherited R15 source and dataset digests before loading
only the six named baseline functions. It validates binary data before widening
and converts the floating comparators separately. Predictions are issued before
each addition and after each removal, matching the stated batch protocol.

An unresolved candidate causes an actual Cholesky solve of the same exact
state's floating transcription. The fallback must then pass a fresh residual
certificate under the same binary64/Q24 profile. Otherwise its action stays
`-1` and status stays zero. Candidate certification, exact-zero solution,
fallback certification and remaining refusal are separately counted.

Independent branch checks exercised both outcomes. A wrong all-zero candidate
on a one-row class-1 task was refused, then the solver candidate certified
action one. In the exact tie system `G=3I`, `T=2I`, `x=(1,1)`, both candidate
and fallback have nonzero dyadic residual differences and the code correctly
returns unresolved `-1`, instead of treating a floating argmax as an oracle.
Results: `replay_fallback_review_results.json`.

Measured total CPU/wall time includes integer state updates, recurrence,
conversion/residual work, exact decisions and actual fallbacks. Stage timers
are disjoint; loop/allocation/snapshot overhead remains in the reported
unattributed measured CPU remainder. The exact state reconstruction diagnostics
are explicitly outside measured execution. Preparation is excluded for all
compared methods. These are one-repeat local timings; no general speedup
claim follows, particularly when the certified method refuses some decisions.

The report labels disagreements against floating `resolve` as diagnostics;
it does not treat them as a mathematical certificate failure. This is correct.
If the full replay finds such disagreements, the corresponding query/state
must be inspected before attributing the difference to either implementation.

## Optional tighter witness if refusal becomes a concrete problem

This is not required for the initial R16 implementation. A dyadic vector
`v/E` approximating `G⁻¹x` yields exact `s=Ex−Gv` and

`E D gap = (mE−vᵀr) − sᵀG⁻¹r`.

With `h=mE−vᵀr`, `h>0` and `h²λ²>||s||²||r||²` also certify dominance.
This can be tighter but requires additional exact witness construction,
cost accounting and tests; no performance improvement is asserted.

## Scope of a successful R16 result

R16 may close the use of an arbitrary fixed gap epsilon as an acceptance
criterion, and may remove uncertified action changes caused by floating
withdrawal drift. It cannot close data permission, privacy, full model
efficacy, network scalability, HIA performance, native deployment or PoUW
consensus. The real dataset is already exposed, so its replay is a numerical
verification experiment rather than an independent efficacy confirmation.

## Independent scientific review of the system report

Reviewed `/workspace/scratch/f14e5a18275d/research/SYSTEM_REVIEW.zh-CN.md`,
initial SHA256 `1062e602d0348eba008d601231f8768754aa29d681e5593bd5ae4ff413822f10`.
The reviewer did not edit that report. Its principal scientific conclusions
and its attributions to DAgger, MT-SDPO, Petals, Decoupled DiLoCo, EMMET,
AlphaEdit, the WSP author report and Edits Without Abilities are supported by
the primary materials inspected. In particular, the report does not mistake
teacher oracle performance for an implementable router, confuse a central
DiLoCo synchronizer with permissionless Byzantine training, or claim that
closed-form weight insertion makes MEMIT's entire pipeline gradient-free.

The following concrete corrections/clarifications were sent to the author:

1. **Constrained update formula:** specify a standard orthonormal null-space
   basis `PN=0` and `NᵀN=I`. Mere orthogonality without unit normalization does
   not justify the displayed `λI`; a general full-column-rank null-space basis
   instead produces `λNᵀN` in the reduced normal equations.
2. **R16 prior:** explicitly state `W0=0` before defining `T=XᵀY`. The preceding
   section allows a general anchor; for a nonzero anchor, the normal-equation
   RHS is `XᵀY+λW0`, and zero data cross-statistics alone do not imply a zero
   ideal solution. The actual R16 implementation uses zero prior correctly.
3. **Observable teacher access:** say that text/action traces alone support
   behavioral imitation; distribution distillation additionally requires the
   relevant teacher probabilities and an aligned output representation. The
   MT-SDPO citation supports the selection principle, not a claim that every
   external closed agent exposes all of that method's supervision signals.
4. **Information-value nonnegativity:** explicitly hold the feasible action
   set fixed, allow ignoring the message, and assume integrable utility and
   an uncharged information-acquisition step. Net value after communication
   or acquisition cost need not be nonnegative, as the report already says.
5. **Foundation-model criterion:** frame disabling teachers, old-answer
   retrieval and hand-authored planners as an ablation to measure the new
   model's own capabilities, rather than a universal definition of foundation
   models. An augmented system and its standalone learned component should
   have separately reported performance.
6. **Sequential evidence example:** state `K0=1` and `α∈(0,1)` for the claimed
   crossing-probability bound. Predictability of `η_t` and the conditional
   mean condition on `D_t` are already present and sufficient for the stated
   nonnegative-supermartingale example.

The report is appropriately cautious about offline imitation's state coverage,
finite-feature capacity, exact unlearning of a fixed readout versus deletion
of all downstream information, and utility versus resource-hardness proofs.
No further broad redesign was requested on the basis of this scientific review.

### Verification of the author's corrections

The author incorporated the six requested clarifications. The resulting report
SHA256 observed by this reviewer was
`9960f43d3867976740a6c21c2b8948ca6882ddcc1b79ea457c64a60e9f1a06ad`.
The orthonormal-basis and zero-prior conditions are now explicit, the
information-value and supermartingale premises are specified, black-box access
is distinguished from teacher-distribution access, and the standalone-model
ablation is no longer presented as a universal definition of a foundation model.

## Limited review of post-hoc dual refinement

Reviewed `dual_guard.py` SHA256
`da39c1c91aae5038da1a824ed27c95e342808f883092a53781f8d3e32c8654bc`.
With `e=GS−Ex` and `c=Em−Sᵀr`, the identity

`DE·true_gap = c + eᵀG⁻¹r`

is correct; it uses the opposite residual sign to the optional witness written
earlier in this review. The acceptance condition `c>0` and
`c²λ²>||e||²||r||²` is consequently sound for positive D and E and the same
exact ridge system. The code checks all competitors and first-index exact ties.
The approximate solver's accuracy is not assumed: its result is transcribed
and its residual checked exactly.

This reference takes a coherent snapshot under its single-threaded calling
contract. The current driver supplies a pure numerical solver and does not
change the state while obtaining its primal/dual witnesses. The helper does
not establish lock-free or transactional safety against concurrent state
mutation; that behavior is outside the reviewed contract. Root assigned the
other independent reviewer the final driver and selected-panel cost audit,
so this review does not duplicate that work or its large replay.

The original arithmetic-profile results must remain unchanged. Post-hoc
certificates refine previously refused Cholesky fallback candidates; they do
not turn the original profile into an originally all-certified run or imply
fresh task-generalization evidence. Any such scope expansion would be invalid.

## Additional finite representation diagnostic

At the parent's request, a separate frozen protocol and a 136-line CLI were
written under `capacity/` before enumerating the pinned dataset's collision
counts. The diagnostic computes the tight empirical bounds
`sum_x max_y n(x,y)/N` and
`(1/O) sum_x max_y sum_o n(x,o,y)/N_o`, plus owner-conditioned diagnostic
bounds. Independent direct enumeration of 896 predictors across 13 small
examples agreed with the formulas and their weighting distinction.

The complete exposed message data contains 7,519 distinct X vectors. Of these,
591 have conflicting recorded labels, covering 2,790 rows. Any single fixed
X-only deterministic predictor must mismatch at least 914 of 15,607 recorded
labels: its row-weighted oracle bound is 94.14365%, and its owner-equal-weight
bound is 94.98224%. Supplying owner as an additional diagnostic input raises
these bounds to 96.43750% and 96.84859%, respectively, but still leaves at least
556 row mismatches. This is not a trained model result, a business-outcome
bound, a bound on predictors with recurrent/time context, or a new-user claim.

The report explicitly cites R15's earlier static-order-panel ceiling analysis.
That analysis uses different encoding/labels and a card-level objective; this
work is an extension/check on the 27-label message data, not a claim that the
collision argument is novel. No R16 data or source was changed.

Frozen capacity source SHA256:
`100a0b84626aee250494ed4e0b60a6f13739c44d8c123526fbd0490081ee1e3f`.
Frozen capacity results SHA256:
`01b26604d4308487f1feeac001872a7fc9577f815f5dd31d6885c8143fccdcac`.
