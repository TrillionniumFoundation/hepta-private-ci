# Exact policy switching for the exposed NDU retention counterexamples

## Scope and preserved failure

This is a finite-model qualification using the already exposed stored-law response graphs from `qualification/wsp_ndu_cost_only_20261204`, source commit prefix `a73409d59`. RESULT.json binds all materialized source files by SHA-256 and byte count. The contract is unit discount, nonnegative per-edge Q32 costs, and clipped terminal payoff in [-1,1]. No new native execution, model call, training, production adoption or hidden evaluation occurs here. Weight realizability is a separate check.

The original joint policy's OOD rows 46 and 67 still fail relative to belief-only at C=0 and at five accumulated-cost contexts each. BASELINE_FAILURES.original.json and OLD_PYTHON_RESULT.original.json preserve the exact old bytes; the independent audit recomputes those 2/10 failures. No old result is replaced.

## Policy-switching theorem

For any fixed law allowed by the stored interval enclosures, let x=(s,C) be a complete augmented state of the finite DAG. Let V_B and V_J be the frozen belief-only and joint policy values. Select a reference j(x) attaining max(V_B(x),V_J(x)), then execute its action, obtaining policy S. Then V_S(x) >= max(V_B(x),V_J(x)) everywhere.

Proof by reverse tick induction: if the selected action is terminal, its terminal law and utility equal that of the selected reference. If it continues, induction gives V_S(child) >= V_j(child) at every successor; normalized nonnegative transition probabilities preserve the inequality under expectation. Thus V_S(x) >= V_j(x)=max(V_B(x),V_J(x)). Strictly increasing tick ensures the induction terminates.

To realize a cost-independent policy, we require a single reference to dominate at every C associated with each s in the all-action closure. Choose J if all lower endpoints of V_J-V_B are nonnegative; otherwise choose B only if all upper endpoints are nonpositive. Crossing or indeterminate ranking fails this certification. No midpoint or epsilon decides the policy.

All 792 native states satisfy that stronger condition, with zero conflicts. The selected action differs from J only at OOD rows 46 and 67, changing action 4 to 3. The theorem holds for every admissible fixed law; relaxing interval dependencies is conservative. This is conditional on the complete-state DAG and stored-law contract, not an assertion about unseen inputs or real markets.

## Structural repair rule without row-number lookup

Consider any state where J chooses action 4 (PUT), B chooses action 3 (repair), repair has one successor of probability exactly one with cost a, and B chooses action 5 (CALL) at that successor. For cumulative cost c with c+a<=2:

    U_PUT = 1-c-(2-c)*p_source
    U_repair_CALL = (2-c-a)*p_child-1
    D = (2-c-a)*p_child+(2-c)*p_source-2+c.

Treat p_source and p_child as independent unknowns in their original enclosures. Equal stored probability words do not imply equality of true values. D is multi-affine, so exact evaluation at the eight corners of [0,Cmax] times the two probability intervals bounds every real cumulative cost in the range, not only the observed integer cost contexts. Select repair only if that whole-box lower bound is nonnegative.

This structural-and-value predicate contains no world identifier, row index or exception list. On the exposed corpus it identifies precisely the two policy-switch interventions:

| State | Successor | Repair fee raw | Cmax raw | Lower gain over continuous cost range |
|---|---:|---:|---:|---:|
| OOD 46 | 106 | 257698038 | 816043787 | 0.012160234550979719 |
| OOD 67 | 152 | 257698038 | 1589137900 | 0.005176923371828195 |

Raw units have denominator 2^32. RESULT.json contains exact fractions. The rule was derived using exposed counterexamples; it is not a new-world generalization claim, nor a claim that its program is automatically representable by the affine head.

## Complete-domain results

Counts below are strict-positive / exact-zero / strict-negative / indeterminate.

| Comparison | Native states, C=0 | All augmented states |
|---|---|---|
| IID: S minus original | 197 / 245 / 0 / 0 | 1138 / 1872 / 0 / 0 |
| IID: S minus B | 195 / 247 / 0 / 0 | 1124 / 1886 / 0 / 0 |
| IID: S minus J | 0 / 442 / 0 / 0 | 0 / 3010 / 0 / 0 |
| OOD: S minus original | 161 / 189 / 0 / 0 | 943 / 1266 / 0 / 0 |
| OOD: S minus B | 106 / 244 / 0 / 0 | 534 / 1675 / 0 / 0 |
| OOD: S minus J | 2 / 348 / 0 / 0 | 10 / 2199 / 0 / 0 |

S is noninferior to B, J, and the source's original derived research baseline on all 792 native and 5219 augmented states. The original baseline is not replaced by an earlier training endpoint.

Both roots are exactly unchanged relative to J: paired differences [0,0], not just overlapping decimal intervals. Their value enclosures are IID [0.25760550269197774,0.2576055026959479] and OOD [0.5110861157841230,0.5110861157869439]. The changed states are outside J's root support. All four frozen root support checks also exclude them. The counterfactual state guard nevertheless retains them.

## Independent audit and runtime

policy_switch.py imports the immutable source evaluator for initial calculation (1.717 seconds). independent_audit.py imports none of it: it independently decodes IEEE bits to Fractions, rounds fees, constructs augmented closure, and evaluates the vertices of each interval-box/unit-simplex intersection, rather than using the source's greedy mass allocation. Independent reverse-tick DP checks 26095 values, 20876 paired differences, 3960 actions, 792 reference rankings and both root equalities. Audit PASS in 1.725 seconds. Both computations enforce less than 60 seconds; no GPU is used.

Reproduce by running `python3 policy_switch.py` then `python3 independent_audit.py` with the source snapshot at the path declared in each script. Decimal fields are display only; all verdicts use exact rational endpoints. The next obligations are actual checkpoint/native-reader action identity, new-world validation, and cross-user adoption; they are not closed by this policy-level proof.

## Actual edited-checkpoint binding (subsequent independent review)

Q147_REVIEW.json independently checks candidate SHA `78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695`: only 11 words in the repair readout w2[2] changed; the feature-producing parameters and all other model fields are unchanged. Direct exact dot products over the frozen native hidden values reproduce all 792 requested actions with 651 required action-gap checks, minimum 1.9073486312779952e-6, above the declared 2^-20 margin. This is feasibility, not a proof of exact global minimum L1.

The parent process subsequently ran the unchanged native reader. NATIVE_NDU_AUDIT.json binds its actual response (raw SHA `4c5ae9ee62b78517f7c161b884a1b3d68e238225b47d1830f8b876f6e3baf418`, gzip SHA `a92be607eff616ab8cbc6c46a597dd18c45467b5d381774881a0006a431ab994`) to that candidate, the request and execution receipt. It independently verifies score argmax and every preserved graph/law field, then obtains the replacement policy from those actual native actions and recomputes all 5219 augmented states. It does not substitute a hand-written action table. All 26095 values and 20876 paired differences match the prior proof, with zero retention failures and unchanged roots. The audit makes no new native call. The execution receipt records binary SHA `449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751`; this audit binds the receipt but does not independently read the remote executable.

Thus finite stored-law policy feasibility, actual checkpoint realization, and read-back policy identity now have separate evidence. Unseen-world behavior, authenticated environment law, real editing costs, and production cross-user adoption remain outside this qualification.
