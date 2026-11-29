# Independent exact verification of the five fixed R2 Belief candidates

The actual [R2 record](../wsp_renewal_actual_results_20261129/R2_GEOMETRY.json) reports five positive Belief rank-one edits. Each changed exactly one originally occupied action to a terminal choice. Its original performance-difference check used F64 tolerance, so this separate verification binds the already sealed arrays to an exact stored-DAG identity.

No candidate is proposed, modified or reselected. The protocol fixes the original complete NPZ digest, original result digest, five head digests and five selected world/node/action records. The old source loader authenticates each original model, graph and hidden slice.

For each world, original and candidate actions are recomputed from the actual saved F64 head arrays using the original ordered kernel. Exact old-policy values and exact old/new occupancies are recomputed independently. The checker requires all old-positive-occupancy actions to remain unchanged except the fixed terminal intervention. New occupancy may not exceed old occupancy anywhere, and occupancy at the intervention must remain identical. A second full exact-DAG checker must then agree with delta = old occupancy * terminal advantage. Nonselected worlds must have zero exact change.

Unreachable-state action changes are deliberately allowed: replacing an old-reached continuation with a terminal action cannot create new reachable nodes. This certificate is weaker than all-node action improvement, but sufficient for this fixed absorption mechanism. The synthetic controls include harmful unreachable changes, a newly opened continuation, multiple reached changes, fees and dyadic branch weights whose exact sum is not one.

All weights stay as stored; no normalization is introduced. Exact algebra applies to a nonnegative weighted DAG. Original F64 means/worst values must reproduce the sealed R2 values exactly and separately pass the original gate. A mismatch is retained as a verification failure; neither the original result nor candidate is rewritten.

## Private execution

Reuse the completed R2 current-runtime Python/NumPy environment with one BLAS thread; the independent public synthetic CI uses Python 3.11 and NumPy 2.3.5. Sibling `wsp_renewal_exact_certificate_20261129` is required. The five original loader files are those pinned in the protocol.

```text
python -B verify_fixed_b.py --inputs PRIVATE_INPUT_ROOT --pinned PINNED_OLD_SOURCE --original-protocol ORIGINAL_PROTOCOL --r2-result ORIGINAL_R2_RESULT --r2-heads ORIGINAL_R2_HEADS --output NEW_OWNED_OUTPUT
```

The output is create-only and records partial cost on failure. Successful verification requires 320 new head/DP evaluations, 480 exact DPs and 480 exact occupancy passes, all explicitly charged. It creates no new model weights, optimizer steps, worlds or adoption decision. Public CI runs only independent synthetic checks; raw scores/actions and detailed certificates remain private.

This work supplements, rather than replaces, the frozen F64 R2 result. It does not turn historical GEN into fresh confirmation or certify financial First-Passage/Reset, Call/Put, or global NDU behavior.
