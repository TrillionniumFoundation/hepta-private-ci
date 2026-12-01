# Conditional global attainment for the original 32 fixed-B graphs

Status: conditional mathematical consequence, independently reviewed against the original source. The review is 4831 bytes with SHA256 `00b86c5c58fd639e8c8879484a129fa8019ad248d56e5484cc63f75e73f9b6a5`; its two wording corrections are incorporated below. This note does not change any prior executable's authority flags or run another model, solver or dynamic program.

## The precisely bounded optimization problem

Fix the original 32 complete finite acyclic graphs, their nonnegative stored edge weights and fees, legal masks, the complete cached hidden representations, the original B49 belief head, and the actual finite binary64 score implementation with its lowest-index tie rule. The graph is a source-contract assumption about the modeled environment; it is not an independently established description of future markets.

Only the three continuation head rows may change. Let the common represented head displacement be d in 147 dimensions. Consider either of these declared research families:

- the B0 coordinate box, max_j |d_j| <= B0;
- its B0 Euclidean-ball subfamily, ||d||_2 <= B0.

Each head is shared across all 32 worlds. All allowed heads have finite scores under the fixed bounded inputs. The original smaller R0 ball is a different family and has not been enlarged by this note.

The objective in this note is the exact initial policy value of the stored weighted DAG, averaged over the 32 worlds. It is not a floating-point DP objective, minimum parameter distance, supervised loss, independent-world performance, or financial profit.

## Why every head is bounded by the same fixed-B Bellman problem

At a state s, all legal terminal scores are independent of the three mutable continuation rows. Let t(s) be the lowest-index maximum among these fixed terminal scores. Whenever a full greedy policy induced by any allowed head selects a terminal action, it must select t(s). A continuation row cannot change the relative ordering or tie rule of the fixed terminal scores.

Consequently every induced policy chooses an action from

    A_B(s) = {legal WAIT, READ, REPAIR actions at s} union {t(s)}.

The original target source rejects a state without a legal terminal. Having at least one legal terminal at every state is therefore an admission premise of these 32 original graphs. The independently read source verifies that its target Bellman optimization uses precisely this action family, with no additional teacher-policy restriction.

For a continuation action, write its exact action value as

    G_(s,a)(V) = sum_e p_e [V(child_e) - fee_e].

For a terminal action use its stored terminal payoff. This form deliberately retains the original placement of costs and the original edge weights. It does not assume their represented sum is exactly one, and does not normalize them.

Define V_B_star(s) by backward induction as the maximum of these action values over A_B(s). Because all p_e are nonnegative and the graph is acyclic, another backward induction proves

    V_q(s) <= V_B_star(s)

for every policy induced by every allowed head q, at every state s. At a terminal state this is the defining maximum. At a continuation state, substituting the induction hypotheses into a nonnegative weighted sum preserves the inequality; taking the maximum preserves it again. This argument requires no derivative, smooth surrogate, gradient-training assumption or uniqueness of the target action.

## Joint attainment by one represented checkpoint

The completed actual study uses one fixed 147-word candidate, protected B49 and unchanged nonhead fields. It writes and reads back a complete gzip checkpoint, checks all 196 head words, and runs the actual score implementation in all original world shapes. It then checks the candidate action at all 251 selected positive-support nodes and independently evaluates the saved target and actual candidate policies with exact arithmetic on all 32 graphs.

The saved result is:

- all 251 selected support actions agree, including the 200 mutable-comparison nodes and 51 fixed-only nodes;
- candidate and selected-target exact initial values agree in all 32 worlds;
- the candidate is in both B0 research domains above;
- the original R0 test still rejects the candidate.

If the original authenticated target computation is the exact Bellman maximization over A_B(s), these actual equalities imply

    V_candidate(s0,w) = V_B_star(s0,w), for every original world w.

For every allowed common head q and every set of fixed nonnegative world weights alpha_w, it follows that

    sum_w alpha_w V_q(s0,w)
    <= sum_w alpha_w V_B_star(s0,w)
    = sum_w alpha_w V_candidate(s0,w).

Thus the one candidate attains the global objective value within each precisely defined B0 head family on these original graphs. It is unnecessary for its action choices to be optimal at states it cannot reach from the corresponding initial condition. The actual evidence does not claim such all-state optimality.

The recorded exact mean is

    1018044685412693094091373697067463363029638121915625002528336905549
    / 3369993333393829974333376885877453834204643052817571560137951281152,

approximately 0.30209100870459216. This is the sum of the already saved 32 exact initial values divided by 32; it is not a new model or DP evaluation.

## Independent premises and limits

The original target source and archive must establish that the maximizing action set is exactly A_B(s), that every legal continuation edge is included and correctly ordered, and that terminal tie handling and terminal payoffs match the actual fixed-B policy semantics. The source's exact Bellman computation is an explicitly inherited premise. The new actual check independently evaluates its saved target actions and the candidate; it does not rerun the optimal-policy DP. This note must not be described as a newly generated all-action optimality certificate.

Uniqueness of the target on its positive support is not needed for attainment. It is needed by a separate argument that any equally optimal policy must remain in the same selected cell, and therefore by any extension of a selected-cell minimum-radius lower bound to all equally optimal policies. These are different claims.

Attaining the upper value in B0 does not prove the minimum norm needed to attain it. The independently saved dual and represented witness bracket the specified-cell radius within 0.000000184960832296 under their stated numerical enclosure premises. That selected-cell bracket itself does not require uniqueness; only its extension to all equally optimal initial policies uses the additional unique-support premise. Nor does this note make the witness eligible under the original R0 gate.

This result cannot supply a guarantee for new worlds, changed hidden features, changed belief rows, different dynamics or masks, a different floating-point score implementation, unmodeled paths or real financial outcomes. A fresh comparison is required even though the fitted finite problem has an attained upper bound.

## Evidence identities

- Original target source: hepta-private-ci commit aee0c882c52b3a0c178504ab94c6a3a3d25234ea, qualification/wsp_fit53_numerical_reconstruction_20261130.
- fixed_b_targets.py SHA256: 7b73e1366bbb4d219c812a676bfe835010e752e00b9fbf1c65f506ae859b07ac.
- Sole actual protocol SHA256: e2c7884379f153b316cb7a89433ed0f0ede56f165248beb04874a296b87d2e49.
- Actual complete result: 91201 bytes, SHA256 b3c754c460161603af524baf50e16ef7adce64abc3738a2bd1a2c68f742f0f33.
- Fixed candidate Q147 SHA256: f1150eae665868a885cd262678d5aebb98b27da4f92537ad4e512c41376572bc.
- Saved exact mean aggregate: 1638 bytes, SHA256 71ccbfec7cf7e73dad7b6206dca7cbb4d04e32163c16a49e2afce72eeea4bea1.

Only identities and aggregate values are included here; private original weights, hidden arrays and host locators are excluded.
