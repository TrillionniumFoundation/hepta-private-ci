# Original4324 Belief edits constrained by the complete native policy

Status: DESIGN ONLY. No new LP, candidate, model forward, world, or owner call has run under this family.

## Purpose and distinct hypothesis

The original4324 single-row study is complete and retained as EXACT_SELECTED_ROW_OUTER_EMPTY. It selected row11 once, authenticated all59,256 baseline readouts, and found incompatible necessary beta requirements. It did not produce a candidate. That result excludes its selected-row/local-safe family, not arbitrary original4324 edits or compensated full-policy improvements. The present study is separate: all body parameters, all three Q heads and all physical parameters remain bit-identical. Only the original Belief48 coefficients plus bias may change.

The goal is to reproduce the already frozen analytic-terminal-permutation policy on the same disclosed128-world cohort. The target action is taken from the actual source-bound131 traces, not regenerated from new world data. Every old continuation action remains unchanged. At an old terminal decision, the target is the certified normalized-posterior direction, with the old direction retained wherever the original structural policy retained it. The frozen actual cohort has no old STOP decisions and no ambiguous terminal Bands; admission checks these facts rather than assuming them for other data.

This is action-constrained fitting from disclosed development labels, not a claim of data-free editing. The old full-Bayes affine infeasibility certificate required correct posterior sign at continuation states as well. Those sign constraints are absent here; that certificate does not exclude the present action family. No fresh512 or final1024 information is read.

## Actual decoder and ideal affine constraints

Write H=(h_0,...,h_47,1), with every hidden word in[-1,1]. Let w contain the49 Belief words. The ideal logit is z=H w and ideal signed confidence is f(z)=2/(1+exp(-z))-1. Native action scores are STOP0, the three fixed Q words, and the two terminal words constructed from the native sigmoid. Actions use strict > and the first legal index. Both terminal actions are legal in this source profile.

For an old continuation winner i, q=Q_i is strictly positive because legal STOP0 wins an equality at zero. Fixed Q-vs-Q ordering and ties cannot change when H and Q parameters are unchanged. If0<q<1, retaining i in the ideal decoder is equivalent to

    -L(q) <= H w <= L(q),    L(q)=log((1+q)/(1-q)).

The endpoints are included because every continuation index precedes both terminal indices. If q>=1 this imposes no ideal restriction, and native finite terminal scores must still be explicitly checked.

For an old terminal state, let c=max(0, all legal Q scores). Its old terminal win implies0<=c<1. Set y=+1 for target action5 and y=-1 for target action4. Reproducing that terminal action in the ideal decoder requires

    y H w > L(c).

This inequality is strict: the STOP/continuation indices precede4 and5. A target terminal needs strictly positive confidence when c=0. This protocol does not call an unreviewed index CALL or PUT.

Any old STOP row would require special zero/tie treatment; the current frozen cohort contains none. A source/input admission failure is recorded and does not authorize dropping such a row or changing this contract.

## Exact rational log enclosure, not a libm error claim

The threshold computation will not use a rounded host log as a proof premise. Given an exact binary64 q in[0,1), form r=(1+q)/(1-q) exactly. Choose integer k so r=2^k t with1<=t<2. Let x=(t-1)/(t+1), so0<=x<1/3. Then

    log(t)=2 sum_{n=0}^{63} x^(2n+1)/(2n+1) + R,
    0 <= R <= (9/4) * 3^(-129)/129 < 2^-192.

The same series at x=1/3 encloses log2. A fixed2^192 integer grid encloses each power, product, division and partial sum by floor/ceiling integer arithmetic. The remainder is added upward. Adding k times the log2 enclosure yields an exact rational interval for L(q). The q=0 case returns exact zero. The range reduction and remainder inequality are checked with integers, and no model score is recomputed by this routine.

The final LP right-hand sides are rounded inward to binary64 and saved as exact supplied words. The high-precision threshold calculation establishes a mathematical logistic boundary only. It does not establish a uniform error or monotonicity bound for the installed native exp implementation.

## Finite parameter budget and fold protection

The new family is declared before its first solver: every one of the49 candidate Belief coefficients lies in[-8,8], with at most49 actually changed stored words. This finite numerical cap is not a user-imposed global norm bound and is not an exclusion of larger Belief edits. It admits the original head, keeps every real partial dot and bias below392 in magnitude, and avoids mathematical exp overflow/underflow over the resulting logit range. Minimize L1 displacement from the original head within this family; large parameter changes are penalized directly rather than made a hidden second objective.

The native guard radius is fixed before solving from source weights alone:

    R^2 >= sum_i (8+abs(w_original_i))^2.

Use the smallest nonnegative binary64 R whose exact square covers that rational sum, verified against its predecessor. Every candidate inside the declared box satisfies this radius. Record the actual joint4324 norm, Belief-relative norm, L1 and Linfinity displacement separately. No outcome-dependent radius expansion or clipping of a returned coefficient is allowed.

For u=2^-53, eta=2^-1075, and gamma100=100u/(1-100u), every actual48-term reduction plus bias obeys the conservative absolute bound

    abs(z_native - H w) <= E = gamma100*392 + 100*eta/(1-100u),

under the already bound nearest-even, gradual-underflow and finite arithmetic profile. At most100 rounded operations are covered, including conservative treatment of gradual underflow. A fixed numerical representation of E is rounded upward after its exact rational derivation.

Use a predeclared ideal-logit margin m=2^-30. The LP's sufficient ideal constraints are

    continuation: +/- H w <= lower_L(q) - E - m,
    terminal:     -y H w <= -upper_L(c) - E - m.

Thus, if the supplied rows hold exactly, the actual rounded logit lies at least m inside the correct mathematical-logistic region. This protects the affine-fold rounding and strict ideal tie boundary. It is not asserted to protect an unbounded native exp error. No empirical handful of sigmoid tests is promoted to a global libm theorem.

If a continuation's contracted interval is empty, report that exact inner-family limitation. Do not call it impossibility of the uncontracted action family or skip the row. There is no adaptive margin reduction. All endpoint row residuals are recomputed exactly from the one represented endpoint; a numerical status0 is not an exact feasibility/optimality certificate.

## One LP and one candidate

Variables are49 candidate weights and49 nonnegative L1 epigraph coordinates. The49 model parameters are the only trainable quantities. Epigraph rows implement t_i>=abs(w_i-w_original_i). Use one scipy.optimize.linprog call with highs-ds, presolve enabled, one thread, parallel=false, random_seed0, time_limit120s, maxiter10000, and primal/dual feasibility tolerances1e-10. The exact current SciPy1.16.3/HiGHS1.8.0 binary and wrapper pins are inherited from the previously qualified environment and rechecked before/after this attempt.

There are at most2 rows per State plus98 epigraph rows. Preallocate numeric CSR/CSC arrays, save all supplied coefficient/RHS/bound words and row identities, and avoid millions of Python triplet objects. Matrix construction and integer threshold calculations are charged. No second phase-I, second optimizer, alternate objective, regularization fit, rescaling, weight clipping, or ULP nudge is allowed.

One finite returned endpoint may proceed even if the solver did not certify an optimum, provided it lies in the declared coefficient box, is serialized directly to the original49 words, and all immutable-parameter/finite/radius gates pass. Exact violations of the sufficient inner rows are retained; they invalidate an inner mathematical-feasibility claim, not by themselves the later actual native action/value measurements. No endpoint means no model evaluation. A numerical infeasibility or timeout is UNPROVEN for both the exact uncontracted affine family and the actual native program. Returned marginals are archived, not described as an exact Farkas certificate.

## Independent complete native acceptance

Use the unchanged source860 full original4324 exporter already built and intaken on ROG. It accepts full checkpoints and original public-world JSON, regenerates every State, and computes both complete bodies and heads. It accepts no caller-supplied H, logits, actions, graph or PASS flag. This study does not use the row-replacement partial helper.

For all128 worlds, independently verify State bijection/root identity, all baseline H49/head4/score6 words against the frozen131 trace, all candidate H49 words equal the baseline, and all three Q head/score words unchanged. Compare physical bank9, endpoint Bands, branch identities/probability Bands and fee words. Check the exact serialized patch contains only the original Belief49 positions.

Recompute each actual candidate winner from its native score words and legal mask. It must equal the frozen structural target action at every State. Preserve numerical ties and signed-zero distinctions explicitly. Native terminal decisions must win their actual strict comparisons; continuation-to-terminal equality is allowed only where the actual first-index rule preserves the continuation. These finite, complete comparisons establish the relevant F64 action contract without assuming a global libm error theorem.

Continue the registered128 audits after a word or target-action mismatch so coverage and current-native value results remain complete if resources permit. Operational failures stop the prefix without retry. Independent exact-rational normalized value DPs and the coupled Delta intersection use these actual new actions, never transplanted old-strategy values. Require all-State gross noninferiority, no unresolved States and a strict pooled lower gain above2^-20. Matching the frozen target policy predicts equal value to that policy under the same graph, but this is a conditional theorem and not a prefilled measured result.

Only complete identity, all target-action matches, support/norm, value and resource gates permit one pooled existing original4324 typed-owner roundtrip. The owner independently re-encodes the candidate, derives the patch, validates and restores complete original container bytes. Audit candidate/inverse artifacts before interpreting quality, including refused quality. There is no production pointer adoption.

## Value, optimality and NDU scope

With the same continuation actions at every State and only terminal labels changing, the old and new policies have identical decision paths under coupled completions. Terminal4 and5 both stop. Therefore their number of decision-body calls, hidden folds/tanh, four readout folds and sigmoid calls is identical on every path. The corresponding top-level primitive-work vector difference is exactly zero, conditional on the complete target-action and unchanged-source checks.

This does not prove equal microseconds, cache behavior, energy, libm internal branches or monetary utility. The49-word edit and LP have setup cost. Net valuation remains Unpriced until actual host/price/unit contracts are supplied. Zero-gross States still cannot absorb a positive allocated setup cost without an explicit global/amortization objective.

If the exact target policy is reproduced, the candidate attains the same gross optimum in the previously stated terminal-permutation family on this cohort. The LP minimizes a surrogate parameter-edit norm numerically; it does not optimize all NDU, all model weights, unseen States or all continuation policies. Same-cohort fitting is not generalization evidence.

## Resources and no-retry boundaries

Proposal:180 CPU seconds,360 cooperative wall seconds,2GiB, one solver with120s internal limit; outer host supervisor420s. Full qualification:300 CPU/300 cooperative wall seconds,2GiB, at most128 audits plus one conditional owner; outer supervisor360s. Final serialization is separately retained in outer elapsed evidence. Source/runtime/input checks and cleanup are included in cooperative budgets. Every request is durably recorded before launch, and exceptional process groups must be confirmed absent before any later request.

Maximum neural work is4N complete bodies,16N readout folds,192N tanh and4N sigmoid calls for N=59256. No partial row network work occurs. The actual prefixes and the reused131 labeling/representation cost are reported separately. Inputs/source/cost accounting, complete private evidence and safe aggregate outputs are preserved on both success and failure.

