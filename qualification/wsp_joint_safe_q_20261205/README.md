# Joint linear and clipped-cost weight editing on the actual fit53 model

A **91-word edit to the three existing continuation heads** passes both complete TRAIN64 value checks: the linear objective and the separate clipped, cost-only NDU objective. The encoder, Belief head, physics tables, decoder, and every non-network field remain unchanged. The edit is relative to the actual trained checkpoint `608e4f54…cb937`, not the earlier `d64fe724…` research derivative.

This is a finite, disclosed training-domain result. It is not a market profit result, a generalization test, an all-real-cost theorem, or a global optimum over neural networks. No live model was adopted or changed.

## What is demonstrated

The earlier 79-word edit passed the linear guard but failed the clipped-cost guard. Here the action compiler requires each permitted action to preserve **both** objectives. The selected 91-word proposal then passes actual Rust model evaluation, independent exact arithmetic, and two complete isolated Runtime transactions covering the entire fixed cohort.

The same constraints also define two fixed first-order training comparisons. Their final candidates are retained and evaluated completely even though their margin checks fail. FISTA improves the average but fails preservation; Adam fails both average objectives and preservation. These are bounded, prespecified comparisons, not a claim that gradients cannot solve the task.

| Fixed candidate | Changed F64 words | Mean linear gain over trained | Mean clipped-cost NDU gain | Strictly negative linear states | Strictly negative NDU contexts | Complete preservation |
|---|---:|---:|---:|---:|---:|---|
| Joint constrained edit | 91 | `[0.0122203984136431, 0.0122203984155758]` | `[0.00888819348039935, 0.00888819348178648]` | 0 / 29,215 | 0 / 199,931 | Pass, with no unresolved states |
| Matched projected FISTA | 147 | `[0.0110413934550154, 0.0110413934569783]` | `[0.00775055074574257, 0.00775055074710286]` | 125 / 29,215 | 625 / 199,931 | Reject; also 28 / 61 unresolved |
| Matched projected Adam | 147 | `[-0.00722846874469433, -0.00722846874336725]` | `[-0.00940685037869812, -0.00940685037766554]` | 131 / 29,215 | 588 / 199,931 | Reject; also 10 / 29 unresolved |

Intervals are numerical enclosures under the fixed reference law, not confidence intervals over a population of schedules. Means give equal weight to the 64 roots. State counts give equal weight to enumerated states; they are not visitation probabilities. All original interval endpoints and every per-world record are retained.

The direct edit has 24 strictly improved roots and 40 exactly unchanged roots under each objective, with 1,311 changed actions. Its independent linear enclosure is slightly tighter: `[0.0122203984138782, 0.0122203984153407]`. No one-time edit cost is charged in this research comparison. Consequently the unchanged roots do not certify noninferiority after adding any positive per-root edit fee.

## Fixed identities and the environment contract

| Object | SHA256 |
|---|---|
| Actual trained model, 384,440 bytes | `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937` |
| Selected joint model, 384,430 bytes | `1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead` |
| Fixed environment reference, 435,016 bytes | `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7` |
| Final FISTA model, 384,448 bytes | `4584516e655303176879468087ac95fbbec44d55b75b7aa9d0531072494f9d22` |
| Final Adam model, 384,418 bytes | `26e2791f23b52f4fb781100a352af6886183c449df9f31b802889568379fc4a8` |

The reference uses the recovered historical physical transition tables and a **TRAIN-fitted decoder reference**, each row normalized exactly by the evaluator. It does not authenticate a population decoder or the market, and it does not claim bit-for-bit equivalence to the historical unnormalized training Oracle. Each policy retains its own unchanged checkpoint encoder; reference posteriors are used for evaluation and are not supplied to the policy network.

The linear objective is the fixed-deadline endpoint payoff minus future fees. The separate NDU profile evaluates realized endpoint atoms before clipping: for unit-scale terminal reward `r ∈ {-1, 0, 1}`, nonnegative cost context `C`, and future fees `F`, path utility is `max(-1, r-C-F)`. Fees and cumulative cost use the explicitly qualified Q32 contract. The profile does not implement every production NDU discount or utility option.

Every internally generated positive-support native State is seeded at cost zero, and every legal continuation closes the finite set of cost contexts. This produces 29,215 native States and 199,931 `(State, C)` contexts. The network does not observe the extra `C`, so its admissible action set must satisfy the NDU condition at **all covered costs for that State**. The result covers this exact finite closure, not arbitrary real-valued costs or new schedules.

## The compiler and why its safety condition is sufficient

For the fixed trained policy `π`, independently reconstruct its values and one-step advantages under each objective. Include the old action with advantage exactly zero. Include another action only when a conservative advantage lower bound is nonnegative. For NDU, intersect this set across the State's entire covered cost closure. Then intersect it with the linear safe-action set.

For every uncertified action, require the new score to be below the score of the old policy action. This permits the new argmax to choose any certified action; it does not force an unattainable optimal action table. Reverse induction on the finite acyclic graph proves nondegradation for both objectives. A separately selected root action with strictly positive lower advantage supplies a strict mean-gain guarantee.

Only the existing three affine Q rows can change: 48 weights and one bias per row, 147 allowed coordinates in total. The other **4,177 F64 network words** and all non-network fields are protected. Actual final changes number 91. The increment budgets are `||Δ||∞ ≤ 16` and `||Δ||1 ≤ 128`, including biases. Final acceptance uses exact dyadic arithmetic after F64 serialization, a logit margin `δ = 2^-20`, and a conservative per-Q rounding bound `2^-35`. The solver uses `2δ` internally; the final contract is never weakened.

The selected proposal has exact L1 increment

`110101985492055091871 / 9223372036854775808`

and exact L-infinity increment

`41067860932808295 / 72057594037927936`.

The LP minimizes L1 within its sufficient action constraints. Solver success plus exact primal feasibility does not itself certify the global minimum L1, and 91 changed words is not a proven minimum L0. A separate dual-bound follow-up, if completed, must state its own scope and evidence.

## The failed first target and the complete 25-target map

The original highest-ranked joint root target, State 3,164 in TRAIN world 7 with action 2, was numerically infeasible. That run is preserved unchanged. A separately sealed certificate construction produced 99 positive support rows: 98 preservation comparisons and one root-target comparison. Exact arithmetic gives the contradiction lower bound

`126186765243192093499627092694031064646995935422696009 / 98079714615416886934934209737619787751599303819750539264`

or approximately `0.0012865735360057535 > 0`.

The support uses no auxiliary L1 rows. It proves infeasibility for that fixed target and sufficient safety system within the stated L-infinity box; it does not prove that joint improvement is impossible. An independently written, no-producer-import check also verified all 99 rows and the exact bound.

A new prospective plan fixed all 25 eligible root targets, their exact ordering, one solve per remaining target, and selection only after the full table completed. Target 0 reused the existing exact certificate. The remaining 24 LPs produced:

- 20 proposals passing the original exact margin and budget checks;
- four numerically infeasible outcomes, explicitly **not** promoted to exact impossibility proofs;
- no native evaluation used to select among the proposals.

The predeclared first exact proposal is index 1: world 7, State 3,164, action 4. Only this model was sent to native qualification. All 20 parameter patches and exact model-reconstruction receipts are included; all 25 outcomes remain visible. The initial map execution refused its disk-headroom precondition before any LP; the unchanged scientific plan was resumed in a new isolated execution scope after space had recovered. The original failure, space observation, and amendment are retained.

The selected target is the same final target as the earlier linear-only 79-word edit, with the same coordinate and margin budgets. Adding the NDU safety conditions is therefore a useful constraint ablation at this target. The full historical selection procedure is still disclosed: the joint study first tried action 2 and then ran the sealed complete menu.

## Native evaluation and isolated transaction recovery

The selected model was evaluated once on the complete cohort through each qualified reader: 32 two-world linear calls plus 32 two-world NDU calls. An independent implementation reconstructed the fixed graphs, advantages, safe sets, value differences, NDU fee conversions and exact cost closure. All 471,205 counted checks passed. Model bytes, protected scores, input graphs, reference packet, source identities and reader binaries were pinned and checked again at completion.

The full Runtime owner has a total augmented-state cap of 131,072. The entire 199,931-context cohort cannot fit in one request. The prospective transaction plan therefore fixed two complete halves, ordinals `0..31` and `32..63`, containing 99,061 and 100,870 augmented states. Each half independently passed its strict mean gate. Both transactions published only isolated artifacts and verified a complete inverse restoring the original 419,464-byte overlay. There were two roundtrip tool calls, four RPCs including initialization, and no separate restore RPC.

**The original owner harness reported `ndu_owner_qualified=false`; that file is unchanged.** Its equality check incorrectly expected the per-world resource-cap metadata from two-world reader batches to equal that of a 32-world owner batch. The production source computes the actual cap as `min(65536, 131072 - previously_consumed_augmented_states)`. This accounts for exactly 21 differing metadata fields.

A separately sealed, zero-RPC readback verified that formula for both old and new batch orderings, then required every remaining quality field to match exactly. It also read the actual intent and completion journals, their SHA256 identities, source/candidate/inverse artifacts, model words and complete source manifests. All 3,925 checks passed. The qualified result is this explicit successor evidence, not a rewritten original harness result. It does not claim live pointer rollback, interruption compensation beyond the tested operations, or production adoption.

## Matched gradient comparison and measured cost

The two gradient candidates use the exact same 31,797 action halfspaces, 38,212 fixed comparisons, root target, initial trained Q weights, coordinate mapping and increment budgets. Neither method reads the LP candidate, solution or duals. The objective is mean squared positive constraint violation; the LP instead seeks feasible minimum-L1 edits. These are information- and feasibility-matched comparisons with different secondary objectives, not identical optimization objectives.

Projected FISTA and projected Adam use fixed algorithms, constants, a maximum of 50,000 steps per method, and a predeclared training-only stopping test every 250 steps. Both actually reached 50,000 steps. No hyperparameter or checkpoint was chosen from subsequent quality. Their serialized exact margin checks fail on 88 and 87 rows, respectively, while both parameter budgets pass. Their final models were nevertheless evaluated on every TRAIN world through both readers, preserving the actual negative results shown above. Both miss the prescribed positive root target, whose gain remains exactly zero.

| Phase | Observed wall time |
|---|---:|
| Original joint mask/constraint construction | 36.195 s |
| Original failed target LP | 1.749 s |
| Separate exact-certificate construction, including its one numerical proposal | 4.788 s total |
| Complete 24-new-LP target map | 51.634 s total; 40.107 s in solves |
| Selected target's LP within that complete map | 1.859 s |
| Selected model dual-native and independent verification | 39.081 s |
| Two actual full-owner transactions | 15.016 s |
| Source-derived owner readback | 0.597 s |
| Matched gradient construction | 3.013 s, reusing the already built mathematical input |
| FISTA / Adam training | 91.589 s / 94.206 s |
| Both gradient runs plus construction and exact verification | 206.243 s |
| Both gradient dual-native comparisons | 74.109 s |

These are single measurements on the identified machines and bounded processes. The full cost of constructing and checking the mathematical problem matters; quoting only the selected 1.859-second LP would omit the target map, proof and verification costs. The results do not establish a universal speed ratio, and more training or different first-order methods could behave differently. No such tuning was performed here. The final hinge-loss upper bounds and all 201 stored training diagnostics per method are retained.

## Reproducing the archive checks

Run these commands from this directory using Python 3:

```sh
python3 -B reconstruct_artifacts.py
python3 -B verify_bundle.py
```

The first command reconstructs every retained original byte and checks its size and SHA256. To materialize originals, pass a new destination directory to `reconstruct_artifacts.py`. The second verifies all 20 map models and both gradient models from exact F64 patches, the original-target contradiction, complete per-world aggregate arithmetic, and the owner journal/cap relationships. Neither command fits a model, invokes Runtime, or draws a schedule.

Every Git blob is at most 512,000 bytes. Large records are grouped by semantic rows, worlds or complete embedded model fields. Transport archives are rebuilt from their named member files and exact headers; reconstruction checks the original compressed SHA256 and fails if a local compression implementation differs. No blob allowlist or scientific gate was relaxed.

Three frozen compiler/source-diff records use a short NDU local identifier that the repository spelling dictionary flags. Their exact original bytes are retained as gzip components. Explicitly marked, never-executed reading copies expand only that identifier; the reconstruction check verifies both the originals and this mechanical view transformation. The original spelling-check failure is retained. Neither the scientific source hashes nor the repository ignore configuration changes.

Full per-state traces, matrices, solver records and candidate files remain at the original isolated ROG locations. The two complete raw manifests bind 506 files / 208,781,739 bytes and 566 files / 272,158,960 bytes. The portable verifier does not pretend to replay those full raw graphs or native execution. Source code, frozen plans, exact patches, complete compact outcomes, durable execution receipts and hashes provide the reviewable record here.

## Related evidence

- [Linear-only 79-word edit, complete head ablations and earlier gradient controls — PR 8030](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8030).
- [Native fixed-reference cost-only NDU core, owner and the rejected 79-word NDU result — Runtime PR 395](https://github.com/TrillionniumFoundation/hepta-runtime/pull/395).
- `compiler/THEOREM.md`, `fixed_target_certificate/THEOREM.md`, `target_map/PLAN.md`, `native/PLAN.md`, `owner_readback/PLAN.md`, and `gradient/PLAN.md` retain the exact scientific scope and chronology.

The independently designed new blind evaluation is intentionally outside this compilation and training package. No result from that evaluation was used to choose these models, targets, steps or budgets.
