# Fixed-horizon settlement diagnostic v1

Frozen before inspecting the actual neural-recursive-v1 payoff tables. This is
a deterministic revaluation of those recorded tables, not new training, a new
GPU run, or evidence that model outputs improved. Preserve the original
immediate-STOP-settlement results and their failures.

Inputs must be the complete manifest-bound outputs of the frozen recursive
runner SHA256 047a55c954ef0aee7e0748e07202e4f2026cb68cb5f13fed21961f4c8efb13f6.
The original independent audit (analyzer SHA256
30aa563d8c523ba50204b0687d74875df4b7891d176e1d7b6d3584bd970e79c6)
must pass first. Use all 12 frozen models, 32 inputs, three perturbation norms,
three eta profiles and three generation budgets. Do not select cases by results.

Change only settlement semantics. STOP freezes the current decoded output
until stage T=2. There are no further generation actions, no new observation of
the hidden target H, no new generation coins, and no modeled waiting cost.
The existing conditional posterior remains unchanged. The target is settled
at T with eta_T. Thus every node's STOP value is CE_eta_T(U(node,H)), regardless
of the node's current stage. Between STOP and T the continuation value is
already measurable under current information, so the intervening risk maps
act on a constant. This is an abstract valuation convention; zero-cost waiting
does not assert real latency or energy savings.

Continuation remains CE_eta_depth(next-state value) minus the known action
price. Keep the same recorded U, state graph, posterior, hard feasible set,
initialization and action costs, kappa, and STOP-first/action-order tie policy.
Do not reinterpret the fixed schedule as learned or calibrated preference.

Recompute the entire known finite DP and all 21 input-conditioned committed
paths. Re-evaluate the selected policies on all four padded coin sequences
and the same hidden-target posterior. Report each contract separately.

Predeclared identities and bounds:
1. Neutral (0,0,0) and constant (4,4,4) values agree with the original contract,
   within the declared float64 tolerance. Near numerical ties may select
   equivalent actions and must be reported separately from value errors.
2. Increasing (2,4,8) has fixed-T STOP value no larger than the original STOP
   value, because CE is nonincreasing in eta. Monotone backward induction
   implies every feasible fixed-T DP value and committed-path value is no
   larger than its original counterpart.
3. Each contract's feedback value dominates every legal committed path.
4. With zero generation perturbation, optimal feedback equals the strongest
   input-conditioned committed path under both contracts, for every profile.
5. Every selected coin path satisfies its generation-only hard budget.
6. For constant eta, padded terminal-return CE equals the nested value.
   No flat-CE identity is claimed for increasing eta.

Differences in feedback-minus-committed advantage, common external mean U,
mean U-minus-MAC cost, path length or MAC have no predeclared monotone sign.
Record them, including negative and zero differences.

For the equally weighted finite set of 32 inputs and each model/noise/profile/
budget, additionally separate:
F = max_path mean_input(committed value),
C = mean_input max_path(committed value),
D = mean_input(feedback value).
Then D-F=(C-F)+(D-C). C-F describes contextual input adaptation and D-C
describes reacting to later generation noise. F is an empirical known-model
oracle on this finite input set, not a held-out trained baseline.
The ratios (D-F)/kappa and (D-C)/kappa are optimistic constant-extra-query MAC
ceilings in this Linear-MAC utility contract, not measured execution budgets.
A paid planner or critic also changes feasible generation choices; the full
297216-MAC enumerator per input is never treated as free deployment.

Retain source/protocol hashes, input manifest/result hashes, all per-group
summaries, selected actions and coin-terminal indices, values and accounting
arrays, validation counts and numerical failures. Place outputs on the ROG
workspace; no large download to the constrained local workspace is required.
A successful diagnostic closes this settlement-semantics sensitivity check
only. It does not validate human preferences, learned-belief calibration,
end-to-end NDU training or an affordable deployed feedback controller.
