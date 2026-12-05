# Terminal-preserving direct Q edit: retained compiler and native result

## Fixed scope

This is a direct affine-head compilation on the true trained608e checkpoint, with the encoder, Belief, physical parameters, reference packet and all original TRAIN64 schedules fixed. Only 147 Q coordinates were allowed; the chosen model changes 61 F64 words and protects the other 4,177 words. The fixed hybrid reference uses the recovered physical row-normalized law and TRAIN-fitted decoder. This is neither market validation nor a fresh generalization result.

## Complete predeclared menu

All 25 original targets were retained. Six READ targets were structurally excluded by the terminal-preserving family. Each of the remaining 19 targets received exactly one primary LP. Five numerical infeasibility results received one predeclared certificate construction each; all five produced positive exact original-margin box contradictions. The 14 serialized exact proposals were not tested as a quality-selection menu. After the complete table, the fixed first-passing rule chose index 2: ordinal 43, global State 19506, SUBMIT1.

| Index | TRAIN ordinal | Action | Result | Primary solve seconds | Certificate seconds |
|---:|---:|---:|---|---:|---:|
| 0 | 7 | 2 | EXCLUDED_NON_SUBMIT_TARGET | — | — |
| 1 | 7 | 4 | EXACT_FIXED_TARGET_INFEASIBLE | 1.939045622 | 3.418054146 |
| 2 | 43 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.942826243 | — |
| 3 | 14 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 2.070520310 | — |
| 4 | 58 | 2 | EXCLUDED_NON_SUBMIT_TARGET | — | — |
| 5 | 26 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.810115767 | — |
| 6 | 56 | 2 | EXCLUDED_NON_SUBMIT_TARGET | — | — |
| 7 | 46 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 2.109727384 | — |
| 8 | 44 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.934372952 | — |
| 9 | 50 | 4 | EXACT_PROPOSAL_REQUIRES_NATIVE | 2.838485086 | — |
| 10 | 3 | 4 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.945793753 | — |
| 11 | 57 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.718735856 | — |
| 12 | 19 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.804960390 | — |
| 13 | 35 | 5 | EXACT_FIXED_TARGET_INFEASIBLE | 1.907556800 | 3.469107974 |
| 14 | 10 | 5 | EXACT_FIXED_TARGET_INFEASIBLE | 2.016276571 | 3.753934019 |
| 15 | 16 | 2 | EXCLUDED_NON_SUBMIT_TARGET | — | — |
| 16 | 51 | 4 | EXACT_FIXED_TARGET_INFEASIBLE | 1.981931956 | 3.342954860 |
| 17 | 22 | 2 | EXCLUDED_NON_SUBMIT_TARGET | — | — |
| 18 | 34 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.697157526 | — |
| 19 | 24 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.893834694 | — |
| 20 | 5 | 5 | EXACT_FIXED_TARGET_INFEASIBLE | 2.749911039 | 3.505088610 |
| 21 | 53 | 4 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.840800266 | — |
| 22 | 25 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 2.043214714 | — |
| 23 | 4 | 5 | EXACT_PROPOSAL_REQUIRES_NATIVE | 1.966076070 | — |
| 24 | 24 | 2 | EXCLUDED_NON_SUBMIT_TARGET | — | — |

The entire menu took 69.873260599 seconds wall / 68.849925234 seconds CPU, including 5.114563710 seconds construction. The selected target alone took 1.942826243 seconds in its primary solve; that smaller figure is not the whole discovery cost. The independent native qualification took 30.644439814 seconds wall, 25.961885493 parent CPU plus 2.731308000 child CPU seconds. These single observed runs do not establish a universal speedup.

## Exact candidate and parameter domain

- Candidate SHA256: `b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921`.
- Exact L1 displacement: `4740044764078019705/4611686018427387904` (1.02783336617839).
- Exact maximum coordinate displacement: `4504305202982899/72057594037927936` (0.0625097918286313).
- Original margin `2^-20`, per-Q roundoff allowance `2^-35`, L1 budget 128 and L-infinity budget 16 remain unchanged.
- All 34,878 variable comparisons and 38,214 fixed terminal comparisons were checked after F64 serialization and against actual native scores.
- `02.EXACT_WORD_PATCH.json` reconstructs the full candidate bytes from the pinned original JSON; it is not a model approximation.

## Native result

Exactly 32 linear reader calls and 32 all-cost NDU reader calls evaluated all 64 original TRAIN schedules. The complete 29,215 native States were retained. The all-cost proof enumerated 70,251 comparison knots and 102,301 required value queries from both fixed policies; the earlier 199,931 all-legal finite closure was used only to reconstruct the original C0 action mask. The candidate changes 438 actions, all permitted immediate submissions. Both objectives have 10 strictly improved roots and 54 exactly unchanged roots.

| Quantity | Result |
|---|---|
| Linear native mean gain | [0.0059639300145527046, 0.0059639300150662539] |
| Linear independent mean gain | [0.0059639300145534905, 0.0059639300150654672] |
| NDU C0 exact mean gain, displayed | [0.0039018128941836964, 0.0039018128946724973] |
| Linear negative / unresolved States | 0 / 0 |
| All-cost negative / unresolved comparison knots | 0 / 0 |
| Native margin / roundoff / T-membership failures | 0 / 0 / 0 |
| Main exact/native checks | 778108 |
| Actual Runtime owner transaction | Pending separate qualified full-CLI run |

The complete zero-cost mean is strictly positive, and every native State is nondecreasing for every nonnegative additional cost under the declared all-cost profile. Strict improvement at every cost is impossible once both policies saturate. No positive edit fee is included. Nothing here implies population performance, full-network optimality, minimum number of changed words, or production adoption. The five contradictions apply only to their individual fixed targets and the declared sufficient terminal-safe halfspace systems. Their independent algebra audit is separate from the producer checks.

## Why the restriction is sufficient

An immediate SUBMIT has zero future fee and an affine expected clipped payoff on additional cost C in [0,2]. The old policy has a convex mixture of clipped affine path payoffs. Their difference is concave, is nonnegative at C=0 by the fixed action mask, and equals zero at C=2. It therefore remains nonnegative throughout [0,2]; for C>=2 both are saturated. An unchanged action propagates nonnegative successor differences through the strict tick DAG. The linear F64-fee gate remains separate from the Q32 NDU gate.

## Comparison and provenance boundaries

A new matched-constraint gradient plan is frozen independently of its outputs: both FISTA and Adam use the same 34,878 rows, zero displacement from trained608e, 147 coordinates and budgets, and the retained fixed hyperparameters / maximum 50,000 steps / every-250-step training-only stop rule. Its computation has not been counted as completed in this report. The previous finite-cost joint gradient results used a different 31,797-row system and are not relabeled as this comparison.

Compiler plan: `bd3c57c33d6d48ec4cca883f0a79d76e5aa64385520ae1ae8e6e87a5853f737e`; compiler result: `38f5f91a7d423926d10ffd33fab87bccd5931985c4e9bf4b660b3fc4d5a3c0c7`. Native plan: `35c13567c3dba8b8c8dcaa5276265459f63cb0cbedfc72d33ae8d01b2c70cbcb`; complete native result: `710406f1157d6e47eca16046841be15e64a32e1e66bb7cad270e1332a2829d15`. Actual native H job: `1a24482f12c-e37d-d85d`, succeeded, exit 0, complete and durable. One transient SSH readback failure was preserved; only the same retained bytes were resumed, with no repeated model calls.
