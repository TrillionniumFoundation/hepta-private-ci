# Common 780: actual Bazel lock-update qualification

Source reference: hepta-private-ci commit 780177fcc42ea65f4410d14116d9c342ab3dc871, tree ddf853e51f8ec459b81dc8c7804b140f361fc3da.

The actual desktop command was /home/qian-qi/.cargo/bin/just bazel-lock-update, whose repository recipe executed bazel mod deps --lockfile_mode=update. The actual Bazel binary reported version 9.0.0 and SHA256 c44a93f25398c68f904fa1d19b61d321de6c0d2f09dca375d7bc0dc9b9428403. Invocation ID was 40089e9c-d4c2-4904-b9dc-715edbbe0b0b.

The actual command exited 0 after 49.72235134989023 seconds. Its outer wrapper exited 0 after 244.90685854386538 seconds. The durable original job 1a24c4d3e42-e37d-146fe reported succeeded, exit 0, output complete and durable. All 11,476 tracked nonqualification input paths matched the independently retained common780 path/mode/Git-blob manifest before execution. The complete after snapshot matched the before snapshot: CHANGED_INPUTS.json is empty. MODULE.bazel.lock, codex-rs/Cargo.lock, and tools/argument-comment-lint/Cargo.lock all remained byte-identical. The archive contains their actual before/after bytes, not only a claim of no changes.

This was an explicit byte projection. The 937 qualification paths were omitted, and the directory was not represented as an upstream Git checkout. All nonqualification build inputs were verified. No Rust tests ran; no shared Cargo target was used. The wrapper held the original shared runner lock at device 2050, inode 55876396, and released it in finally. Its own Cargo metadata target, if needed by a tool, was under this attempt directory.

The archive retains two preceding unsuccessful preparation attempts. Copy job 1a24c25f680-e37d-14470 timed out with exit 124 before any Bazel command or shared lock acquisition. Manifest-based materialization job 1a24c366077-e37d-14595 also timed out with exit 124 during the final content-read pass; its path inventory had already recorded no unexpected or missing paths. The successful job did not repeat the copy and did not relabel either timeout as success. It independently verified the retained files under the original lock, then ran the actual command.

No per-source-file fsync was used during the manifest repair; source writes used ordinary write/flush. Only audit receipts were fsynced. The observed desktop I/O pressure is retained as context in original job evidence where available, but no particular host failure cause is proved by this successful subsequent command.

Warnings about resolved platforms/rules_cc versions and well-known libgit2-sys/libssh2-sys annotations remain in the original stderr. They were not suppressed and did not cause this command to fail. No dependency, threshold, Bazel recipe, or global asset policy was changed to obtain exit 0.

This closes the concrete lock-refresh gate for common780 under this projection. It is not a complete Bazel build/test, a remote CI result, an ML quality result, model adoption, independent usefulness, or PoUW proof. The separate candidate-prediction source and its Mac qualification are outside this gate.

All new evidence was held on the native host while normal GitHub API quota was exhausted. Locally computed content identities do not imply publication.

