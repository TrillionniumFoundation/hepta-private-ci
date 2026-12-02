# Structural constraints and causal diagnostics for direct weight repair

This note supplies mathematical conditions for the original85-input,48-tanh-unit,4-head program. It does not report a new model evaluation, candidate, value solve or market result. It distinguishes exact real identities from the actual stored-word program.

The source reference is [HeptaRuntime08c9302, semantic encoder](https://github.com/TrillionniumFoundation/hepta-runtime/blob/08c930228e141cbe92ed07a985ce25b303ced11d/src/mcp/weight_semantic/lib.rs) and its [policy evaluator](https://github.com/TrillionniumFoundation/hepta-runtime/blob/08c930228e141cbe92ed07a985ce25b303ced11d/src/mcp/weight_semantic/policy.rs). The intended application is an isolated research artifact. No active model or trading state is modified.

## 1. Why an output nullspace is not a hidden-layer programming license

Let T act coordinatewise by tanh. Suppose an invertible real matrix A obeys

T(Az)=A T(z)

on an open neighborhood of the origin in R^m. Then A is a signed permutation matrix.

To prove this, compare the cubic Taylor coefficients using tanh(x)=x-x^3/3+O(x^5). For row a of A,

(a dot z)^3=sum_j a_j z_j^3.

The coefficient of z_i^2 z_j, for i different from j, is3a_i^2a_j on the left and zero on the right. Thus every row has at most one nonzero entry. The coefficient of z_i^3 gives a_i^3=a_i, so any nonzero entry equals+1 or-1. Invertibility forces different rows to use different columns. Conversely, oddness and coordinatewise application show that every signed permutation satisfies the identity.

The signed-permutation statement is an exact-real algebraic symmetry. Applying a permutation to hidden units and head columns can reorder the head reduction in the actual floating-point program. Reassociated additions can change the final words, action ties, or downstream values. A native equivalence claim therefore also needs either the identical original reduction program or a separate actual word/action/value certificate. This theorem supplies neither automatically.

This theorem concerns a linear mixing that commutes with the activation on an open set. It is not a classification of every network equivalence on a finite data set, every degenerate output readout, or transformations that change several layers in other ways. Its relevance is precise: a rank-three Q readout can have a45-dimensional activation nullspace, but an arbitrary rotation into that nullspace cannot generally be pushed through48 coordinatewise tanh units as a weight-preserving gauge.

For a ReLU circuit, identifiable integer thresholds can instead expose a direct symbolic rewrite. The completed public transporter repair is documented in [the exact replay results](../coolmc_exact_replay_20261202/RESULTS.md). That mechanism should not be assumed for a dense tanh checkpoint.

## 2. Replacing one hidden feature: exact readout obstruction

Consider a finite captured domain of n states. Let H=[h_0,...,h_47,1] have full column rank49. Replace h_j by a new vector v. Let K be the span of the other48 columns, including the constant. If v is outside the column space of H, then

col(H) intersect col(H_replaced)=K.

Indeed, if k+a h_j=k'+b v with k,k' in K and b nonzero, then v lies in col(H), a contradiction. Hence b=0 and, by independence of h_j from K, a=0. The reverse inclusion is immediate.

An old Q vector H beta with beta_j nonzero therefore cannot be reproduced exactly by any readout on the replaced feature matrix. This remains true even if every readout coefficient and bias is allowed to change. If any of the three Q heads has a nonzero coefficient on the replaced feature, all three exact Q vectors cannot simultaneously be retained under these hypotheses.

These are conditional statements. Full rank and the new vector's independence must be established for the actual captured domain; they are not consequences of a width count alone. Failure of exact score retention also does not imply a loss of policy value: a score change may preserve every action or improve actions.

### A checkable lower bound

Let lambda be any nonzero exact vector with lambda^T H_replaced=0. For an old desired vector q,

||H_replaced beta' - q||_infinity >= |lambda^T q| / ||lambda||_1.

This follows from Holder's inequality and holds for every new readout beta'. A small exact dual witness can establish an unavoidable error without searching all readouts. It is different from a numerical solver returning an infeasible status.

For the actual floating program, let the captured old output q_native consist of exact represented F64 values. Suppose every admissible candidate readout has a proved uniform arithmetic-error bound E after the native dot and bias operations. Then

||q'_native-q_native||_infinity
>= |lambda^T q_native|/||lambda||_1 - E.

Here H_replaced contains the represented captured hidden values, treated as exact dyadic numbers. The candidate arithmetic error must be bounded over the permitted coefficient set. An unrestricted readout has no finite uniform E merely because its activation values are bounded. This version does not require pretending that the old native output equals an unrounded real dot product.

A lower bound above a declared Q-displacement budget excludes that budgeted readout family, not all weight edits or all policies with nonnegative value difference. No such new numerical witness is claimed by this note.

## 3. The exact-real future-state quotient excludes sunk charges

In the cited program, public feature3 (zero-based) is state.charges. Its first-layer addresses are85*j+3 for j=0,...,47. The learned encoder receives actual accumulated charges. The teacher's Key contains tick, remaining budget, broken status, pending request and observation history. Its recursive value calculation explicitly sets charges to zero; it also derives elapsed time from the public durations at the current tick.

Fix one public world. Work first with exact real arithmetic, the same physical transition law and the stated objective: STOP yields zero, terminal Call/Put rewards depend on the deadline posterior, and only future READ/REPAIR/latency increments are charged. For any two decision states with the same Key, the optimal future value is equal regardless of their accumulated charges.

The proof is backward induction over the at-most-six decision boundaries. At the deadline the posterior and legal terminal actions coincide. At earlier boundaries, legal actions, due observations, outcome probabilities and future action costs depend on the shared future state and public schedule. Adding a previously incurred constant to charges does not alter a real increment. Successors again have equal future keys. Their action values and maxima are therefore equal.

This theorem does not say that historical observations are irrelevant. They determine the posterior and are retained in the key. It also does not justify suppressing future transaction costs, budget, pending requests or broken-sensor status.

## 4. Why the actual F64 fee is not exactly independent of accumulated charges

The actual guard retains the represented fee RN(next.charges-state.charges). For a READ or REPAIR, let C be accumulated charges, r the represented action charge, and ell=RN(latency_price*duration) the already represented latency product, treated as an exact word in this comparison. The source computes

C1=RN(C+r), C2=RN(C1+ell), fee=RN(C2-C).

Consequently the actual fee can depend slightly on C even when the intended real increment r+ell does not. For a wait without an action charge, use C1=C and set the first error to zero.

Assume round-to-nearest, gradual underflow, finite operations and no overflow. Set u=2^-53 and eta=2^-1075. For real values represented by finite F64 operands, the standard absolute bound is

|RN(x)-x| <= u|x|+eta.

Write e1=C1-(C+r), e2=C2-(C1+ell), and e3=fee-(C2-C). Then

fee-(r+ell)=e1+e2+e3.

For nonnegative C,r,ell, a directly evaluable outward bound is

E1=u(C+r)+eta;
E2=u(C+r+ell+E1)+eta;
E3=u(r+ell+E1+E2)+eta;
|fee-(r+ell)| <= E1+E2+E3.

Use E1=0 and C1=C when the source skips the action-charge addition. All quantities, including eta, can be represented as exact rationals before outward conversion. eta must not silently round to zero in the bound generator.

For two histories with charges C and C', their fee-word discrepancy is at most E(C,r,ell)+E(C',r,ell). A valid finite-horizon value bound can propagate these errors under the same normalized transition law, using the maximum remaining error at each boundary. If the reference cost uses the unrounded real latency product, include that product's rounding error as well. Additional posterior, transition-law or terminal-reward error must be included separately; it cannot be hidden in this fee-only estimate.

Thus real sunk-cost irrelevance is a useful structural hypothesis, while exact equality of the actual F64 values needs a separate certificate. The bound provides a way to distinguish machine-scale fee variation from a much larger learned dependence, without asserting a numerical size before reading the actual captured charges.

## 5. A directly localized, gradient-free diagnostic

The proposed diagnostic consumes only the existing, fully source-bound development traces. It has not been executed.

Within each public world, group states by the exact source Key. Require every input word other than public feature3 to be identical before labeling a pair a charges-only contrast. This checks the actual encoder contract rather than inferring equality from high-level metadata. Derive legal masks and the physical branches from the same frozen source.

For every such group report:

- Group size and the range of represented accumulated charges.
- Original hidden/logit/action differences from stored native observations.
- The future-value and action-advantage Bands already authenticated for that state domain.
- A proved actual fee-drift enclosure, with all other numerical-law errors explicit.
- Whether differing learned actions have certified regret, are tied, or remain numerically unresolved.

Different Q scores alone are not evidence of worse decisions. Distinct actions can both be optimal. A harmful claim requires the corresponding value or advantage certificate. Conversely, an observed correlation between charges and a mistake does not prove that removing the feature will improve the entire model.

### What zeroing the charge column would prove

Consider the isolated patch W1[j,3]=+0 for all48 hidden units, with every other word unchanged. For two finite inputs that agree in all other words, whose charges are finite with signbit=0 (including positive zero; a numerical C>=0 test alone would also admit negative zero), all85 products and their fold results become identical row by row. In the same deterministic qualified runtime, the hidden outputs, heads and action scores are then word-identical. This is an exact native noninterference property of that patch, including the stated sign convention for zero.

It is not a value-improvement theorem. The original network may have learned compensating uses of this input, and the actual fee words have the dependence just bounded. A candidate would still require complete actual replay, action/State correspondence, all-state value checks, original checkpoint comparison and full inverse restoration. No such patch is created or executed by this note.

The analysis identifies48 precise weight locations and a causal hypothesis; it does not authorize a broad retraining run or an unbounded search over representation edits.

## 6. Consequences for the native Agent interface

The CircuitIR should expose feature provenance, parameter offsets, operation order and dependency paths. It should distinguish a proved symmetry, a sufficient perturbation bound, a finite-domain certificate and an untested hypothesis. A linear output nullspace is a descriptor of a readout; it is not an automatic permit to rotate nonlinear hidden features.

The repair session should keep three conclusions separate: parameter validity, gross policy value, and priced global utility. A same-architecture edit may change the number of future decisions. Its total inference cost therefore need not equal the baseline's. A quality delta also needs an explicit unit, law and aggregation binding before entering the NDU quality axis.

Useful stopping conclusions include a finite-family exclusion witness, a counterexample, numerical uncertainty and missing priced context. They should be retained as results of the declared investigation. None means that every possible model edit has been explored or that live returns have been certified.

## Provenance and execution status

All theorems above are derived in this note from stated assumptions and the cited source semantics. The source fixes a deadline event with antisymmetric terminal rewards; it is not a first-passage/reset theorem. The nuisance diagnostic and dual-witness calculation are proposed follow-ups, with zero new model or world evaluations in preparing this document.

The source-only and development distinctions matter: earlier native rank/representation results can motivate a test, but a new hidden vector, runtime or state domain must receive its own binding. Fresh holdout outcomes may not be recycled to select this diagnostic or its candidate.
