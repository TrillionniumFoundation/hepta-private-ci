# Prospective retained-dual audit of the 91-word joint edit

## Fixed purpose

Compute one exact weak-duality lower bound for the already selected, already qualified candidate `1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead`. The target remains index 1, TRAIN ordinal 7, global State 3164, action 4. No new optimization, fitting, forward call, entropy draw, target choice, parameter change, or blind-result access is allowed.

This is a post hoc numerical certificate of a fixed sufficient affine constraint class, not a new blind experiment or a proof of maximum NDU/model value.

## Immutable sources and inputs

Use the original selected solve, not a rerun:

- `/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2/output/01.SOLVER.json`, 1,419,402 bytes, SHA256 `a7b03e67dac7d2fa6fccc53b369f22104e3606366d715c339d38f2b5085c5411`.
- The selected `01.TARGET.json`, SHA256 `359566f4bab7e975c0e4687c9ae95a587659bde61f5c711c092db5c685ea5861`, original target-map PLAN/result/seal, and unchanged candidate JSON.
- Original common matrix NPZ `1a9ec4d9a680923d6c7c7298753a93ab7c3f8080bd4e3ff0a714fc5c9b6bafc2`, original description records, hidden F64 stream, safe masks, original trained model `608e4f54…cb937`, and the already qualified original TRAIN64 feature extraction and its request/response bytes.
- All exact identities come from the preserved original manifests. The execution PLAN will enumerate every read file before this audit executes. Input and source bytes are checked again at completion.

The original `map_once.py` saved `plain(dict(solution))`, which includes the solver's inequality marginal record when supplied by SciPy. The audit must actually verify that `ineqlin.marginals` exists, is finite and has exactly 32,092 entries. If it does not, report certificate unavailable without solving or constructing a replacement dual.

## One fixed computation

1. Read the full pinned inputs. Independently parse the NPZ arrays using standard-library ZIP/NPY decoding; do not import the producer, NumPy, SciPy, or any optimizer. Verify the original matrix shape 32,094 by 294, `c=(0,1)`, increment and auxiliary bounds, and all 295 auxiliary rows.
2. Rebuild the selected matrix order: 31,795 common preservation comparisons, the selected two target comparisons, and 295 auxiliary rows, for 32,092 inequalities. Check every actual F64 coefficient against the native hidden words, including the bias coordinate and head ordering. Rebuild every original `δ` RHS exactly; separately verify that the retained numerical RHS matches the conservatively rounded internal `2δ` system. Do not transfer the internal RHS into the certificate.
3. Recheck the 38,212 fixed terminal comparisons, original legal actions, actual baseline argmax, state ordering, frozen hidden words and mask membership. This validates the defined parameter polytope and its input identity; no new state graph or advantage fit is performed.
4. Decode all retained F64 marginals exactly. Set `y_i=min(marginal_i,0)` once, with no scaling, resampling, subset search, refinement, or additional solve. Save the exact full F64 dual-word stream and report positive-to-zero clamps and nonzero support.
5. Accumulate `Aᵀy` and `yᵀbδ` exactly and apply the single lower-bound formula in THEOREM.md. Report all terms, raw bound, nonnegative bound, upper bound, and absolute/relative gaps. No alternative dual selection is permitted after seeing the result.
6. Independently reconstruct the fixed serialized candidate from the trained model and retained parameter words. Verify all 31,797 original-margin action inequalities, the constant comparisons, all 4,177 protected network words, all non-network fields, and exact L1/L-infinity budgets. Require its L1 upper bound to match the pre-existing exact value. A lower bound greater than this upper bound is an audit failure, not a rounding adjustment.
7. Preserve a portable support certificate with raw hidden/terminal words, complete row indices, exact multipliers, exact RHS and all 294 residual coordinates, plus full-row/dual identities. A separate standard-library verifier will recompute the support bound without importing this producer or touching models.

## Resource and refusal rules

Execute once on the existing ROG CPU next to the retained files, in a new isolated directory. Set one CPU, low priority, address-space cap 1 GiB, scientific CPU soft limit 120 seconds plus 15 seconds for cleanup, wall deadline 180 seconds, and external timeout 210 seconds. Require 128 MiB free space before creating output, cap evidence at 64 MiB and reserve 8 MiB for the final result. These are bounded read-only algebra operations; no GPU allocation or unknown provider request is repeated.

Keep source, input, resource, schema, arithmetic and missing-marginal failures explicit. Do not rerun the LP, weaken the parameter/margin domain, silently omit rows, select another map candidate, or read any new blind quality to rescue a weak result. Any post-audit portability checker correction must preserve its original failure and cannot change the scientific candidate or dual proposal rule.
