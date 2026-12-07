# Native Circuit cost study: stage 0 frozen baseline

Freeze before executing any optimized baseline or cache variant. Original qualified source is local commit3750f7b706e2dad404ceb9a31c125b6b3887b2a2 / formatted codex-rs treea86b58bd67e41ae60a1c85f4011ff42752915a44. Prior debug source and results remain immutable.

First build the unchanged native_sparse_memory example with cargo --release --locked --offline, Rust1.96.0, four build jobs, no fast-math or custom ISA flags. Record compiler, complete build logs/time and actual binary bytes/hash. No tests or fresh predictions are rerun at this stage.

Use two preselected existing training/validation requests, templates66231 and66323, from the completed main study. Pins00cada4b0032a55aff2129a94ecfb612dcc8796b92e86a1230f3a3432d7d8e63 and d583b374d342269448ea0b88f6e05b4f0e66a7bf71b779074644ad7705abd60c. Both include train/valid labels intentionally; no fresh files read. There are168 native fits/request,336 baseline fits for this stage, not new generalization evidence.

For every candidate compare both complete head artifact byte arrays, candidate identities, validation MSE and deployment mean bytes, all nontiming numerical fit receipt fields, all wire counts excluding elapsed, selected and per_policy against the original frozen debug model. Any mismatch fails equivalence and is retained; no silent tolerance, relabel or retuning.

Whole native process wall/user/system/RSS, stdout/stderr and original internal fit/codec receipts are recorded. Build, driver/readback comparison and native work are distinct and not silently discarded. This first pass establishes optimized-code cost and exact numerics; it alone is not a repeated-run speed estimate or a cache result.

Only after observing this release baseline will a separate cache implementation/protocol be frozen. A valid cache must derive every numeric source state from actual native authenticated receivers, preserve per-source independence/causality and candidate numerical output, bind sample/policy/fault, count all cache construction/hash/auth/allocation and all failed attempts, and distinguish actual search transport from per-candidate deployment cost. No ParentUse/ModelUpdate/Evaluation/PoUW authorization is created.

Original OS isolation/fresh experiment remains sealed; its results cannot be counted again as independent samples or silently attributed to a changed prediction profile. All new work uses a separate Git worktree/branch, no main changes.
