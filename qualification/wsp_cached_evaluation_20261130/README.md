# Original metrics from a sealed feature cache

This helper evaluates one supplied model state with one call to the unchanged original collect and six functions. It supplies the bound F32 features to the unchanged forward in the original 32-row chunks. It retains every returned embedding chunk and all six original per-item rank arrays. The original mean_r10 remains unchanged; mean_mrr is separately derived from column 2 of the original direction summaries.

The three cache/index identities and complete cache receipt SHA are mandatory. Their authority, pairing semantics and current-trunk/profile/data binding remain the outer owner's responsibility. Reusing a cache after changing the trunk requires a new cache. The helper invokes no encoder on its owned path, performs no optimization or candidate selection, and preserves all 30 current model tensors and process state. A source-bound serialization-only sink is trusted ordinary Python, not a sandbox.

The manufactured controls exercise both 1:1 and 1:5 position labels. Five identical captions deliberately give the at/ta directions one positive among five tied scores, so they cannot be treated as the multi-positive it/ti task. Controls also cover incorrectly associated caches, an existing gradient slot, failure after the second complete direction, signed-zero/trunk mutation and a sink attempting a normal model call.

No private checkpoint, physical graph, dataset, actual GPU or new world is used. Control qualification is not model-quality or ROCm word-parity evidence. The exact source/profile/whole-child budget is frozen in PROTOCOL.json; actual validation is recorded by the dedicated CI and its retained receipts.
