# Exact policy cells and a three-state global-value reduction

Status: new mathematical derivation and source-only design. No new model, native call, exact value pass, arithmetic qualification or training execution is represented by this document. The independent 28-query native interval task and the two-arm rounding-preimage qualification keep their existing scopes.

## Fixed problem and evidence

The original old33_08_train_07 problem has 319 states, two frozen raw-mass laws and a strict increasing-state DAG. Terminal actions are 0, 4 and 5. Each continuation row is normalized from its original nonnegative masses; its value is the exact rational sum of p*(successor_value-fee). The already qualified inner action envelope contains 403 state/action pairs. The newly qualified necessary outer envelope contains 406. Their exact difference is (24,1), (33,1), (37,1). These are properties of the saved problem, not fresh generalization claims.

The current scalar family changes only Q coordinate 56, READ feature 7, in the 4,339-word negative binary32 domain [1134692051,1134696389]. H48, all other weights, legal masks, the two laws and the reference R3 statewise floors are fixed. The machine score is the literal separately rounded binary64 multiply/add circuit. The V50 rounding-preimage equivalences supply exact statewise action thresholds if their numerical premises and implementation qualify.

## 1. At most N+1 complete policies, without scanning all M weights

For a state where the variable action is legal, all other legal scores are constant. Their first maximum is a fixed action b. The variable score is monotone in the scalar weight: its direction is the sign of the fixed hidden coordinate, including a constant case at zero. Correct first-legal tie handling changes the inequality at equality but preserves monotonicity. Therefore the state's chosen action is constant, or changes once between b and the variable action. Illegality also gives a constant state.

On an inclusive rank interval [L,U], represent a changing state by its action at L, the first rank k in [L+1,U] with the new action, and that new action. Collect all distinct k, sort them and apply all changes at the same k simultaneously. The cells are [L,k1-1], [k1,k2-1], ..., [kt,U]. Every action in the full 319-state vector is constant on a cell. There are t+1 <= N+1 = 320 cells, even when the rank interval contains 4,339 values. Boundaries outside [L,U] simply give constant records after restriction.

This is an exact partition, not a sampling approximation: every rank belongs to one cell; every state is unchanged inside that cell; and any boundary changes at least one state. No assumption that all states have the same monotonic direction is used. A source compiler must compute the winning threshold even when both actions belong to the same allowed action set; the inner/outer membership compiler is allowed to skip such a threshold and consequently does not by itself supply a complete policy partition.

For a frozen transition/reward law, the complete value vector is constant on each cell. Exact reverse DAG evaluation of one representative therefore determines that cell's full value vector. For N=319 and two laws the conservative full-evaluation bound is 640 value passes and 204,160 state updates, before any measured savings from a narrower outer interval or incremental evaluation. This bound covers the basic value passes; any additional elimination, residual checks or independent evaluator comparison must be counted separately. Storing all full action vectors also costs O(CN) word copies for C cells. These are new exact-arithmetic costs, not zero-cost inference. A policy partition may contain adjacent feasible cells and disconnected feasible components. Merge adjacent accepted cells only after their individual conditions have passed.

The complete feasible parameter set for fixed all-state floors is

    union { cell C : V_C^law(s) >= floor^law(s) for every law and state }.

If a global NDU score is a fixed function of these value vectors, it is also constant within each cell. Its best feasible cell can be selected by evaluating every cell under that predeclared function. A separately specified squared single-weight edit penalty with nonnegative coefficient is minimized within a cell by projecting the original weight onto that cell. If that coefficient is zero, a deterministic tie rule must be frozen separately. All other NDU inputs, including resource, uncertainty, normalization and controller-generation terms, must either be fixed or explicitly included in the objective argument. This statement does not cover an objective that changes with raw Q magnitudes, changing transition laws, stochastic action probabilities, simultaneous coordinate edits or an unfrozen output/value controller.

Independent native checks at both ends of every cell would use at most 2(N+1)=640 distinct ranks before deduplication. That is a possible separate qualification budget, not an authorized expansion of the current 28-query task. The mathematical partition claim rests on the exact circuit inversion and validated premises, rather than endpoints alone.

## 2. Only three statewise value inequalities are needed inside the outer set

For a fixed policy pi and one law, write the exact Bellman system as V_pi=r_pi+P_pi V_pi. The state order makes P_pi strictly upper triangular; terminal rows are zero. Let f be the fixed R3 floor vector and define the exact one-step advantage

    a_pi = r_pi + P_pi f - f,
    e_pi = V_pi - f.

Then e_pi=a_pi+P_pi e_pi. An action in the inner envelope has nonnegative a_pi under both laws. If pi uses only outer-envelope actions, negative one-step advantage can occur only at B={24,33,37}. Put S=all other states. Thus a_pi(s)>=0 for every s in S, separately under each law.

Claim: for any such policy and either law, e_pi>=0 on all states if and only if e_pi(b)>=0 for all b in B.

Necessity is immediate. For sufficiency, descend through the DAG. A B state is nonnegative by the checked premise. At any S state, the advantage and every probability are nonnegative and all successors have already been shown nonnegative, so e_pi(s)>=0. This proves the full vector inequality. Apply the argument independently to both laws. The resulting decision uses six distinguished state/law inequalities. Computing their values can still require their successor closures; this theorem does not assert six arithmetic operations.

It is safe to check all three B states even when the currently chosen action there is already inner-safe. A policy-specific smaller set of negative-advantage states is possible only after its exact advantages have been computed and retained.

## 3. Exact elimination of the safe states

Order B increasingly. For each s in S compute a nonnegative scalar alpha_s and a nonnegative row vector beta_s of length |B| such that

    e_s = alpha_s + beta_s e_B.

At a child b in B use the boundary representation alpha_b=0, beta_b=unit_b. At an S state the reverse recurrence is

    alpha_s = a_s + sum_child p(s,child)*alpha_child,
    beta_s  = sum_child p(s,child)*beta_child.

For each b in B, retain its own advantage and form

    d_b = a_b + sum_child p(b,child)*alpha_child,
    K_b = sum_child p(b,child)*beta_child.

Consequently e_B=d+K e_B. Since an original edge only leads to a larger state, K is strictly upper triangular in the B ordering. Here the solve is

    e_37 = d_37,
    e_33 = d_33 + K[33,37]*e_37,
    e_24 = d_24 + K[24,33]*e_33 + K[24,37]*e_37.

The six signs of these three exact values under the two laws are equivalent to the original 638 floor inequalities for a policy inside the outer envelope. Alpha and beta also reconstruct every statewise difference, permitting full original-row residual checks. K contains the probability of reaching the next distinguished state before another distinguished state or termination; all its entries are nonnegative. The elimination may cost more than a simple full reverse value pass for one policy. Its immediate purpose is to expose the exact mechanism of a defect and its repair, not to claim an unmeasured speedup.

For a cyclic reset system, assume first that the complete candidate policy has a defined finite value vector. If the safe-state submatrix also has spectral radius below one, then (I-P_SS)^-1 is nonnegative and the same sign equivalence follows after eliminating S. The safe-submatrix condition alone does not establish existence or uniqueness of the complete value: a distinguished state with probability-one self-loop and reward one has the impossible finite equation V=1+V even if every safe state is terminal. Complete-process transience, an appropriate contraction or another explicit finite-value condition must establish the missing premise. The reduced distinguished-state system is then a general system rather than the current strictly triangular solve. The present saved DAG supplies finite unique values and nilpotence. No current cyclic Reset implementation or live NDU controller is qualified by this saved-DAG result.

## 4. Why three exceptional actions do not mean four policies

An outer-compatible state outside B can switch between two inner-safe actions. Both preserve the baseline one-step bound, yet their positive continuation gains can differ. Those differences can alter d or K at an exceptional ancestor, changing whether a negative one-step advantage is compensated. Such a switch must remain in the exact policy partition. Counting only the three exceptional action thresholds would discard potentially decisive value changes. The valid reduction is in the number of final floor inequalities; it is not a reduction to four complete policies.

## 5. Next implementation contract

The accompanying policy-partition and gap-elimination modules are unexecuted references. They accept already bound action-switch records and exact selected-law rows. The generic partition helper accepts at most 319 states; the real old33 binder must require exactly all 319 original states. A later integration must bind these records to all original words, legal masks, original normalization semantics and the complete inner/outer evidence. Missing continuation rows must never be reclassified as terminal rows. It must retain all cells, including failed or infeasible ones, measure all rational work, and compare each reconstructed vector against the unchanged original fixed-policy evaluator. Numerical results may be reported only after that separately frozen experiment completes. Neither module writes a checkpoint, selects a deployment candidate, trains a model or changes Pocket4.
