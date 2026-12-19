# Next execution contract: memory-consistent generator with conditional law floors

This is a separately named experimental protocol. The historical strict-all-B gate and every prior HOLD remain unchanged. The current validation package 4b58ec75939d2df87821fece6f5b92214effabb5 must complete normally before the new training request is dispatched.

## Fixed scientific state and one candidate

The incumbent is actual Q3 functional identity 6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664, complete checkpoint 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2 and text-initial-memory-v1. The comparison baseline is its current train interval 8fcc8747fb770b9c3d81c0d84b9bff93a71ce841, not historical ef11.

Exactly one actual call is planned: propose(model, training_packets, factorized=False, check=shared_check, generator_only=True, text_route="text-initial-memory-v1"), using the reviewed new M fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c. Preserve the existing 14-block step scale (1/8)/max(1,gradient_norm), box [-4,4], and fixed 115 policy words.

The existing train-only text repair remains one 24-root-view Hildreth V2 pass, at most 64 sweeps, gamma 1/256, generation margin 1/128, R8 relative to the post-soft proposal, and 4 CPU/8 wall seconds inside the same main deadline. R8 is not a total distance from the incumbent. Preserve every finite fallback and its real cost; no second candidate or learning-rate search follows a rejection. There is no 920-policy rerun or initializer.

## New gate, and the old gate reported separately

Old strict B means every one of four uniform canonical qualities increases strictly. Its text reference is exactly one and quality is at most one; this old predicate cannot pass at this incumbent. It is not a >= predicate with one strict component.

Before candidate generation, freeze 32 exact rational floors:
kappa[i,m] = sum_l n0[i,l] q0[i,l,m] / 1024.
The eight contexts and four modalities are the original training rows. The probabilities are the incumbent's actual behaviour/chance law conditional on each context. They are not uniform over 73 paths, an entropic tilt, a pooled cross-context average, or development-selected thresholds.

The new acceptance is the original strict CE comparison L_new-U_incumbent > 2^-32 AND all 32 candidate conditional actual-law means >= their frozen floors, together with unchanged finite/source/input/policy-byte guards. Compute the new means under the candidate's own complete count law. Equal quality is permitted; strict CE supplies the improvement.

The data file binds all 32 floors to received Q3 tree bytes. All eight text floors equal 1. This enforces perfect text quality on positive-probability support if a proposal passes, but does not assert feasibility or improvement on zero-probability/canonical paths. Save uniform means and policy-weighted means separately.

Always report legacy_B_pass, legacy_CE_and_B_pass, new_law_floor_pass and new_protocol_commit as different fields. A new-protocol COMMIT is never described as passing the original strict B. On HOLD retain the full original accepted weights/source/route tuple.

## Fresh work and observation order

1. Load the complete incumbent without RNG. Reconstruct eight actual training trees through the memory route and original codecs; compare their saved head/state/raw/count/quality commitments and strict interval with the current Q3 reference. Keep the source-identity mapping explicit: inference definitions are unchanged by the new training-only model delta, but the full module source hash changes.
2. Produce the single train-only proposal. Reconstruct all eight candidate training trees, all 73 paths and all 76 payloads each; compute the real finite CE and all 32 floor residuals. No old-generator cached endpoints replace this new tree.
3. Save one decision and full incumbent/proposal/retained checkpoints. Freeze the 460 policy bytes throughout. Generator changes can still change h, policy probabilities and integer counts; those are recomputed.
4. After the decision, materialize model-facing development inputs/targets and reconstruct the retained model's eight development trees. Compare with the already received Q3 retained-development reference c458aa932596de662a146acc0a2205b3bbe15f6a. Admission may hash bank originals for integrity, but no development value enters loss, repair, candidate choice or floor construction.

The schedule is 24 fresh byte trees / 1,824 real head-and-codec emissions, one 608-head surrogate cohort, and at most 48 repair heads: at most 2,480 heads in total. Canonical tree policies are 216 and surrogate policies 72. Save attempted/completed counters and failures; no new performance or feasibility assertion is made.

## Resources and artifacts

Use the established desktop 600 wall seconds / 1 GiB / CPUQuota100 / nice+15 envelope, child absolute offset576 and CPU480/481 seconds. The repair subwindow shares that clock. Preserve 96 MiB complete output and 4 MiB per file, with bounded cleanup.

For the forthcoming exact cap table, 24 bundles at the original 2,490,368-byte cap total 59,768,832 bytes. Three full checkpoints total 9,925,476. Reserving 16 MiB for metadata/source/log records gives 86,471,524 before the original 524,288-byte parent reserve, within 96 MiB. This is an allocation for implementation, not a finished namespace or an RSS guarantee.

Save every fresh payload, all complete trees, the proposal and repair records, 32 floor residuals, old/new gates, both quality measures, development observations and logs. No failed candidate artifact is discarded. Source/worker/parent/cap/PROCESS must be fully frozen and reviewed before execution.

## Fixed inputs and exact scope

INPUT_DESIGN names the full checkpoint/layout, Q3 functional/native/outer records, current eight train and eight development tree/interval/content originals, immutable bank manifest, original nine producer/runtime records, fixed interpreter/lock, new M and unchanged tree/codec/interval sources. The normal validation terminal/result and its received originals remain future-null until actual evidence exists.

The empirical feasible set is {models: E_pi[q_m|context i] >= kappa[i,m] for all 32 rows}. The incumbent belongs to it by construction. A strict CE improvement inside this set preserves those declared finite conditional means. This does not prove that any strictly improving step exists, or that the continuous training surrogate optimizes the serialized CE.

The rows agree with the signed-promise expression (sum n*q-1024*kappa)/8192 in 207d4df036ed1f119b5d8920f4e9edd77f19e043. Direct finite-tree checks need no new Bellman or critic implementation. Shared neural representability and natural-population guarantees remain unproved.

This is partial-caption restoration with all four inputs present. Existing repeatedly observed development examples are audit data, not a new confirmatory test. No threshold, seed, step or algorithm is chosen from their improvements or failures.
