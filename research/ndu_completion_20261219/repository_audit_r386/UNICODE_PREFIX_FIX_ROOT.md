# UTF-8 approved-prefix formatter: root source review

## Result

Source repair accepted on the exact active research branch; Rust compilation, package tests, full-suite tests, fix and fmt remain UNRUN for this change. This commit does not inherit the separate frozen 6b7376de build chain.

## Exact evidence

- Original 24-member package: Git blob `33cae3ec6f99eef711a4817b30c3d4bd9d40017d`, 595715 bytes, SHA256 `f5888ac0e5eeac915d4beb5ed2d4c77f5588cb34676cea82e45616fd9753110e`.
- Root joined all 24 full member contents against their byte counts and SHA256 values.
- Complete before and after production sources, new 50-line test file, full patch, source join, caller evidence and normal gate plan are retained in the adjacent full source package.
- Root read the complete changed function and rendering helpers, unchanged existing formatter test region, complete new tests and full patch. This is targeted source review, not a second semantic review of every line in the 150 KB models.rs file.
- Publication requires exact whole-before equality at the current parent, verifies the complete new Git blobs, uses a conditional ref update and rereads the published commit.

## Why the repair is correct

`String::len()` measures the contract's bytes. The branch is entered only when the assembled body exceeds 5000 bytes; the starting index is therefore strictly within the string. Walking backward to a UTF-8 boundary terminates because zero is a boundary. In valid UTF-8 at most three backward steps are necessary. Truncation retains the longest complete-character prefix that fits the original 5000-byte body budget.

The original prefix-count truncation flag is preserved. Sorting, the 100-prefix limit, token serialization, marker bytes and policy access are unchanged. A marker can add its own bytes beyond the body budget, as the pre-existing output-bound test already requires.

The new Unicode cases cover two-, three- and four-byte characters with fewer than 5000 scalar values but more than 5000 bytes. They exercise the real formatter and would reject the old missing-marker behavior. The separate ASCII test preserves the exact 5000-byte result and the one-byte-over behavior. Existing tests remain in place.

## Scope and remaining gates

This is rendered-text correctness. It does not alter permission policy, rule matching or command execution. It bounds the final body, while input allocation, sorting, escaping and full-body assembly still occur before truncation.

Required sequence on a complete fixed isolated checkout: `just test --locked -p codex-protocol`, `just test --locked`, `just fix --locked -p codex-protocol`, then `just fmt`. Preserve existing dependency locks, feature sets and sandbox contracts. No tests are scheduled after fix/fmt. Actual test evidence is still required.

Canonical repository audit credit added by this repair: zero; the underlying file was already read in the accepted audit.
