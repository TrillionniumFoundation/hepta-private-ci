# Prior-result audit: fixed-B147 repair with a preserved positive path

Status: source and historical-result audit, 2026-11-30. **The requested construction is already implemented and has already passed the complete five-parent historical GEN experiment. No new solver, model evaluation, graph, target, or experiment was run for this audit.**

## Finding and action

The proposed combination—fixed Belief, 147 Q coordinates, an old-policy safe witness at every state, one positive-advantage target, and an old-policy path that keeps that target reachable—is the existing Safe-Q method. It is not merely similar to an earlier all-state advantage argument. Every requested construction step appears in the original executable `safe_q.py`:

| Requested step | Existing function |
|---|---|
| Exact old-policy values and all legal advantages | `old_context` |
| Positive root-to-state path under the old policy | `old_context` maximum-product pass and `path_nodes` |
| One deterministic advantageous target | `select_target` |
| Old action defeats every negative-advantage action; other safe actions remain allowed | `constraints` first loop |
| Preserve every action on the chosen old path | `constraints` path loop |
| Force the advantageous target to win | `constraints` target loop |
| One minimum-displacement QP and nonnegative dual | `solve_dual`; later active-set replacement |
| Exact lower bound for the recorded halfspaces | `exact_dual` |

These are complete source reads at immutable commit `d5ac23486df84994db2f779a95e54da0455dc0fe`. The core is 11,063 bytes, SHA256 `579f60dcc879fcbf9ca4e80ed825fd70a575677e09928413835ed98b912b6ab0`. The earlier `RPI_PROPOSAL.md` also states this construction and its limitations. Full source and aggregate pins are in [SOURCE_PINS.json](SOURCE_PINS.json).

The correct next action is to reuse the completed method, its sealed candidates, and its comparisons. Reimplementing this planner, raising its old sweep cap, or repeating its original five-parent run would duplicate completed work. The audit below reconstructs the reasoning and identifies what that evidence does and does not establish.

## The completed experiments, including the solver improvement

The runs use the same five original parents and each parent's 32 historical GEN worlds. Values below are candidate-minus-parent mean task utility; they are not trading returns. A strict repair requires both the original quality gate and the exact all-state/path certificate. The original quality gate is mean improvement greater than `1e-8` with worst-world loss at most `0.05`; the successful strict repairs here have worst-world change exactly zero.

| Fit | V1 mean | V1 strict repair | V2 mean | V2 strict repair | V3 mean | V3 strict repair |
|---:|---:|:---:|---:|:---:|---:|:---:|
| 11 | 0.0011916319495692898 | Yes | 0.0011916319495692898 | Yes | 0.0011916319495692898 | Yes |
| 23 | 1.5569143196891844e-16 | No | -0.004695776939982018 | No | 0.001050272652491106 | Yes |
| 37 | 0.000034888859113405696 | Yes | 0.000034888859113405696 | Yes | 0.000034888859113405696 | Yes |
| 53 | 5.724587470723463e-17 | No | 0.001862919286893752 | No | 0.001862919286893752 | Yes |
| 71 | 0.00015806893859549465 | Yes | 0.00015806893859549465 | Yes | 0.00015806893859549465 | Yes |

Sources: the original public aggregates [Q147 V1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5ac23486df84994db2f779a95e54da0455dc0fe/qualification/wsp_renewal_actual_results_20261129/Q147_V1.json), [Q147 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5ac23486df84994db2f779a95e54da0455dc0fe/qualification/wsp_renewal_actual_results_20261129/Q147_V2.json), and [V3 actual summary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5ac23486df84994db2f779a95e54da0455dc0fe/qualification/wsp_renewal_safe_q_active_20261129/evidence/V3_ACTUAL_SUMMARY.json). This audit reads those aggregates; it does not replace their private original RESULT digests with the aggregate's own digest.

V1's minimum-local-displacement target ranking selected negligible exact advantages for fits 23 and 53. V2 already addressed that issue by requiring the exact preserved-path gain to exceed `32 * 1e-8` before applying the same ranking. This filtered 37 of 1,011 reachable positive-advantage targets. V2's fit53 candidate had positive mean utility but failed all-state safety; it must not be counted as a strict repair.

V3 then changed only the numerical solver. Before each cold solve, it authenticated V2's target, path, complete matrix and right-hand-side bytes. All five parents passed exact radius, serialized actual target/path, all-graph Fraction safety, and the original F64 quality gate. Its maximum active support was seven; no exact-dependency fallback was exercised on these actual inputs. Thus the previous two numerical failures were not infeasibility results for those fixed sufficient polyhedra.

The executed V3 source is `231a335b0eb58c0df85537e30b7027eb024faaa8`, protocol SHA256 `584960cf77357bd68b323be9c7e227345caf1e349840514c0583968f87b56030`. The private original RESULT is 54,538 bytes / `d47348999931300019702e8b34a5bc6761fb7c23591298ae3086439dfdd45668`. Driver cost was 7.5307656199999995 CPU seconds and 8.004174438000518 wall seconds. It counted 480 original cached-head calls, 480 ordered-F64 policy DPs, 640 postcheck exact DPs plus 160 planning exact DPs, and 320 exact occupancy passes. These are complete historical development costs, not a matched-quality speedup claim against backpropagation. No hidden forward, new world, neural-loss gradient, or production promotion occurred in that run.

## Exact finite-DAG certificate

Keep the original graph, legal masks, terminal payoffs, edge fees and stored edge weights. Treat each finite binary64 graph number as its exact dyadic rational. Continuing edges strictly advance the original tick, so the graph is acyclic; no stationary infinite-horizon limit or unlimited reset is used.

For old policy `pi0`, compute its exact values and one-step action values:

\[
V_0(s)=Q_0(s,\pi_0(s)),\qquad
Q_0(s,a)=
\begin{cases}
t(s,a),&a\in\{0,4,5\},\\
\sum_{(p,s',f)\in E(s,a)}p\,[V_0(s')-f],&a\in\{1,2,3\}.
\end{cases}
\]

Define `A0(s,a)=Q0(s,a)-V0(s)`. The old chosen action has advantage exactly zero. For a candidate deterministic policy `pi`, let `D(s)=Vpi(s)-V0(s)`. Direct substitution gives

\[
D(s)=A_0(s,\pi(s))+\sum_{(p,s',f)\in E(s,\pi(s))}pD(s').
\]

Repeated substitution terminates on the DAG. With candidate weighted occupancy `d_pi`, the exact identity is

\[
D(s_{\rm root})=\sum_s d_\pi(s)A_0(s,\pi(s)).
\]

This needs nonnegative weights, not exactly normalized outgoing sums. It is a theorem about the original stored weighted DAG. Calling `d_pi` a physical probability without an additional law-normalization contract would overstate it. The existing exact checker explicitly preserves the stored values rather than normalizing them.

If every selected candidate action has nonnegative exact advantage, every state value is nondecreasing. To obtain a strictly positive initial value, one also needs a selected positive advantage with positive *candidate* occupancy. Old occupancy alone does not supply that condition after a shared-weight edit.

Fix an old-policy path `s0=root,s1,...,sk=target`, with strictly positive stored weights `p0,...,p(k-1)`. Require `pi(si)=pi0(si)` for each nonterminal path position `i<k`, and require one target action `a*` with `A0(sk,a*)>0`. Then

\[
d_\pi(s_k)\ge \omega:=\prod_{i=0}^{k-1}p_i>0,
\qquad
V_\pi(s_0)-V_0(s_0)\ge\omega A_0(s_k,a_*)>0.
\]

The empty path at the root has product one. The source's maximum-product predecessor pass is a deterministic way to select one such path; it is not a new solver or an occupancy computation. Other paths can only add nonnegative occupancy. A conflicting target/path constraint is a refusal of that chosen convex family; it does not license silently changing the target or path.

## How the already implemented 147-dimensional cell works

The three continuation rows each have 49 augmented-hidden coordinates. Belief's 49 words stay fixed. The original shared radius is

\[
\|\Delta Q\|_2^2\le R^2=\tfrac14\|Q_0\|_2^2,
\]

checked as exact rationals on the final represented words. It is not a radius based on Belief norm, and an artificial coordinate box such as `R/sqrt(147)` is not substituted for it.

With a fixed hidden row, each continuation score is affine in the mathematical Q edit. STOP and the two terminal scores are fixed by the original clipped-sigmoid kernel. In particular, Q edits cannot make an arbitrary terminal label beat the other fixed terminal scores. A terminal target must be the original legal fixed-terminal winner under the actual lowest-index tie rule.

At each state let the safe witness be `w=pi0(s)`. For each legal negative-advantage action `b`, constrain the witness to beat it. If `b<w`, a strict inequality is needed; if `w<b`, equality suffices because the witness wins the tie. The winner can still be another safe action. This is less restrictive than preserving the entire old policy, but remains only one sufficient convex subfamily of all improving policies.

Add all-competitor constraints at path nodes to preserve the original chosen action, and at the target to force `a*`. Stack all 32 GEN worlds for the same parent into one shared 147-coordinate system. The existing planner minimizes

\[
\tfrac12\|\Delta Q\|_2^2\quad\text{subject to}\quad C\Delta Q\ge r.
\]

The original numerical solver's success flag does not prove an exact optimum, feasibility of its serialized output, or global optimality of the neural policy. Likewise, a failed solve or a certified exclusion for this one sufficient system does not exclude other targets, other witnesses, other safe policies, joint 196-coordinate edits, or representation changes. The V3 actual results directly demonstrate why V2's unfinished iterates must not be interpreted as infeasibility.

## Floating-point boundary and final admission

The mathematical linear score comparison is a proposal geometry. Adding a solver displacement to an anchor, serializing a model, and reducing 49 binary64 products can change the observed relation. A cached F64 score plus an ideal dot-product displacement is not automatically the new `strict_scores` output. The successful original experiment therefore checks the whole serialized candidate through the original score kernel and actual tie order, then binds the selected actions to the exact DAG certificate and original utility gate.

Exact positive gain can be smaller than a F64 ULP or the original reporting threshold. Fit23 V1 is an actual example of a certified tiny change that fails the intended improvement gate. Do not replace the F64 gate with `Fraction_gain > 0`.

A later, already existing helper, `ordered_dp.py::prepare` in the safe-ray history, calculates both the exact old-policy action values and the source-ordered F64 action values. Its safe set requires both comparisons to be nonnegative. Under finite intermediates, nonnegative edge weights, and identical source ordering, reverse induction through the ordered F64 operator proves nondecrease when every candidate action belongs to that intersection. This is useful reusable engineering, not a new policy-improvement theorem. Even a strict local increase may round away on an ancestor path, so strict root improvement still requires the actual root-value check. This audit does not retroactively add that later helper to the earlier frozen V3 source or rerun any original candidate.

Full serialized Q/B/nonhead protection, the exact original ball, actual legal argmax, full candidate occupancy, exact PDI, original F64 utility, and complete owner/byte evidence remain distinct gates. A source-specific finite-DAG proof does not establish fresh-world performance, a different task law, original NumPy/native compatibility, market profit, or production authority.

## What remains useful, and what this audit does not authorize

1. **Use the V3 sealed result as a completed comparator.** Do not rebuild the path planner or repeat its five original GEN runs. If an existing study needs these weights, recover the original model/candidate seals by their recorded identities.
2. **Carry forward the already frozen confirmation design.** GEN selected the targets and built the constraints. The five-parent success count is historical development evidence. Independent fixed-world evaluation is the relevant remaining quality question; changing candidate selection after seeing it would change the study.
3. **Keep separate experiments separate.** A registered native transaction proves its own source/byte/constraint/attainment chain. It does not replace independent Python quality or compatibility gates. Conversely, the historical V3 graph proof does not authorize a runtime transaction.
4. **Treat broader policy search as a genuinely different hypothesis only when specified.** The old all-state sufficient set can exclude an improving policy with negative advantage at a zero-candidate-occupancy state, or with positive terms compensating negative ones. That is a limitation of the sufficient family, not a defect in its proof. Existing ray/frontier or terminal-only studies must be checked before proposing another relaxation.

Concrete falsification or refusal conditions are: changed graph/H/model identities; no legal positive-advantage target under the fixed-B terminal restriction; a zero-weight or changed-action path; unverified tie margins; serialization/radius/protected-word failure; an actually selected negative-advantage action; a failed exact PDI or occupancy binding; absent strict original F64 gain; numerical or resource abstention; incomplete process ownership; and unavailable complete original bytes. None should be converted into a global impossibility claim.

No new implementation or numerical run is necessary to answer the present request. The operational planner already exists, and its actual V3 success resolves the proposed original GEN feasibility question. The current work is retrieval and correction of the research record so that subsequent work addresses a remaining question.
