# Full safe-action union with fixed hidden representation and B head

Status: DESIGN_ONLY. No new forward, solver, graph evaluation or candidate has been executed under this design.

## Exact family and its limits

Use the original disclosed 128 worlds and 59,256 complete causal states. Freeze the body, physical parameters and the already serialized all-correct B49 candidate. Only the original Q147 may change. Define V0 by exact reverse recursion under the captured original KEEP policy. For each legal action a, define

A0(s,a) = sum_e p_e (V0(child_e)-fee_e) - V0(s)

for continuation, with the stored terminal reward replacing the continuation sum for stopping/submission. The fee remains inside its weighted branch. All raw words are exact dyadic numbers. S(s) contains every legal action with A0(s,a)>=0, including zero advantage.

For any selected policy whose action belongs to S at every state, reverse induction gives Vpi>=V0 at every state. This requires nonnegative branch weights and an acyclic complete graph, not exact unit row sums. It is a sufficient policy family. It excludes policies with negative one-step advantage compensated by better future decisions, even though the full policy-delta guard can accept those policies.

The previous 50-row witness and the relaxed eight-state branch tree kept almost all actions prescribed. They do not exclude this union. No old infeasibility result is reused as if it covered all safe actions.

The exact joint radius is Rtotal2=sum(Q0_j^2)/4. The remaining squared Q radius is RQ2=Rtotal2-sum((Bnew_j-B0_j)^2). Derive it from exact stored words; the approximate radius 0.56797996769 is a label, never a numeric gate. Every candidate must satisfy the exact 196-word joint squared norm.

## Structural upper bound before a solver

The local per-state bound is unconditional for the current batch family. The grouped bound is conditional on a fixed pure stateless decoder receiving only the same H/head words and mask in the same binary/FP environment. Fixed compiler reassociation does not invalidate this determinism; no stepwise RN or absent-fastmath assumption is necessary. NumPy/BLAS batch-shape or row-position dependent reductions are a different scope. The native Rust decoder has a fixed48-element fold plusbias and no such context input, but actual all-cohort hidden/fixed-B compatibility must still be checked.

Group states by the complete H49 word tuple and identical legal-action mask. Include the final bias coordinate. If a decoder uses any additional state-dependent score input, that input must be in the key; otherwise the grouping is invalid. Signed zeros can be kept distinct, which only makes the grouping weaker.

When the original decoder is also stateless with that same input key, its baseline action is common to every member of the group and has A0=0. Captured batch-backend score/action consistency is reported rather than assumed. An empty intersection of these unfiltered sets is therefore not expected and is only a consistency error. It is not a novel obstruction.

With the new B fixed, only the first-index maximum among the fixed legal scores STOP, terminal4 and terminal5 can ever be the selected fixed action. Let F(s) be that exact actual-word winner. Each legal Q action is retained as possibly realizable; every losing fixed action can be removed. Any further radius-based removal must have an exact outward proof. Put I(G)=intersection over s in G of (S_possible(s) intersect {legal Q actions,F(s)}).

For raw Fraction advantages S_possible equals the exact nonnegative set. If any interval advantage is used, retain every action with upper endpoint >=0, including unresolved signs; certified-safe lower>=0 alone is an inner set and cannot support exclusion. The normalized-law verifier remains a separate final gate.

If I(G) is empty after justified fixed-B realizability filtering, no fixed-B policy using one score decoder for the group can meet this sufficient safe-family condition. Otherwise compute U by reverse dynamic programming, allowing each individual state to choose independently among I(G(s)). This deliberately relaxes both the shared action across identical groups and the common Q147 representation:

U(s)=max over a in I(G(s)) of [r_a(s)+sum_e p_e U(child_e)], with the same original fee convention.

Every actual fixed-B/Q147 policy in the safe union has Vpi(s)<=U(s), by reverse induction. Consequently the uniform mean of U(root)-V0(root) bounds its mean gain. An upper bound <=tau=2^-20 excludes mean gain>tau in this family. A positive bound establishes only remaining opportunity, never realizability. Exact raw arithmetic is preferred. Any normalized upper bound must use outward intervals and retain all potentially safe actions.

Compute three nested diagnostic relaxations without selecting parameters: local possible-safe actions; identical-feature group intersections; and the previous fixed desired policy only as an archived comparison. Report the amount each restriction removes. Do not convert an upper-bound policy into a claim about neural-network parameters.

## One bounded outer-MILP proposal

This is a proposal oracle over the full safe-action union, with no state forced to the old desired action and no chosen eight-state exception. There is no hard target-action anchor. The objective is minimum L1 Q displacement; it is not L2 or NDU optimality. Positive mean value is required only by the actual final gate.

For each nontrivial state choose one safe score witness i. A binary selector z_si has sum_i z_si=1. If all legal effective actions are safe, no selector or ranking constraints are needed. If only one safe witness exists, its selector is fixed to one.

Let t_a(s,q) be an exact affine Q score or the actual stored fixed terminal score. Every admitted Q word lies in the outward box q0_j±RQ_up. Exact interval bounds L_a,U_a and a proven per-Q forward error epsilon=2^-30 give necessary inequalities for a truly selected safe action:

t_j - t_i <= epsilon_j + epsilon_i + M_sij (1-z_si)

for every unsafe effective action j, where M_sij=max(0,U_j-L_i-epsilon_i-epsilon_j), rounded outward. Fixed scores have epsilon=0. Check the old gamma100 forward bound for all H, original Q and this radius before constructing the model.

This is an outer relaxation of the actual F64 safe-winner problem. In particular it relaxes strict comparisons when an unsafe earlier-index action ties. It never certifies an action by itself. The complete actual Rust/NumPy first-index argmax is the acceptance rule. Any serialized policy with an unsafe winner is rejected; no epsilon or tolerance may rescue it.

The L1 objective uses displacement auxiliaries and finite coordinate box bounds. There is no L2 substitution: box feasibility and a small L1 objective are not proofs of the joint L2 condition. An endpoint outside the exact joint radius is retained as a failed proposal, not evidence that no in-radius endpoint exists.

Call scipy.optimize.milp once, using the existing pinned SciPy environment, one thread, presolve, time limit 120 seconds, node limit 10000 and mip_rel_gap=0. Maximum assembled rows 400000, nonzeros 20000000, selector binaries 240000. Exceeding a construction cap stops before solve. Total self CPU 180 seconds, wall 900 seconds, memory 2 GiB, CPUQuota 25 percent. Freeze the concrete SciPy/HiGHS versions and code before this call.

Numeric infeasibility is UNPROVEN. There is no automatic phase-I retry, margin change, alternate B, second endpoint, target reselection or deletion of difficult states. A returned finite endpoint may be checked even if the solver stops on its budget, but is never called globally optimal in that case. Exact exclusion would require an independently checked complete disjunctive proof, which this first proposal does not claim.

## Actual gates and accounting

Serialize one whole candidate and reload it. Preserve every non-Q word and verify the fixed B's captured terminal words. Recompute original causal inputs, all hidden words and full original score vectors. The actual first legal index with the largest score must belong to the exact raw safe set at every state. Check exact joint norm before expensive replay. Verify every raw policy value with two independent Fraction recurrences. Run the independently pinned normalized interval kernel with the same actual selected actions and require all-state noninferiority with no unresolved state. Require positive uniform mean gain under both laws and report whether it exceeds tau.

Separate construction cost, solver cost, actual neural forward cost, raw/normalized validation and packaging. Zero new worlds, no later 512-world corpus, no live adoption and no market-return claim. A failed proposal leaves a documented blocker for the next separately frozen method; it does not close the full weight-editing problem.
