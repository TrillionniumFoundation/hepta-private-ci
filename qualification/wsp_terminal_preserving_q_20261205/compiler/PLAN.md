# Prospective TRAIN-only terminal-preserving compiler

Status: design for source review; no compiler solve or model call has been dispatched under this plan.

## Objective and fixed inputs

Find a direct 147-coordinate Q edit that improves the same original TRAIN64 roots while preserving both linear value and cost-only NDU for every extra cost. Baseline remains the true trained model `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`; reference remains `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`. No new schedules, labels, entropy, encoder fitting, Belief changes or gradient training are allowed. The completed blind datasets are not read.

Use the retained original 32 feature requests/responses, all 29,215 actual hidden/score/state records, and the already qualified primary original-policy action masks. The existing C0 NDU advantages were computed on a domain closed under every legal branch; each (s,0) is included. Reusing those exact Fraction bounds requires preserving their source and full original input identity. They are not freshly chosen estimates. The original linear advantages use their separate F64 fee convention.

Input roots:

- `/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/`
- `/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1/`
- `/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2/PLAN.json`

The prior target-map PLAN SHA is `e3f532f1865e85d4a04d3c486cad0a577fee92b5e2b4f0df62847b5f157837c6`. Copy all its 25 `fixed_targets` without changing order. There are six action-2 targets, five action-4 and fourteen action-5 targets. The six action-2 rows receive `EXCLUDED_NON_SUBMIT_TARGET` records, not silent omission. The nineteen SUBMIT entries are the entire new numerical menu.

## Safe-action construction

For each State validate original native legality, score words, tie order, hidden words and exact mask provenance. Always retain the old action by identity. A new action is admissible only when it is a legal immediate SUBMIT4/5, its stored exact C0 NDU one-step lower bound is nonnegative, and its separate stored linear lower bound is nonnegative. Use THEOREM.md to lift the NDU condition to all costs. Do not reuse the old finite-cost mask as if it were an all-cost certificate.

Record all legal actions, both lower/upper bands and every exclusion reason. In particular, label continuation and STOP exclusions structurally even if their old finite-closure advantages were positive. The baseline action is never excluded merely because an independently subtracted interval around identical policies crosses zero.

Retain the actual Q32 nearest-even fee codec, nonnegative fees, strict tick DAG, C-independent policy/law, and zero future fee of immediate SUBMIT as theorem premises. Keep the extra cost coordinate distinct from the learned State.charges feature.

## Complete fixed numerical menu

Only 147 original Q words may change; all 4,177 protected network words and every non-network field remain fixed. Budgets are displacement L-infinity 16 and L1 128, including all three biases. Use final delta `2^-20`, internal `2^-19`, and per-Q epsilon `2^-35`. Keep immutable score ties in the native action order.

Build one common preservation matrix by requiring every action outside the new T(s) below the old action. Serialize and hash its full coefficients, exact comparison descriptions and conservatively rounded internal RHS before the first solve. At each of the nineteen fixed SUBMIT targets, append the target-versus-all-opponents conditions and perform exactly one `highs-ds` minimum-L1 solve. Retain the unchanged previous settings: presolve enabled, one thread, no parallel solve, primal and dual feasibility tolerances 1e-9, 60-second limit per target. Preserve the complete solver outputs and all proposed candidate words.

Reload every candidate's F64 words and check the original final-margin system in exact integer/Fraction arithmetic, including budgets, all constant comparisons and protected words. Numerical infeasibility alone is not a proof. Numerical success followed by failed serialization/margin checks remains a failed proposal, without a second solve or a smaller margin.

Complete all 25 status rows before selecting anything. Select the first exact-qualified target in the unmodified prior order, or select none. The old joint91 solution, its dual and its support are not an initialization or a restriction on the new solution. No target is promoted because of native quality.

## Negative certificates

For each numerical infeasibility, after the complete primary menu, run at most one separately recorded fixed certificate LP using the same original-delta system and displacement/auxiliary box. Its multiplier is a proposal only; exact shifted-box residual correction must be positive before reporting an impossibility certificate. Preserve failed or nonpositive certificate results. No certificate computation changes the target, action mask, parameters or original proposal.

If no exact candidate qualifies, report the complete table and the exact coverage of the negative certificates. Only if every eligible system has a rigorous contradiction can the entire declared target menu be called certified infeasible. Otherwise report unresolved numerical cases. The six excluded continuation targets are outside this prespecified family, not claims about arbitrary all-cost edits.

## Resource contract

The complete compiler uses one existing ROG CPU, low priority and a 2 GiB memory cap. At most 19 proposal solves plus 19 certificate solves, each with its own 60-second limit; overall scientific CPU soft limit 2,400 seconds plus 30 seconds cleanup, wall deadline 2,700 seconds, external timeout 2,760 seconds. These are caps, not a request to consume them. Require 256 MiB free space; cap evidence at 128 MiB with 16 MiB reserved for final summaries. Raw matrices and traces remain next to the retained source files. Do not change the resource gates after a failure.

## Native qualification after selection

Only the one selected candidate may receive a separately sealed full64 native comparison. Use all 32 fixed schedule pairs for the established linear reader and the qualified all-cost NDU reader. Preserve zero-gain pairs and all negative/unresolved rows. Rebuild the complete original T(s) mask from the pinned source inputs, check each actual new argmax, every protected word, and the candidate's complete input/output identity. Use exact independent linear DP and the independent all-cost breakpoint checker against the returned native graph. Neither mean improvement nor a C0-only pass substitutes for all-state/all-cost preservation.

The current qualified all-cost binary is `/home/qian-qi/work/wsp-fit53-reference-all-cost-20261205-v2/execution-v2/qualified/fit53-fixed-reference-all-cost-reader`, 1,128,792 bytes, SHA `538e8e0c0bfdc49dc43c18a390a3b7b478616006d2baf3248725843c718297ea`, implementation `ac06fce76ce312dbd470ad5b27c85018862479819ad975f55251794ba5b489fa`, profile `hepta.joint-renewal.fit53-fixed-reference-all-cost-ndu-guard.v1`. Its exact final request/source pins must be copied into the later native PLAN. Do not mutate its caps or reuse a previous candidate's native receipt.

If native qualification fails, retain the failure and do not test the next proposal. Artifact/guard/inverse qualification is a subsequent isolated transaction under the actual supported owner profile. A research reader does not itself establish owner support, live rollback or production adoption. This plan includes no live adoption and no positive editing-cost assumption.
