# Frozen deployed BP4 Belief with conditional Q147 projection

## Exact question

Can the 147 continuation-head weights be moved closer to the original R checkpoint while retaining BP4's **actual deployed F32 Belief49**, the same 272 selected states, the same safe sets/witnesses, and the same 1526 semantic constraints? The full actor body, physical template, legal masks and world graphs remain fixed. This question does not ask for a global NDU optimum or an optimum over representations.

The comparison includes the inherited cost of BP4: its Belief row and starting Q were previously produced by training. A gradient-free conditional Q repair is not a replacement for that historical training.

## Conditional convex problem

For each selected feature vector h, the six scores are

    (0, Q1 h, Q2 h, Q3 h, c4, c5),

where c4 = -tanh((B h)/2) and c5 = tanh((B h)/2) for the fixed deployed BP4 B row. The repository's existing rational Taylor enclosure evaluates these mathematical constants with outward 96-bit intervals. The original Actor's stored terminal-score words are used separately for the deployment error bound, and their bit equality is independently checked over all 71,433 states during final replay. The mathematical interval and the floating-point Actor are not conflated.

Each original fixed witness w versus unsafe legal action u yields a linear inequality

    a_i Q + c_i >= SM,  SM = 2^-14.

There are 981 such comparisons. The remaining 544 trust inequalities are constant after B is fixed. The one total-head radius inequality is checked exactly on the complete 196-word head. The one solver invocation minimizes

    1/2 ||Q - R_Q||^2

with each terminal constant replaced by its rigorous lower bound and the comparisons strengthened by an explicit, fixed numerical reserve 2^-32. BP4 must satisfy this strengthened problem before solving. The original SM problem is separately checked with exact rational arithmetic and terminal enclosures after solving. No constraint is weakened and no witness is reselected.

The radius is handled after projection: a valid projection with objective below BP4 has no larger Q distance, and B contributes the same constant distance. This does not make the radius redundant for every feasible point. All 1526 original constraints are explicitly rechecked. If this implication's premise or any adoption gate fails, the retained selection is BP4.

## Conditional optimality evidence

Let x = Q - R_Q and write an outer relaxation of the original unstrengthened comparisons A x >= b, using the upper terminal enclosure in b. Every nonnegative multiplier vector lambda gives the rigorous lower bound

    lambda^T b - 1/2 ||A^T lambda||^2.

The numerical solver's multipliers, if available, are clipped at zero and converted from their exact stored binary64 words to rational numbers. Evaluating the expression uses exact Fraction arithmetic. No second optimization is used to improve the certificate. A candidate objective is called an upper bound only after exact primal feasibility is certified. The complete 196-head objective adds the constant fixed-B distance. A nonzero upper/lower gap, including the numerical-reserve and enclosure costs, is reported as a gap rather than rounded to a proof of optimality. Removing the radius from the dual relaxation preserves validity of the lower bound.

## F32 and original Actor checks

The continuous candidate is cast once to F32. For each comparison, the certificate computes the actual exact parameter-rounding error weighted by h. It also accounts for the exact difference between the source H49 and the already saved current-platform H49, and any downward difference between the mathematical terminal lower enclosure and the saved original Actor terminal word. A conservative gamma100 bound plus a subnormal allowance bounds the linear binary64 dot operations. The resulting lower bound must exceed the deployment threshold DM = 2^-15. The source SM feasibility, rounded stored-H feasibility, rounding-bound feasibility and actual Actor margins are reported separately.

The final evaluator uses the pinned original Python NumpyPolicy class with both original MatMult expressions unchanged. It executes all 71,433 states in the same 161 already-exposed design worlds, and performs 322 exact fixed-policy evaluations on the two stored finite-law DAGs. It verifies all-state BP4 Bellman equalities before using the saved BP4 values as a comparator. This is F32 parameter storage with F64 execution; it is not native HIA execution or F32 arithmetic.

## Frozen adoption rule

The sole candidate is selected only if the one solver succeeds, exact geometry and rounding gates pass, its deployed head is strictly closer to R, all actual selected margins pass, every one of the 161 roots under both laws is no worse than BP4, and every original parent/robust root floor is preserved. Every nonroot regression is still reported. Any failure retains the byte-identical pinned BP4 file. No production checkpoint is changed.

The old stratum name `new128` refers to 128 members of the already-exposed design161 corpus. No recently evaluated fresh128 challenge is read or used for construction, acceptance, tuning or an unseen-test claim. No state-23 counterfactual or A3 checkpoint is used to adjust the candidate.

## Version 2 schema correction

Version 1 failed before any solver invocation or Actor evaluation because its input-count assertions incorrectly interpreted 981 as the total number of constraints. The pinned source file actually contains 981 score comparisons, 544 fixed-B trust inequalities and one radius constraint, totaling 1526. Version 2 uses every original comparison, with all mathematical objectives, margins, numerical reserves, inputs, adoption gates and resource budgets unchanged. It does not use any new quality result or change the original choices or witnesses. Version 1 remains preserved under its original identity.
