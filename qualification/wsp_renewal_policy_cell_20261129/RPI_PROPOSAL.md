# Renewal policy-improvement compilation: focused next experiment

Status: mathematical design and primary-source/code audit completed; no new head solver, model forward, or training run has executed for this proposal. The local execution environment disconnected while this follow-up was being prepared. This file does not convert planned work into a completed reproduction.

## Public method that matters here

The official AISTATS 2026 paper **Monotone and Conservative Policy Iteration Beyond the Tabular Case** (RPI/CRPI) is at https://proceedings.mlr.press/v300/eshwar26a.html and https://arxiv.org/html/2506.07134v3 (v3 dated 2026-04-01, CC BY 4.0). Its official repository is https://github.com/EshwarSR/RPI, pinned here to 7d9c725b45c98b246fd83b16b66b6ccfc689714d (2026-03-25). The model-based implementation uses a linear program over fixed features with hard Bellman inequalities and monotonic estimates. The neural version uses Adam/backprop and sampled penalty terms. The theorem requires a feasible initial Bellman underestimator; the current learned scores must not be assumed to satisfy that condition. Remark 3.10 bounds improvement relative to a certified value underestimator, not necessarily relative to the old policy's true value. A mixture policy also does not automatically compile into this deployed deterministic argmax head.

Repository audit: ModelBased/our_algo.py blob 7d7f5bc58bb5cdf7c3d14f05bc9548caa06a6511; ModelFree/RPI_DDPG.py blob 4d5b10ebff2d30d9a6dcec7197c35fb245c227c4. The complete 5,105-entry tree has no LICENSE/COPYING/NOTICE file; no repository-wide reuse grant was verified. Do not copy its implementation into HeptaRuntime on the assumption of a permissive license. The public mathematical method can be independently implemented.

The older provable point-repair approach is useful engineering precedent rather than a new 2026 discovery: https://arxiv.org/abs/2104.04413 and official https://github.com/95616ARG/PRDNN. Pinned PRDNN commit bb2fda362ff19e91b6ba2982bd867507062372a4 has MIT LICENSE blob 6e2c4d205abb896b83ce934e6e8e3fa0c49cb66b. APRNN's later architecture-preserving code, pinned to 5f676a574cf418e10e458ac36b34d9f2f6417504, instead has CC BY-NC-ND 4.0 LICENSE blob 3811ab9a1eb86022f72d9c871edb3c05907a158f and requires Gurobi for solving its original experiments. Neither method was executed here.

## What this next experiment adds

#6873 tested feasibility of reproducing full chosen teacher actions or margins through fixed-Belief Q edits, separately chosen Belief updates followed by Q edits, and continuation-only restrictions. Its sequential failures do not exclude all joint 196-parameter edits. #6951/#6956 optimized a complete soft-policy objective and found no admitted hard-policy improvement. #6984 reduced Bellman-teacher score error but worsened the deployed hard-policy utility. The proposed experiment asks a different and less demanding question: **can one shared Q-head edit force a reachable advantageous decision while excluding disadvantageous decisions throughout each full generation graph?**

The initial implementation freezes the 49-parameter Belief row and edits only the 147 Q-head parameters. This makes all score comparisons affine in the edit. It does not claim to solve the full joint 196-parameter nonlinear repair problem. It also does not require the old Q predictions to be accurate value estimates.

The real action order is STOP, WAIT, READ, REPAIR, SUBMIT_0, SUBMIT_1. The last two are binary predictions of sign(X at deadline 6); they are not Call/Put channels. Read observations occur at completion time. The state includes pending requests, budget, broken status, charges and history. Fees, delayed observation, repair, missing reads and terminal outcomes must stay in the objective.

## Exact finite-graph improvement certificate

Take a fixed recovered full graph and the deployed old deterministic policy pi. Compute V_pi by reverse dynamic programming using the graph's actual terminal payoffs and continuation edge fees. Then compute every legal one-step value under the old continuation policy:

Q_pi(s,a) = terminal(s,a), for STOP/SUBMIT actions;
Q_pi(s,a) = sum_(p,s',fee) p * (V_pi(s') - fee), for WAIT/READ/REPAIR.

Define A_pi(s,a) = Q_pi(s,a) - V_pi(s). By construction A_pi(s,pi(s))=0.

For any candidate policy pi', the difference satisfies

D(s) = A_pi(s,pi'(s)) + sum_(s') P_pi'(s,s') D(s'),

where terminal actions have no successors. The graph is acyclic: every continuing edge increases tick by exactly one. Repeated substitution therefore gives

V_pi'(initial) - V_pi(initial)
  = sum_s occupancy_pi'(s) * A_pi(s,pi'(s)).

This derivation needs nonnegative edge weights, the same graph/payoff contract, and exact values for that graph. It does not need a discount contraction because the horizon is finite. In particular, protecting only old positive-occupancy nodes is insufficient: the new policy may enter previously unvisited states. The constraints or final certificate must cover **all nodes reachable under any legal action in the full generation graph**. The original graph builder explicitly enumerates all legal nonterminal actions and their failure/0/1 branches.

If every selected candidate action has A_pi >= 0 on this full set, then V_pi' >= V_pi at every state. Strict improvement at the initial state additionally requires positive candidate occupancy at at least one selected action with strictly positive advantage. An old-occupied positive-advantage target may become unreachable after other shared-weight changes; check candidate occupancy or explicitly preserve its ancestor path.

The proof is conditional on the recovered own-law finite graph. It does not guarantee other schedules, unseen worlds, external financial returns, or correctness of the physical law itself. Small original probability-normalization errors are preserved rather than silently changing the source graph. The algebraic identity remains valid for its nonnegative stored transition weights; interpreting them as exact physical probabilities requires a separate law/numerics contract.

## Direct linear constraints on the deployed head

For each node, augmented hidden vector h_s has 49 coordinates and is fixed when the head changes. This follows from the pinned source: representation mass/bank depends on fixed transition tables, confusion, public schedule and history; neither Q nor learned Belief is fed back into those features. The first 48 hidden coordinates are tanh of the fixed first layer and the last is the bias coordinate.

Freeze the learned Belief row. Write every legal deployed score as

l_s,a(delta) = l_s,a(0) + v_s,a^T delta,

where delta has 147 coordinates. For actions WAIT/READ/REPAIR, v places h_s in the corresponding row block. For STOP and the two SUBMIT actions, v=0 and the scores are fixed. Score constants should use the actual clipped-sigmoid kernel, not an assumed numerically identical tanh substitute.

Let i=pi(s) be the old winning action. For every action a with negative or unresolved advantage, require l_s,i(delta) >= l_s,a(delta) with a strict gap where needed to respect lowest-index tie breaking. This is a sufficient convex constraint, not an exact characterization of all safe policies. Since i has zero old-policy advantage, the constraint ensures every future argmax winner is safe.

To retain baseline feasibility, one can exploit the known tie order. If a<i, require a positive margin no greater than half the original positive gap; if a>i, a weak inequality suffices because i wins equal-score ties. If a rounded gap cannot be resolved, classify that constraint as numerically unresolved and abstain. For a separately fixed positive-advantage target j, require j to win every legal comparison with a specified margin. The target action may be impossible with fixed Belief; solver infeasibility then concerns this particular constraint set.

The resulting minimum-norm repair is

min_delta 0.5 ||delta||_2^2  subject to C delta >= r,

followed by the original radius test ||delta||_2 <= 0.5 ||original_Q||_2. Radius applies to all changed Q parameters; no alteration of Belief or other model fields is allowed. The feasible set includes all full generation graphs for that checkpoint. It does not include held-out worlds during candidate generation.

A useful dual is max_(lambda>=0) r^T lambda - 0.5 ||C^T lambda||_2^2. Any validated dual objective greater than R^2/2 excludes an edit within radius R for those constraints. A primal candidate and nonnegative dual vector with small primal/dual residuals are numerical evidence; exact or interval checking is required before calling them a formal certificate. Infeasibility of this sufficient set does not exclude other safe edits, edits that also change Belief, or improved representations.

This is zero neural backpropagation. It is not zero computation or zero optimization: it uses Bellman dynamic programming, task-derived action constraints and a numerical convex solver. Such solvers may internally use derivatives/KKT systems. It is not label-free capability creation; the own-law objective supplies task supervision.

## One bounded protocol, then actual validation

1. Reuse only the fixed 32 GEN worlds per fit from the original protocol, with original input/model/source hashes. The restored hidden cache includes 64 historical worlds; take only the pinned GEN slices. No new worlds or labels are exposed in generation.
2. Finish the existing first-divergence-radius diagnostic first. Fix one target per fit using only its generation information, one deterministic selection rule, one margin rule, one solver tolerance/budget, and one exact radius. Freeze these choices before any candidate solve. Do not select among many post-hoc successes.
3. Compute old-policy values and advantages on every full GEN node. Keep qstar teacher values separate from Q_pi. Build protection constraints for all potential candidate-reachable nodes, including zero old occupancy. Uncertain advantage signs are protected, not silently treated as positive.
4. Execute at most one QP per fit plus the unchanged parent. Save all outcomes, including infeasible, unknown and radius rejected. A cheap preliminary alternative is to run the all-node certificate on the already frozen rank-one candidate from the first-divergence study before invoking the QP.
5. Evaluate actual candidate scores with original readout and tie-breaking code, then verify all-node selected-action advantages, the complete candidate occupancy identity, actual utility, and the original admission radius. Re-evaluate from the serialized model, not only from optimizer variables. Candidate values must not be inferred merely from the constraint objective.
6. If floating-point advantages permit tolerance epsilon, report the resulting accumulated loss bound instead of exact nondegradation. Prefer outward-rounded interval DP for a certificate conditional on stored graph entries. Verify a positive initial-value interval before calling the improvement strict.
7. All existing DEV/CONF worlds remain historical audits. A later independent adoption experiment needs a newly frozen evaluation contract and future independent worlds; passing these reused graphs cannot be called fresh confirmation.

Native integration needs a typed full-DAG reader with law/task identity, a policy-evaluation and advantage-certificate kernel, a sparse linear-constraint builder, a numerically qualified minimum-norm QP/dual checker, and the existing protected transaction/inverse machinery. The current shared-cosine qualification is a different model profile. No production session/capability/adoption connection is established by this proposal.

## Retrieval records

Primary web refs retrieved directly in this lane:
- RPI official proceedings: turn227755415view0.
- RPI v3 full text: turn346046215view0; theorem/limitations turn670367143view1, turn670367143view2, turn651046002view3.
- RPI official code README: turn196866978view1.
- PRDNN paper: turn227755415view1; official repository turn227755415search6.
- APRNN official repository: turn196866978view2.
- Earlier IISc PDF turn346046215view1 is v2 (2025-10-11), not the latest v3 used for this analysis.
