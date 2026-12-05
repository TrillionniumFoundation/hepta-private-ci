# Forced-prefix root-optimality successor

The previous independently checked certificate rules out all-state optimality at fixed encoder/Belief, but may involve counterfactual states. This successor asks a different question: can any admitted Q-only edit attain all 64 fixed-B optimal root values? It does not fit a candidate or access fresh64.

Before computation, fix this construction. For each TRAIN root, follow only interval-certified unique restricted-optimal actions. For each such continuation, include successors whose reference probability lower bound is strictly positive. Stop expanding at an ambiguous action state. A canonical path is the first discovered path under a queue and ascending next-state index; no path is selected for a favorable certificate. Record all branch probability bounds, actions, exact strict Bellman gaps, and ancestor chains. Terminal singleton states need no weight inequality or first-deviation gap.

Every root-optimal policy must follow every unique decision on this forced prefix. A different action at the first deviation loses at least its strict optimal-action lower gap, because the competing action's continuation can achieve no more than its optimal upper bound. The probability of reaching that first deviation along the canonical prefix is at least the product of its strictly positive branch lower probabilities.

Use all original action inequalities at these forced unique states. Run exactly one minimax LP with the previous proposal domain (displacement L∞16/L1 128, delta2^-20, HiGHS60s). Check the complete dual with exact Fraction arithmetic, then use action-only multipliers and the already proved native absolute coefficient box ±1e6 and F64 score error. No second fit, altered target or enlarged budget occurs in this successor. If that witness does not prove native impossibility, retain the inconclusive outcome; do not declare feasibility.

Only if it does prove impossibility, compute a conservative strictly positive uniform-root regret lower bound. For every supported state and every decision-capable ancestor on its canonical path, take probability_lower(path_prefix) times that ancestor's strict Bellman gap; take the minimum across all these entries and divide by64. A candidate violating a supported decision either deviates earlier on that path or at its endpoint, so the bound covers first deviations before witness support. Ambiguous states are not expanded. A zero gap or nonpositive prefix probability blocks this quantitative claim.

This concerns optimality relative to the restricted fixed-B action class and the supplied reference law. It does not establish anything about arbitrary hidden/Belief edits, production NDU, free terminal decisions or real market value. It does not compare actual new model quality. No candidate is constructed; optimizer1, native0, owner0, entropy0.

CPU90s/wall120s,1GiB,one core. Reuse the frozen original inputs and exact row/roundoff helpers, pin all source bytes, and report this as a producer successor requiring independent audit, not as an independent proof.

## Direct first scientific execution, v2

The original source-staging job remains historically unknown. It never contained scientific execution. The route record below binds that exact script. This execution uses atomic create-only source publication and a different, exclusively created scientific directory. The old and new paths cannot overlap. No original job is replayed, retired or reclassified, and no registry, policy or credential is changed. The scientific problem, source algorithm, dataset, one-solve limit and failure retention remain as above.

```json
{
  "old_job_id": "1a2436b6115-e37d-c17e",
  "old_request_digest": "7c996f6b9eae7889d8e7241b90d49ae72ea2807959bd673fd65cf426dcb23e0e",
  "old_archive_sha256": "73235da80c118089ab5b97717413926e4d19609d35c24af14fa344c918312d11",
  "old_staging_root": "/home/qian-qi/.local/state/wsp-train64-forced-root-20261204-v1",
  "new_science_root": "/home/qian-qi/.local/state/wsp-train64-forced-root-science-20261204-v2",
  "historical_launch_unknown_preserved": true,
  "scientific_execution_previously_dispatched": false,
  "old_staging_script_sha256": "1b1acccae20a9caa1a2fbe894a8b83d06a6b0851bbeb34af01ea23128c4fd6ba",
  "old_stage_code_fact": "Only exclusive old preparation directory creation, two whitelisted source files and an input manifest; no optimizer, model, child program or future dispatch."
}
```
