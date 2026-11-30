# Control response close and session detach qualification

## Change and boundary

The production change preserves a complete buffered control response when the peer
has already closed. An optional write half-close can return `NotConnected` on
Darwin after a complete newline-delimited request was sent. That result alone
does not establish whether a reply is valid. The caller still reads and validates
the original bounded response, request identifier, schema, process identity, and
generation. Other shutdown errors still propagate.

The helper remains a portable module: the daemon client uses the cross-platform
`codex_uds` stream. Only the Unix socket regression fixtures are Unix-gated.
An intermediate Unix-only module candidate was found during review and was
never attached to a branch or pull request. The final production files are
byte-for-byte identical to the production files exercised in native v1.

The exec-server change is test-only. A detached socket can retain exclusive
session ownership while its dispatcher finishes closing. The resume fixture
retries only the existing `-32010` AlreadyAttached response for the original
initialize parameters and matching request identifier. It reconnects with the
existing 100 ms recovery backoff inside the unchanged five-second event deadline.
Process identity, resume identity, exit, and termination assertions remain.

This layer does not establish useful learning, real-user consent, cross-host
decentralization, production activation, or a complete multi-platform CI pass.

## Actual native results

| Gate | Actual result | Scope |
| --- | --- | --- |
| Supervisor native v1 | 111 passed, one existing skip | library, daemon product, paired process product |
| Exec process native v1 | six passed, zero skipped | original process integration suite |
| Supervisor native v2 | 111 passed, one existing skip | intermediate Unix-only module candidate; retained as history |
| Exec process native v2 | six passed, zero skipped | same original process suite |
| Final portable scoped fix | exit zero | library and both supervisor product targets; eight sources unchanged |
| Final explicit formatting | exit zero | `just fmt --base 7e1bba017888db783166a525d664d9de10936e88`; eight sources unchanged |

The v1 supervisor test phase took 52.162 seconds, with 311.598 seconds in its
build-and-test wrapper. The v1 exec test phase took 0.648 seconds, with
176.723 seconds in its wrapper. These are execution observations, not training
speed measurements. Logs retain the complete commands and resource settings.

After the native tests, the new test file received the repository-required
`pretty_assertions` import and formatting. Those edits do not change its test
logic; the final scoped fix compiled the targets. No test was rerun after final
fix or formatting. The archive retains both the tested and final source bytes
with hashes; it does not claim the final formatted commit itself was tested
before it existed.

## macOS mechanism experiment

The final standalone macOS socket experiment sets the read timeout while the
socket is still connected. Both arms then receive the same complete 34-byte
reply and the same raw shutdown error 57 (`NotConnected`). The original arm
returns failure; the helper arm returns success and reads the exact buffered
reply. Each compiler exited zero. The original run exited one; the corrected run
exited zero. The production helper bytes equal the helper in that experiment.

Earlier v1 experiments and the v2 diagnostic are retained. They failed before
the relevant shutdown check because setting the socket timeout after peer close
returned error 22. They are not counted as successful mechanism evidence.
The packaging command later encountered `sys.orig_argv` on the host's older
Python after it had already created and fully verified the 40-member archive;
that packaging failure is recorded separately from the socket experiment.

This is a mechanism-level macOS reproduction, not a substitute for the full
original macOS product CI job. The original CI references are:
- [Supervisor / macOS ARM job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46346800690/job/141611658798)
- [Windows process job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46346800690/job/141611658916)

## Evidence and source identity

The source-only commit is `e08b8d6f2fe02883bb86c534aa8bcd44b07db4e1`, tree
`1e93c4519dc817516ff73169cea054d0c88864a9`, with sole parent `7e1bba017888db783166a525d664d9de10936e88`.
It changes exactly eight source paths (168 additions and 19 deletions).
The publication's evidence commit is a separate child; no test result is
inherited from that evidence-only commit by assertion.

`SOURCE_MANIFEST.json` records all final source and parent byte identities.
`SOURCE_REMOTE_READBACK.json` records complete remote source verification.
`NATIVE_RESULTS.json` records the actual native gate metadata.
`RAW_EVIDENCE_INDEX.json` lists every raw archive member with its full digest.
`raw-evidence.tar.xz` contains the unedited native logs, command records,
source preimages, tested and final source snapshots, and all 40 macOS records.
The packer reopens the archive and compares each complete member to its input.

The ordinary Bazel crate macro includes `src/**/*.rs` and integration
`tests/**` compile data at this base; the new Rust helper and support module
need no additional literal asset declaration.
