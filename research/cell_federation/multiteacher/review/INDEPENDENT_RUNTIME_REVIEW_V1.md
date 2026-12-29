# Independent review of the multi-teacher federation derivation V1

## Source, scope and result

Reviewed the complete 9,735-byte draft at /Users/qianqi/hepta-f83-continuation-20261227/multiteacher-federation-derivation-v1.md, expected SHA-256 84c00656105f1d9d425b8a4a71fd606412671c969b39255ec167cc793d091a77. This is a static mathematical/API review. It does not execute a learner, model, numerical control, teacher or federation workload.

The central equalities are correct under the stated fixed-cohort structure and the additional assumptions below. I found one wording counterexample worth correcting: an orthogonal transformation preserves the *same* isotropic prior lambda I; a nonorthogonal scalar multiple of an orthogonal transformation still preserves isotropic *form* after changing its scalar strength. General transformed priors are also outside the present scalar-lambda Memory API. Neither issue invalidates S'=TST^T or B'=TB.

Root's previously identified additions are necessary and accepted: finite J/Y or appropriate finite conditional entropies, support/extended-log-loss conventions, nonnegative observation weights, absent distinguishing utility observations in the two-world counterexample, and common resource units. The refinements below do not require another experiment.

## 1. Teacher mixture and optimal-risk gap

For the specified joint law p(x)p(j|x)p_j(y|x), summing over J gives p_mix. For finite Y,

R(q)=E[-log q(Y|X)]
    =H(Y|X)+E_X KL(p_mix(.|X)||q(.|X)).

The log-loss decomposition follows by adding/subtracting log p_mix on its positive support. The unrestricted identity-blind minimum is H(Y|X). A distinct unrestricted identity-aware class q(y|x,j) has minimum H(Y|X,J), so the optimal-risk gap is I(Y;J|X), not a gap in task utility.

Specify that q is a normalized conditional law. Either require q>0 wherever p_mix>0, or allow zero there with infinite cross-entropy/KL under the usual extended-value convention. Zero probability outside the mixture support need not be forbidden; forbidding all zeros can turn the stated optimum into only an infimum. Finite alphabets avoid entropy subtraction ambiguities. With countable alphabets, explicitly require the two conditional entropies in the difference finite, or state the information identity in a form that does not subtract infinities. X can remain a general standard measurable task space with the needed conditional laws.

The same model capacity assumption must hold on both sides: the equality compares two unrestricted ideal conditional families. It does not predict the risk gap between two finite quantized Cells, or guarantee that adding a teacher identifier to an implemented student achieves the ideal reduction. If X already determines the relevant teacher or all positively weighted teachers agree given X, I(Y;J|X)=0; teacher diversity alone is not proof of a positive information gap.

The two equal deterministic teachers example is correct. Its identity-blind optimum assigns 1/2 to each output. A mixture describes the pooled observed law, not which output is desirable. The two-world usefulness obstruction requires that the supplied observation sigma-field includes no outcome or other signal distinguishing the worlds. Under unit reward for the respective correct actions, the same learner chooses action 0 with the same probability p in both worlds, so its two success probabilities are p and 1-p. It cannot achieve certainty in both. An outcome channel may supply the missing information, but an arbitrary acceptance label is not automatically an unbiased or sufficiently informative utility measurement.

## 2. Exactly mergeable fixed-feature learning

Take finite real features/targets, compatible dimensions, one identical output encoding, one identical fixed feature map, lambda>0, the same W0 and finite nonnegative weights. Then S is positive definite because v^T S v=lambda||v||²+sum w_i(a_i^T v)²>0 for v!=0. Expanding F yields gradient 2(SW-B); hence W*=S^-1B is the unique minimizer.

For disjoint identity sets, sums of data terms distribute exactly. Every local S_j/B_j includes the same prior once, so subtracting (m-1) copies leaves one prior. This is valid for a finite positive worker count and exactly matching cohort/anchor/units. Workers cannot independently choose their lambda, anchor, encoder, label projection or observation weight semantics and then use that same formula.

Nonnegative weights are substantive: with scalar lambda=1, a=1, y=0 and w=-2, F(W)=-W² and S=-1, so the claimed unique minimizer fails. This is a hand-derived boundary example, not an executed control.

The duplicate-identity example is correct: two identical reported (S,B)=(2,1) pairs can mean one unique observation (solution 1/2) or two distinct observations (solution 2/3). No aggregation of those matrices alone resolves that distinction. Global identity/occurrence semantics, tombstones, conflicts and prior authorization remain outside the matrix equality. Numerical exactness of accumulated statistics does not authenticate a row or make repeated related tasks statistically independent.

The argument supports a fixed-feature quadratic subproblem. It does not make feature extraction free, infer hidden teacher weights, remove the current head-capacity restriction, or prove that asynchronous workers share a valid source-use epoch. The draft already separates these boundaries appropriately.

## 3. Coordinate transport: correct equality, two needed qualifications

For square invertible T and exact a'=Ta, W'=T^-T W preserves W^T a. Substituting W=T^T W' into the Frobenius prior gives

lambda||W-W0||_F²
 = tr((W'-W0')^T [lambda T T^T] (W'-W0')).

Thus Lambda'=lambda T T^T, S'=T S T^T, B'=T B, and
(S')^-1B'=T^-T S^-1B. These orientations are correct. The scalar objective constant is unchanged when its full prior and data definition are transported; S/B are sufficient for the optimum, while recovering exact objective values also requires the unchanged constant term.

**C1 — replace the sentence about isotropy with a precise same-strength statement.** The phrase “Only an orthogonal T preserves the isotropic prior automatically” is ambiguous if it means isotropic form. T=2I is not orthogonal, but it maps lambda I to 4lambda I, which remains isotropic. Correct wording:

“TT^T=I, equivalently T orthogonal, is necessary and sufficient to preserve the same lambda I. A scaled orthogonal T=cO preserves isotropic form with lambda'=c²lambda. A general invertible T requires the full matrix prior lambda TT^T.”

This counterexample does not contradict the displayed transport equations. As a separate algebra check, scalar lambda=1, W0=0, a=y=w=1 gives old W*=1/2. Under T=2 the correct prior 4 gives S'=8, B'=2 and W'=1/4, preserving prediction 1/2. Reusing lambda=1 instead gives S'=5, B'=2, W'=2/5 and prediction 4/5. These are symbolic calculations, not additional numerical invocations.

**C2 — distinguish this real-coordinate theorem from existing HMCELL3 support.** In the actual reviewed code, MemoryCellRidgeEpochV1 exposes a scalar lambda_raw:u64; the constructor validates 1..=2^48 and calls ExactStatistics::anchored. That implementation initializes only diagonal S entries to lambda and B to lambda times the anchor words. There is no public arbitrary-SPD prior or caller-supplied feature/statistics constructor.

The current feature profile appends the exact bias 4096 and uses actual Q12 hidden activations. A general T may destroy that fixed-bias coordinate, exceed the hidden coordinate domain, require nonintegral transformed words or change rounding. Invertibility over real numbers does not ensure a permitted HMCELL3 artifact or an exactly realizable encoded feature map. Even a valid head-coordinate algebra cannot simply bypass the private-state constructor.

State explicitly that the full-matrix transport theorem is a mathematical compatibility condition, not an implemented arbitrary-T transport entry point. Applying it requires exact actual feature equality, compatible coordinate/unit/bias conventions and numerical/shape/authorization gates. Approximate or rounded a' approximately equal to Ta needs a separate error argument. The existing retained-row expansion path can instead re-encode authorized originals; it does not license silently treating a nonlinear encoder update as a coordinate permutation.

Actual code anchors read for this review:
- work-memory-prequential/codex-rs/hepta-neuron/src/memory_ridge.rs: module ownership comments; MEMORY_CELL_RIDGE_PROFILE_V1; MemoryCellRidgeEpochV1; MemoryCellRidgeObservationV1; MemoryCellRidgeStateV1::new.
- work-memory-prequential/codex-rs/hepta-neuron/src/memory_ridge_stats.rs: ExactStatistics::anchored and the checked accumulation representation.

## 4. Resource and scheduling statements

The aggregate compute inequality is a necessary work-conservation condition when every admitted arrival is served, c_i includes its full required work, all quantities use a common fungible resource unit and long-run averages exist. If raw requests can be rejected, lambda_i must describe admitted demand or rejection work must be modeled. For heterogeneous CPU/GPU/memory/network bottlenecks, one scalar inequality is at most a relaxation; separate capacity constraints and feasible placement remain necessary.

Equality of mean demand and capacity is not a sufficient stability or latency guarantee. Burstiness, queues, synchronization, stragglers and resource fragmentation can require strict slack. The homogeneous cancellation argument is valid when per-user capacity and total per-trajectory cost remain fixed. If cohort dimensions, routing overhead, communication or verification scale with user count, that assumption must be restated rather than hidden in a constant c.

**C3 — bind the fairness count to the actual scheduling block and describe a certificate bound.** The H>=n claim is correct for one of n required scheduling blocks per completed transition and a guarantee that every block was updated within the preceding H transitions. The existing NATIVE_TRACKING.md uses t-H<=tau<t. It has four two-state Cells in an eight-scalar state: serial H=4, two-Cell batch H=2. Thus n is not automatically the number of scalar state components. If at most b required blocks update per transition, simple coverage gives H>=ceil(n/b).

With g=1-alpha, the displayed existing tracking recurrence has

C_H=((H+alpha D)nu)/g + epsilon + P_age nu,
E_floor=C_H/g.

For a target R>epsilon/g, a sufficient limiting-floor budget is

nu <= (g²R-g epsilon)/(H+alpha D+P_age g).

At fixed other parameters this certificate allows less per-transition drift as H grows. It is a sufficient worst-case certificate, not a lower bound proving every actual trajectory must deteriorate at that rate. Equality at the limiting floor also does not guarantee the finite registered terminal time meets R; initial transients must still be bounded. Different completed-transition clocks are not automatically equal wall-time or equal-work comparisons. The original tracking document explicitly states these distinctions.

## 5. Provenance and implementation claims

The main draft's behavioral-identifiability and hidden-permutation arguments are correct: finite rank-deficient features can leave nonzero null directions in W, and ordinary elementwise activations commute with a corresponding hidden-coordinate permutation. These observations are non-identifiability statements, not algorithms to reconstruct protected or unavailable teacher internals.

The current numerical Memory state explicitly delegates Replay grants, global event identity, revocation and serving adoption to its caller, and describes itself as in-process rather than a durable distributed transaction. Preserve that boundary when describing the mergeable learning subproblem. Provisional observed-text ingestion still does not itself grant Verified Replay eligibility or independent utility.

Section 6's author-code/proceedings statements were read as part of the draft but their external primary sources were not independently fetched again in this review. Root's recorded pinned-code/proceedings provenance remains their evidentiary basis. This report does not add an independent reproduction, timing result or author-code audit and copies no external code.

## Disposition and retained read error

Accept the central equalities after the already identified finite-entropy/support/nonnegative-weight/utility-observation/common-unit assumptions. Make C1's same-prior wording correction; add C2's actual scalar-prior/Q12 interface boundary; use C3's scheduling-block and sufficient-certificate qualification. No change to previously frozen experiments is requested.

One read-only h_view request supplied a string to its regex boolean field and returned INVALID_ARGUMENT before reading or modifying the file. Its original error is retained as READ_ERROR_V1.json. The complete 155-line NATIVE_TRACKING.md was then read through ordinary bounded line access. This was a reader-argument error, not a mathematical, model or test failure.

No model, solver, experiment or new Fraction control was executed for this review. The V1 source remains unchanged.
