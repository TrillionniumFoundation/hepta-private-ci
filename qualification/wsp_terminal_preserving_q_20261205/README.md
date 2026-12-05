# A 61-word Q edit with complete TRAIN64 all-cost retention

The terminal-preserving compiler produced one fixed candidate that improves the complete TRAIN64 mean while preserving every enumerated native State for every nonnegative additional cost under the declared reference objective. It changes **61 of the 147 permitted F64 Q parameters**, preserves all **4,177 protected neural words**, passes both independent/native value checks, and passes an actual full Runtime artifact → guard → inverse transaction on the entire 64-world cohort.

In total, 4,263 of the 4,324 neural words remain unchanged, including 86 permitted Q words that the selected edit leaves untouched.

This package includes the full predeclared target menu, five exact infeasibility certificates, a retained-dual L1 near-optimality certificate, and two matched-information gradient comparisons. Both final gradient models remain in the record despite failing preservation. These are results on the original TRAIN64 schedules, **not a new holdout or market result**.

## Fixed identities and scope

| Object | SHA256 |
|---|---|
| True trained checkpoint, 384,440 B | `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937` |
| Fixed hybrid reference, 435,016 B | `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7` |
| Selected T61 checkpoint, 384,444 B | `b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921` |
| Fixed final T-FISTA, 384,442 B | `cbc9a07739bb1d9a78a8f1808811f9fedca98b0ffe6807db601bb19a6870cc6c` |
| Fixed final T-Adam, 384,415 B | `17dfe3061bd66413f710f05a1a7d2effad50a95aec4758c85b95f08710e9cfb3` |

The reference uses the recovered physical transition tables with exact row normalization and a TRAIN-fitted decoder table. It is a fixed hybrid benchmark reference: the decoder is not independently authenticated population truth, the normalized evaluator does not reproduce the old raw Oracle byte for byte, and there is no claim of continuous CTMC or external market correctness. Environment evaluation remains independent of the candidate's model parameters.

The 85→48 encoder, Belief output, physics and nonnetwork fields are fixed. Only the three continuation readouts, each 48 weights plus a bias, may change. Actual payload size is 4,324 F64 words; a historical metadata count of 4,332 is not the payload length. SUBMIT0 and SUBMIT1 are the actual binary-label terminal actions. This archive does not establish financial Call/Put semantics.

## Why the terminal restriction closes the all-cost gap

The earlier joint Q91 candidate passed a finite-cost closure guard but failed the stronger all-cost TRAIN check. That earlier result remains in [PR 8034](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8034). The current family admits, at each native State, only the old action and immediate SUBMIT actions with certified nonnegative one-step advantages under **both** the original F64 linear objective and the Q32-fee NDU objective at zero additional cost. It admits no new WAIT, READ, REPAIR or STOP action.

For an immediate SUBMIT, the expected clipped payoff is affine in additional cost over `[0, 2]`. The old policy's payoff is a convex mixture of clipped affine path payoffs with nonnegative future fees. Their difference is concave. Its zero-cost lower bound is nonnegative, and its value at cost 2 is zero; therefore the whole interval is nonnegative. At cost at least 2, both policies saturate to −1. Where the action stays unchanged, reverse order on the strict State DAG propagates the guarantee. Extra cost does not enter the policy features, legality or transition law.

Both fee-specific gates are retained. Native F64 fees and Q32-converted fees need not be identical, so a zero-cost NDU lower bound of exactly zero cannot by itself replace the linear gate. The full theorem and frozen implementation are retained under `compiler/`. The actual all-cost reader separately enumerates complete fixed-policy suffix terms, every required comparison knot and its query closure; it is not a sampled cost grid.

## Complete menu and exact parameter acceptance

The original ordered 25-target menu was fixed before this experiment. Six READ targets are structurally excluded by this family. Each of the remaining 19 targets receives one primary LP. Five numerical infeasibility results receive one predeclared certificate construction; all five yield exact positive contradictions under the original margin and parameter box. All 14 serialized feasible proposals are preserved as exact word patches. Only after the complete menu is available does the fixed first-passing rule choose **index 2, TRAIN ordinal 43, State 19506, SUBMIT1**. No other proposal receives native quality evaluation in this study.

The chosen system contains 34,876 preservation comparisons plus two target comparisons, 38,214 constant terminal comparisons and 295 auxiliary LP inequalities. The parameter budget is `||Δ||∞ ≤ 16`, `||Δ||1 ≤ 128`; the required margin is `δ = 2^-20`, with a per-Q native rounding allowance `ε = 2^-35`. The solver uses a fixed internal margin `2δ`; F64-serialized parameters are checked against the original `δ` contract. Solver success is only a proposal until exact and native gates pass.

T61 changes 60 weights and one bias: 32 WAIT weights, 22 READ weights, six REPAIR weights and the WAIT bias. Its exact L1 displacement is `4740044764078019705/4611686018427387904`, approximately **1.0278333661783858**. Its largest coordinate displacement is approximately **0.0625097918286313**. These are parameter-displacement norms, not calibrated computation or financial costs. The chosen target differs from Q91's target; those two experiments are not identical-target optimizer comparisons.

### Five exact negative certificates

Targets 1, 13, 14, 16 and 20 each have a 99-row nonnegative-multiplier contradiction under the original margin and the original 294-variable box. A separate implementation checked 495 support rows, all original affine score translations and exact box residuals: **67,323 checks passed**. A subsequent read-only source pass verified all **302 distinct support contexts** against the original 32 feature extraction streams, including hidden words, score words and State records.

Each certificate excludes its particular fixed target in this sufficient terminal-preserving system. It does not prove that every useful edit, every parameter budget or every neural network is infeasible.

### Exact retained-dual near-optimality

The accepted T61 solver already retained all 35,173 inequality marginals. No optimizer was called again. The audit clips each saved F64 multiplier to be nonpositive, reconstructs the **original-margin** RHS, and applies exact residual-corrected weak duality over the parameter box and auxiliary L1 simplex. It also verifies all 34,878 candidate inequalities and 38,214 constant comparisons.

| Quantity | Exact-bound display |
|---|---:|
| Valid global L1 lower bound in the fixed sufficient class | 1.0274371239874600 |
| Actual serialized candidate L1 upper bound | 1.0278333661783858 |
| Maximum remaining L1 optimality gap | 0.00039624219092591775 |
| Relative gap | 0.0385512091711% |

The full read-only audit made **929,875 checks in 4.584 seconds**, with no solve or forward. A second independent implementation checked the 224 nonzero support rows, all retained multiplier words and both full model word vectors: **1,878 checks passed**. This is near-optimality for L1 in one fixed target's sufficient affine class. It is not minimum L0, global neural-network optimality, or maximum attainable NDU value.

## Actual complete native comparisons

Each of the three fixed models receives exactly 32 linear and 32 all-cost reader calls, covering all 64 TRAIN worlds and all 29,215 native States. The original finite all-legal closure with 199,931 augmented States is used only as part of the zero-cost action-mask provenance. It is not substituted for the all-real-cost proof.

| Method | Linear mean gain, displayed interval | NDU mean gain at zero extra cost, displayed interval | Linear negative / unresolved States | All-cost negative / unresolved comparison knots | Qualified |
|---|---|---|---:|---:|---|
| T61 direct compiler | `[0.005963930014552, 0.005963930015067]` | `[0.003901812894183, 0.003901812894673]` | 0 / 0 | 0 / 0 | Yes |
| T-FISTA final iterate | `[0.005695078832795, 0.005695078833228]` | `[0.003753101259077, 0.003753101259491]` | 9 / 4 | 32 / 4 | No |
| T-Adam final iterate | `[0.002315984190938, 0.002315984191754]` | `[-0.000551598209855, -0.000551598209075]` | 36 / 5 | 106 / 1 | No |

The linear table entries are decimal outer displays of the independent linear enclosures; the original native enclosures can be slightly wider. The complete source intervals and exact rational endpoints are preserved in the result records. The rounded table is for reading only and never drives a gate.

T61 changes 438 actions, all admitted immediate submissions. Both objectives have ten strictly improved roots and 54 exactly unchanged roots. Its all-cost proof checks **70,251 comparison knots and 102,301 required queries**. FISTA changes 456 actions and needs 70,259 knots / 102,430 queries; Adam changes 649 actions and needs 70,435 knots / 102,960 queries. Every State remains in each comparison, including failures and zero-gain worlds.

A separate compact arithmetic audit checked all three complete outputs and their cross-method reference identities: **6,947 checks passed**. It does not pretend to repeat full model forward or dynamic programming; the original execution retains those checks and complete stream hashes.

## Matched gradient information and complete cost accounting

FISTA and Adam receive the same selected 34,878 affine constraints, same fixed terminal comparisons, original trained Q initialization, 147-coordinate domain, target, margin and budgets. Neither reads the direct candidate, solution or duals. Both methods retain the original predeclared maximum of 50,000 steps, with constraint-only early stopping checked every 250 steps. Both actually reach 50,000 steps. Only their final iterates are evaluated.

The direct LP minimizes L1 subject to hard inequalities. The gradient methods minimize squared hinge violations with projected parameter budgets. This is a matched-information feasibility comparison with different secondary objectives, not an assertion that every gradient algorithm has been exhausted. The final exact original-margin violations are **13 for FISTA and 38 for Adam**. Both candidates remain within the same parameter budgets, so both proceed to native measurement rather than being discarded.

| Stage | Actual observed wall seconds |
|---|---:|
| Full direct menu, including construction, 19 primary LPs and five certificate solves | 69.873260599 |
| Direct construction, included above | 5.114563710 |
| Selected index-2 LP only, included above | 1.942826243 |
| Direct full native comparison | 30.644439814 |
| Shared gradient construction | 3.360791298 |
| FISTA training | 90.741200061 |
| Adam training | 91.384562374 |
| Exact verification for both gradient candidates | 13.694447209 |
| Complete two-method gradient training process | 199.286124691 |
| Complete two-method native comparison | 57.356979910 |
| Full T61 owner transaction harness | 10.925614500 |

This table does not amortize away target search, the source/proof recovery work, native validation or earlier reference construction. The gradient study is a prespecified follow-up after the direct target was selected. These single observed runs do not establish a universal speed ratio. A tiny hinge loss or a positive mean does not certify preservation; the actual failure States remain decisive.

## Actual full-cohort artifact, guard and inverse

The qualified all-cost Runtime CLI processes the **entire 64-world T61 cohort in one transaction**, under the unchanged 30-second proof budget and separate compensation window. The harness observes initialize, tool-list and one roundtrip RPC: three RPCs, **249 checks passed**. It reads actual candidate and restored artifact bytes, actual journal intent and completion files, and the exact serialized semantic result. The restored artifact is byte-identical to the original full overlay.

The previous pairwise reader and full-cohort owner have different remaining-budget metadata. The comparison explicitly reconstructs `min(65536, 131072 - prior_cohort_queries)` for each ordered world, then requires every other quality field to remain identical. The overall query count is 102,301. Transport JSON hashing and native typed canonical request hashing remain separate identity domains.

Runtime source and negative Q91 qualification are in [Runtime PR 399](https://github.com/TrillionniumFoundation/hepta-runtime/pull/399), head `0b9ade81fd65afca9cda83503460b29b8b574c98`. The exact CLI SHA is `23b973026b5890629f196f3c33b209b0c9546cbf195b78d9728860f8ec024a80`; the 30-source owner identity is `3e9105a2d6ecd7995c7d57dc8e8ed3da2912366b9a5360122b5e20842d2bfcee`. This is isolated artifact restoration. No live model pointer, trading policy or production controller is changed.

## Reproduce the archival checks

From this directory, run:

```bash
python3 verify_bundle.py
python3 reconstruct_artifacts.py /tmp/terminal61-reconstructed
```

The standard-library verifier reconstructs all **280 scientific originals / 19,814,442 bytes**, rebuilds all 14 direct proposals and both final gradient models from exact word patches, checks the five support contradictions and retained-dual bound, recomputes complete cohort means/counts, and checks the durable journal identity domains. The first full portable run passed **18,021 checks**. It performs no fitting, sampling, forward or remote artifact read.

`PACKAGING.json` and bounded semantic catalogs reconstruct every original byte, including gzip headers/deflate level, large nested JSON arrays and embedded transport archives. No stored Git blob exceeds 512,000 bytes. The raw stream inventory covers **1,014 files / 444,644,043 bytes**, rehashed before and after collection; those large streams stay at their pinned retained paths. The portable verifier checks their manifest against execution receipts rather than claiming to have downloaded or replayed them.

See `PROVENANCE_AND_LIMITS.md` for execution IDs, source-level limitations and preserved transport history. The early `compiler/RESULT.md` progress snapshot still says owner and gradient work are pending; that snapshot is preserved unchanged. The completed records and this top-level report provide the later status.

No positive one-time edit fee is included. Exact-zero roots prevent an unconditional claim that every root remains net noninferior after any positive fee. Additional cost is a declared value variable, not a learned cost-control input. No population generalization, external financial return, production adoption, or full-network global optimum is claimed.
