# Original forward feature cache

This module is a conditional numerical component for the separately owned checkpoint study. It does not load a checkpoint, select data, train, change parameters or grant source/owner authority.

The caller supplies the authenticated original ScaleNet and original decorated collect(net, sets, use_head), in its original eval/no-grad environment. The first collect uses the stock forward once for each original32-row chunk. A temporary feat tap copies its returned F32 tensor and returns that same tensor unchanged. Every complete feature and embedding return is emitted with a hash and remains in a caller-owned prefix if a later call fails. The original instance attribute state is restored in finally.

A second original collect supplies those exact feature words to the same original forward on the same32-row chunks. This adds readout calls and no encoder calls. Complete F32 words, including signed zero, must match both the per-chunk embeddings and the original collect concatenation. The complete copied feature cache is also checked word for word. The source never changes eval, no-grad or autocast settings.

Counters distinguish attempted and completed encoder/head/replay work and preserve partial prefixes. Observed body timing excludes initial imports and index validation/copies; the future outer driver must retain complete setup/whole-process cost. The synchronous sink is trusted and its acknowledgment alone is not durability evidence.

The six controls use the already public original class forward with manufactured feature tables and manufactured head weights. They include unequal35/175/175 held views without image replication and cover chunk32 and full-word equality, restored preexisting feat attributes, third-view head failure, signed-zero disagreement, nonoriginal chunk31, and a sink failure after a feature return. They execute CPU tensor operations but no original checkpoint or training. Actual source/data hashes, numerical profile, serialization and external owner qualification remain unfilled.

Each view retains its original index count. Held image, speech and text lists may differ in length; no rows are duplicated to manufacture equal-size views.
