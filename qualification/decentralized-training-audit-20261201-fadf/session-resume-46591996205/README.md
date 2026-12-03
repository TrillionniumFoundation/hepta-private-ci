# Original session-resume package qualification: failed

Source: `8dfc60708fac5853cf9d21e06642b570442155d6`, tree
`344c20e5217c14180c705a5ff45efb9c39c8f480`.
Original run: [46591996205](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46591996205).

Both immutable original ZIPs and the two complete decoded job logs are retained
here. `PROVENANCE.json` records provider artifact IDs, byte lengths, SHA-256 and
Git blob IDs. `ROOT_READBACK.json` records the independent read-only verification.
Each ZIP has 32 members: all 31 manifest entries plus its original manifest.
All member lengths/hashes match. The original Windows manifest uses backslashes;
the verifier mapped them to the ZIP's forward slashes with collision and path
checks. No archive member or original manifest was rewritten.

| Platform | Actual full-package result              | Original physical resume case |
| -------- | --------------------------------------- | ----------------------------- |
| Ubuntu   | 448 passed, 52 failed, 3 original skips | PASS, 0.106 seconds           |
| Windows  | 364 passed, 8 failed, 23 original skips | PASS, 0.048 seconds           |

The test command was the entire `codex-exec-server` package through `just test`,
zero retries and two test threads. The resume fixture retains its original total
five-second deadline and all process-survival/identity/termination assertions.
Both platforms failed before the final fix/format phase. Original final source
diff and status are empty on both. These are partial passing observations within
failed package qualifications, not complete qualification or model results.

Windows failures explicitly report a missing setup helper. Linux's 52 failures
report filesystem-helper SIGABRT; the first logs do not establish a deeper root
cause. The scoped Cargo qualification had not staged the sibling runtime resources
supplied by the repository's Bazel and packaged layouts.

Follow-up source `b9ea656a45a5c4b2d00d26a1a4ce3fb31575f540` changes only the
qualification runner and workflow: it builds the original runtime helpers from
locked same-source inputs, parses the real Cargo executable paths, and stages
byte-identical executable resources under `deps/codex-resources`, recording hashes.
Its future archive manifest uses POSIX paths. The original product policies,
test scope, expectations, deadlines and retry count remain unchanged.
[New run 46595560834](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46595560834)
must supply its own result; this directory does not certify that follow-up.
