# Original metric return retention

This helper preserves the original collect and rank return objects while synchronously handing exact copies of all three embeddings and every completed F64 rank output to the caller's sink. It does not select candidates, write files, admit a checkpoint, or authorize an experiment.

`retain_outputs(namespace, work, emit, budget)` yields a caller-visible audit, rejects a duplicate managed wrapper, and restores the exact original function objects in finally. Other reviewed wrappers can temporarily wrap and restore these functions; functools.wraps preserves their authenticated base via inspect.unwrap. A partial rank call remains opaque. A returned matrix, successful sink acknowledgment, and later budget failure are recorded separately.

`evaluate_full(net, namespace, sets, work, emit, budget)` calls the supplied original collect then six, using the original ordered32 chunks and the original NumPy or Torch index container. It counts actual encoder/head calls and rows, restores the feature method and module modes, and returns the original metrics, directions, and embeddings. The caller must already be in eval/no-grad mode and suspend full-BP training hooks during its snapshot callback.

The outer transaction authenticates all sources and arrays and checks/restores the complete30 model state. It must persist the raw failure prefix, account for setup and final serialization, and require both parents' complete DEV seals before any HELD evaluation. This helper does not implement that global gate.

Raw nonfinite arrays are emitted before their qualification failure so an honest failure prefix can be retained. Context completion and a sink acknowledgment are neither evaluator success nor durable owner evidence.

## Controls

Only three new manufactured controls run. One nests the exact final head evaluator from commit051043c6 and fails the third direction, proving retention of three embeddings and two rank arrays plus complete model/namespace restoration. The others check original return identity, unequal NumPy chunks, existing suspended hooks, lost sink acknowledgment, post-ack budget failure, nonfinite raw retention, and duplicate wrapping. The old five-test evaluator suite is imported only for its fixture and is not executed.

There is no original checkpoint, private data, provider operation, or production adoption. Original source arithmetic is delegated, not reimplemented.
