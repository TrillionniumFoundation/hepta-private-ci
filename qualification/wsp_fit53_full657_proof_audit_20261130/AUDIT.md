# Fit53: the complete 657-row obstruction was already certified

## Decision

No new full-system QP is warranted to answer whether the original shared Q147 head can attain all 32 fixed-B GEN upper values inside the original ball. The old necessary-row audit already answers that question in the negative, subject to its authenticated source and numerical premises. Its complete system has 657 rows, but the exclusion uses only 48 nonzero multipliers. All 48 rows were separately proved necessary for upper attainment. The later 46-row feasible point solves a strictly weaker system and does not invalidate this certificate.

This is a recovery and audit of an existing result, not a new optimization result. This audit performed no model forward, graph DP, minimum-hit DP, optimizer call, parameter update, or new-world draw.

The conclusion concerns the exact real evaluation of the recorded finite DAG, with its original represented edge, fee and payoff words. It is not a certificate of the global optimum of the ordered binary64 evaluator, a guarantee about future worlds, or an exclusion of local improvement over the incumbent.

## 1. What is fixed

Let q0 contain the original three continuation-score rows, each with 49 represented binary64 coordinates. The original fourth, belief row B49 is fixed. The hidden H49 vectors, legal masks, graphs, costs, graph terminal payoffs and all 32 GEN worlds are fixed. For a final represented Q147 head q, define the real displacement d=q−q0 and the original radius by

R² = ||q0||² / 4.

The family therefore requires ||d||² ≤ R². A numerical solver's unrounded delta is not automatically this represented displacement.

At each state, frozen B scores determine a single legal terminal winner among actions 0, 4 and 5, with the original lowest-index tie rule. The fixed-B oracle then optimizes over that terminal winner and all legal continuation actions 1, 2 and 3. Its terminal *rewards* remain the original graph rewards, rather than the B confidence scores. This restricted oracle is distinct from an oracle allowed to replace the frozen terminal direction.

With uniform positive weights 1/32, attaining the average of the 32 individual fixed-B upper values requires attaining every individual upper value, because each exact regret is nonnegative.

Source: original `optimal_support.prepare`, `policy_cell.build_cell`, and `value_graph.strict_scores`; source identities are in `SOURCE_READBACK.json`. The frozen original necessary-audit protocol and source references are available at [PR7487 source](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0091b8f0e8f5a95f0ce0872d957fd878275a49ca/qualification/wsp_renewal_necessary_actual_20261129).

## 2. Why the 48 positive rows apply to every upper-attaining policy

The original 657-row matrix came from the positive support of one canonical lowest-index fixed-B optimal policy. It would be incorrect to assume that every one of those canonical choices is mandatory for every upper-attaining policy. Tied optimal choices can change which states are reached.

The later necessary-row audit resolves this issue for the actual dual support:

1. It rebuilds all fixed-B Bellman optimal-action sets using exact fractions of the recorded finite words. It checks the original canonical policy, row order, full matrix, outer right-hand side, identities and multiplier vector against their original hashes.
2. For every node used by a nonzero multiplier, it checks that the required winner is the unique exact Bellman-optimal action.
3. It computes the minimum target-hitting **mass** over the entire optimal-action DAG. For a target t, h(t)=1; elsewhere h(s) is the minimum, over all Bellman-optimal actions at s, of zero for a terminal action or the nonnegative weighted sum of successor h values for a continuation. The value at the initial state must be strictly positive.
4. Only rows whose unique action and positive minimum mass are both established retain their old multipliers. All others receive zero. The filtered exact certificate is then recomputed; no multiplier reoptimization is performed.

For fit53, all 48 original positive rows were retained. They concern 45 distinct nodes: all 45 have a unique optimum and strictly positive minimum hitting mass. There were zero optimal-tie nodes, zero unique-but-avoidable nodes, and zero discarded positive rows. The filtered multiplier hash and complete exact certificate equal the original values.

The minimum-hit test is stronger than merely following a unique-optimal prefix. The source computes both kinds of information, but `bound_audit.audit` uses the exact minimum-hit test for this decision.

### Why initial-state optimality suffices

The exact performance-difference identity writes initial regret as the sum of nonnegative occupancy times nonnegative Bellman regret. Thus an initial-state upper-attaining policy takes an optimal action at every positive-occupancy state. Its choices at unreachable states can be replaced by optimal actions without changing its initial value or reached trajectory. If the minimum target-hitting mass over all such optimal policies is positive, that policy must reach the target. A unique optimal target action is then mandatory.

The recorded outgoing masses are not silently renormalized. The graph validator checks nonnegativity, acyclicity, finite values and its original near-normalization tolerance. The recurrence and nonnegative-regret argument require nonnegative coefficients and a finite DAG, not exact unit row sums. Accordingly, the proof uses hitting mass rather than asserting that every value is an exact probability.

Evidence: [original necessary actual summary and provenance](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0091b8f0e8f5a95f0ce0872d957fd878275a49ca/qualification/wsp_renewal_necessary_actual_20261129/evidence/actual_20261129). The old fit53 result is 12,586 bytes, SHA256 `7e93ad22a9bd1c75a9dc3848d6904b900e5be7f52721f7e84b6f12e3f44101bf`. This audit reads the original public aggregate and authenticated downstream full-fraction record; it does not claim to have rerun the 45 minimum-hit DPs or independently restored that old private per-node file.

## 3. Why floating-point action selection implies the outer halfspaces

The actual continuation scores are 49 binary64 products followed by the original sum. The original numeric profile authenticates the source, NumPy/runtime identity and round-to-nearest with gradual underflow. `policy_cell.row_enclosures` bounds all corresponding arithmetic errors uniformly over the original ball.

Specifically, it uses u=2⁻⁵³, η=2⁻¹⁰⁷⁴, γ98=98u/(1−98u), and an absolute error term 98η/(1−98u). The product-magnitude envelope uses the original parent words and the safe displacement bound ||q0||1/2. The source also rejects an unproved finite-intermediate-range condition.

For a required winning action and each legal rival, the exact difference in continuation logits is an affine function of d. The necessary outer RHS subtracts the two score error bounds and is rounded toward −infinity. Hence any represented head in the original ball whose actual scores choose the required action must satisfy that outer inequality.

The outer system deliberately relaxes strict ties: a higher-index winner actually needs a strict score advantage, whereas the outer row only requires the weak inequality after the rounding allowance. This enlarges the admissible set and is safe for exclusion. The separate 10⁻⁸ inner tie margin is not used to manufacture this infeasibility result. Although the original numerical multiplier came from an inner proposal, it was evaluated against the outer RHS with exact rational arithmetic.

Only the 48 certified necessary rows need this implication. Other rows carry multiplier zero. The argument does not assert that all 657 rows are a sufficient or universally necessary description of all oracle-attaining policies.

## 4. Exact exclusion, independent of numerical convergence

For A d ≥ b and any λ≥0, set v=Aᵀλ and α=λᵀb. Completing the square gives

½||d||² ≥ α − ½||v||² = L.

Every multiplier, matrix coefficient and RHS word in the original certificate is interpreted as its exact dyadic rational. The certificate needs neither KKT convergence nor a claim that λ is dual-optimal.

The preserved values are:

| Quantity | Value or rigorous enclosure |
|---|---:|
| L | approximately 0.2949534994030081 |
| R²/2 | approximately 0.22549397181824551 |
| 2L−R² | approximately 0.13891905516952513, strictly positive |
| R | [0.671556359240600, 0.671556359240601) |
| √(2L) | [0.768054033780186, 0.768054033780187) |
| √(2L)/R | [1.143692592902710, 1.143692592902711) |

In particular,

2L−R² =
30681090608507737829196068218010487289696631594775406192303481836726029 /
220855883097298041197912187592864814478435487109452369765200775161577472
> 0.

All three square-root intervals were produced using integer square roots and verified by exact rational squaring. No floating-point square root is used as a proof boundary. `ARITHMETIC_READBACK.json` retains the full fractions for L, R², α, β, the margin and all interval endpoints.

### The radius limitation

For this fixed recorded affine system, any feasible displacement has norm at least √(2L), so its radius would need to be at least 1.143692592902710 times the original radius. This is a necessary lower bound for that fixed system; it does not establish feasibility at that radius.

It is **not** a justified statement that the actual floating-point model must expand its allowed radius by at least 14.369259290271%. The outer RHS was derived from an error envelope valid at the original radius. A larger ball requires a correspondingly valid envelope, and its relaxed RHS can change. Reusing the old RHS outside its qualification domain would skip that premise. The existing certificate is enough to exclude the original ball; it does not settle larger-radius model feasibility.

## 5. Why the 46-row primal is consistent

The later cutoff-1 system retains 46 of the 48 positive rows and removes original rows 591 and 596. Its independently checked exact real point has

| Quantity | Existing certificate value |
|---|---:|
| ||d46||² | approximately 0.4219317441167571 |
| R²−||d46||² | approximately 0.029056199519733913 |
| Smallest of the 46 row slacks | approximately 1.0000835884840673×10⁻⁸ |

This audit parsed the already stored NPY arrays with standard-library code, checked their complete hashes, and recomputed all 46 exact slacks. They equal the old certificate word for word as rational numbers. It additionally checked the two removed rows at that very same point:

| Removed original row | Exact slack | Approximation |
|---|---|---:|
| 591 | −9841085833712594422867935754563737 / 166153499473114484112975882535043072 | −0.05922888091385035 |
| 596 | −673465740153298613668376547466007 / 10384593717069655257060992658440192 | −0.06485239177400755 |

Both removed constraints are violated. The point therefore supplies no feasible point for the 48-row certificate or full 657-row system. No new candidate is created by this audit, and the old primal was not a serialized and evaluated neural head.

A real point satisfying the 46 rows inside the ball also proves that no alternative nonnegative multiplier direction on those same 46 rows can exclude that same ball: λᵀb ≤ λᵀAd ≤ R||Aᵀλ|| for every λ≥0. This closes the old 46-row dual-search question, not the full-system exclusion.

The original point/result is 7,830 bytes, SHA256 `9121958e4823c72e6ba7994a8e9f4ddcb01560f477361283d29a7c5a40182bdd`; its complete science archive is 5,897 bytes, SHA256 `7d45b5953b1c5611014b1db9f54879ce0f2267dcf3d7b498401fe67ab5fe4cc0`. Frozen source: [cutoff-primal study](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1f2a98b1fbd30f47d92f38d5c1ada8e637a45c38/qualification/wsp_fit53_cutoff_primal_20261130).

## 6. Existing quantitative gap: positive but very small

The old quantitative study and its later fixed-ray loss filtration already recorded

g = 5764607523034235 / 166153499473114484112975882535043072
  ≈ 3.469446951953614×10⁻²⁰.

For the original exact, uniformly weighted recorded-DAG objective, the authenticated conditional shared-head upper bound is U_B*−g. The old weighted fixed-B upper is approximately 0.30209100870459216. Its full exact fraction and the shared-head bound are retained in `ARITHMETIC_READBACK.json`.

This g is a lower bound on loss from the unrestricted fixed-B graph oracle to the constrained shared-head family. It is not the incumbent's global-optimality gap, the 0.138919 norm-squared margin, or a practical improvement prediction. The old 32 cutoff checks did not improve g. This audit only reconciles their stored results and the exact subtraction; it does not repeat those checks. The recorded bound explicitly does not claim to bound the ordered-F64 evaluator without an additional arithmetic-error bridge.

The original quantitative fit result is 40,274 bytes, SHA256 `80511833db35c11579f275b59e8cd5991976cfa8cd8214952330e54dff10f269`. The later complete filtration fit is 55,534 bytes, SHA256 `c0617aadad6bc4b5d313e50b1b8b5648ed1cd31f6ef0196fe8177fdf56685f70`; original protocol/source: [PR7615](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/84b44753dd180331355d102dfbe780f26799a88c/qualification/wsp_renewal_loss_filtration_actual_20261130).

## 7. Evidence scope and next decision

The original adapter checked the whole original archive and member set, original owned receipt, matrix/row identities, original full multipliers, unfiltered exact fraction, cached scores/targets, complete source closure and the original numerical profile before the necessity test. Its positive control required fit53's retained support and full exact certificate to equal the originals. The original execution finished with exit 0, a reaped child, certain cleanup and complete independent archive readback. The mathematical helper's authority flags remain false; the separate owned driver supplies the source and execution authentication.

This audit independently read the source chain and original public necessary-audit record, then verified scalar/rational relationships against the complete later filtration result and the already recovered exact primal/matrix arrays. It does not manufacture a fresh runtime admission or claim to recover the old private multiplier NPZ. A preliminary ad hoc source-list check hit a basename collision between two different `DRIVER_PROTOCOL.json` files; the corrected reference mapping matched all 13 read executable sources. That inspection error is preserved in `SOURCE_READBACK.json` and did not execute or modify the original science.

The resulting research decision is:

- Do not run another full657 QP merely to ask whether the original fixed-B Q147 ball attains all 32 oracle uppers. That blocker was already certified.
- Do not run another dual search on the exactly feasible 46-row subset to try to exclude its original ball.
- Local improvements, different fixed-B policies below the oracle, changes to B, a different representation, or a separately justified larger-radius family remain different questions. The certificate excludes none of those wholesale.
- An absence of full-feature alias conflicts also does not imply a shared linear head inside the ball is feasible; these are different necessary conditions.

New work in this audit is limited to reading existing sources/records, exact arithmetic, 48 old-point row checks and packaging. The arithmetic body used approximately 0.035450306 CPU seconds and 0.035465859 wall seconds, excluding imports and final write. No new original-data experiment was launched.
