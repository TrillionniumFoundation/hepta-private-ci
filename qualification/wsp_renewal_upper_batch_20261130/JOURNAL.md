# Durable CURRENT for the fixed paired evaluator

This is the concrete file sink for the previously reviewed synchronous callback, with manufactured file/process qualification only. It reads no actual checkpoint and draws no scientific entropy. It does not grant source, model, numerical, freshness or adoption authority.

A world starts from an owned empty CURRENT_WORLD.bin. The original public schedule is saved before graph construction. The runner must register and checkpoint each returned graph, feature matrix and hidden matrix before the next calculation. The paired sink then preserves each returned head score, policy array, report and exact certificate. An append frame has a fixed type/length and SHA256 over its header and payload. Content-addressed binary blobs avoid rewriting identical arrays. F64 scalars preserve their exact words, including signed zero and returned nonfinite diagnostics; arrays preserve dtype, shape and bytes. There is no pickle decoding.

Each complete checkpoint is followed by an actual CURRENT fsync. The callback cannot return success sooner. A hard exit can leave a partial final frame or complete blobs without a checkpoint; recovery explicitly identifies that tail and returns only the last complete checkpoint. Neither recovered prefix nor a complete checkpoint licenses resuming or replacing a failed world. Files with invalid or uncommitted tails cannot become successful group members. A failed write/fsync marks the writer unusable, and an acknowledgement failure is not retried or overwritten as a later scientific failure.

The fixed32MiB limit is checked before every append. A cap or budget refusal keeps the prior file prefix. This does not promise to retain bytes that computation or a failed write never returned. Registering immutable construction objects is a trusted source/caller contract; this is not a hostile-Python sandbox. Actual module, head, input and final readback authentication still belongs to the outer study.

All hash bytes, write/fsync attempts and completions, appended bytes, read frames and checkpoint counts are exposed. The stored checkpoint snapshot necessarily precedes its own fsync/return; live final counters and whole-process CPU/wall must be saved outside it. The sink performs no extra graph/hidden/head/DP, but retention has real CPU and I/O cost.

Five new controls exercise the actual journal against the original pinned evaluator on manufactured inputs: complete arrays; third-arm failure with an incomplete tail; a real owned child exiting without Python cleanup; fsync completion followed by lost acknowledgement; and exact words/cap/budget refusal. They do not rerun the old paired six or callback four suites.

The remaining executable integration is the atomic complete-world group writer, run_batch over the exact512 sealed schedules, original graph/feature construction and four formal owner jobs. This journal alone cannot start that trial.
