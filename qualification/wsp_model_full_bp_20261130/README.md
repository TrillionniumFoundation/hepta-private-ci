# Controlled full-parameter baseline

This draft supplies `run_trial(net, namespace, train_sets, seed, *, work, prefix, emit_snapshot, budget)`. It runs the injected original cached and objective functions. It does not load private checkpoints, construct a financial bank, select on DEV, or authorize an actual study.

Each fixed seed 0, 1 or 2 gets 128 updates. A local CPU generator produces one permutation of the 2048 paired indices per epoch. Batches have 24 rows and the eight-row epoch tail remains, so one trial uses 3056 paired rows. Original NumPy int64 indices remain NumPy batches; Torch int64 indices remain Torch batches.

All 17 Parameters are trained with the frozen AdamW settings and clipping in the protocol. The 13 buffers, including center, remain fixed. The exact original cached function first evaluates no-grad microbatches of eight, differentiates the original contrastive objective on detached embeddings, then recomputes and backpropagates the original network. Its expressions are not rewritten. This is a new controlled baseline, not a reproduction of the original training trajectory.

Full 30-tensor snapshots at steps 0, 32 and 128 enter the caller-owned prefix before synchronous emission. Snapshot 0 must match every parent word. Emission temporarily runs in eval/no-grad and training accounting hooks suspend, allowing a separate outer DEV evaluator to own that cost. All current training modes restore when emission returns or fails.

Every trial finally restores the full original state, module modes, gradient slots, source namespace objects, RNG and hooks. Model execution is counted through actual pre/post hooks. Head gradient callbacks count backward entry only. An interrupted original cached call retains the measured prefix and a nonzero opaque bound for objective/leaf-gradient work; optimizer completion is a separate fact.

## Controls and actual boundary

Four CPU controls use the exact public objective/cached snippets and original public stock forward with manufactured trainable feature layers and buffers. The success control runs all 128 updates and explicitly invokes a 32-row snapshot DEV callback to verify it is excluded from training counters. Other controls interrupt a backward microbatch, fail snapshot 32 after changing a signed-zero buffer word, and reject a preexisting gradient without clearing it.

These controls plan 160 manufactured optimizer updates in total. There are zero original checkpoint calls, no new worlds, no provider calls and no production adoption. The actual whole-process budget, source/data pins and DEV selection contract remain unset. A callback acknowledgment alone does not certify durable retention.
