# Native completion protocol validation

Normal Mac job `1a28d9bf0dc-774e-8033` checked exact commit
`c00e737b5e3a8fbe40cf5c2f2e1c388dad39c941` and tree
`1a76d2c43c89f8a0b2e83f65d81e81005d18c787` in a new isolated v4 directory.

`just test --locked -p codex-hepta-ndu` passed 185 tests, zero skipped,
including all four added TSV protocol tests. The test command took 19.03 seconds
including compilation using an isolated clonefile copy of the warm v3 cache.
The NDU gate is not a whole-repository CI pass.

`just fix` passed without source changes. `just fmt` passed with one purely
whitespace hunk in the completion response formatter. Root verified and applied
the exact hunk, obtaining protocol SHA-256
`df96ea5f948815ef5f986efc5b104283b031f8b1f7a6dac29a098a81f9be93fb`.
Cargo.lock did not change. No tests were repeated after the formatter.

Root independently checked all 34 command stdout/stderr lengths and hashes
against the original receipt. The retained fix log includes existing unwrap and
unused-patch warnings; successful exit does not mean zero warnings.

This repository bundle contains the original gate logs, receipts and launcher
scripts. capture-manifest.json describes the complete remote evidence capture,
including two large read-only Git inventories and a compressed source-recovery
payload omitted here to avoid duplicating repository contents. All originals
remain in the isolated task directory recorded by the receipt. No earlier
worktree or the desktop scientific run was changed.
