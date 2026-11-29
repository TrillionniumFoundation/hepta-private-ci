# Stdio fixture repair and bounded forwarder diagnosis

## Scope

This follow-up changes two test files over source head
`7c6318e719abaaa89b66e76bfccb43838e7dcca1`, tree
`171496afaf7e9942bc5cc19d606fe130308b58a5`.
It does not change production transports, encryption, authentication, sandbox
policy, test deadlines, payloads, assertions, retries, or skips.

## Windows stdio peer

The original native Windows shard
[141399810354](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46279936393/job/141399810354)
failed `connect_stdio_command_initializes_json_rpc_client_on_windows` at its
one-second initialization deadline. The target reported 251 passed, one failed,
zero ignored, and 128.31 seconds in total. Its mock peer was a newly started
PowerShell interpreter executing two console reads and a fixed JSON response.

The same source subsequently passed the native target in
[141403258774](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46281004060/job/141403258774),
without a remote-cache marker, in 72.0 seconds. This is a nondeterministic test
failure. These observations do not prove PowerShell initialization was its sole
cause or establish a production timeout defect.

The fixture now writes a five-line ASCII batch script with CRLF line endings and
starts `cmd.exe /D /Q /C stdio-server.cmd` in its private temporary directory.
The script reads the initialize request, writes the identical JSON response,
reads the initialized notification, and waits on stdin until the client closes it.
No supplied input is interpolated or echoed. Using a fixed relative filename
avoids cmd-specific quoting of an absolute temporary path.

The actual `connect_stdio_command` implementation, one-second deadline, client
name, session assertion, and process ownership remain in use. The test setup uses
`Result` propagation and introduces no additional `unwrap` or `expect`. Every
byte outside this original Windows-only test is unchanged in `client.rs`.
The published candidate has not yet executed on Windows; native CI remains its
required functional check. Linux formatting is not Windows test evidence.

## Forwarder diagnosis

The earlier Mac ARM failure in native job
[141388767110](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46276442041/job/141388767110)
reported an elapsed timeout after 31.93 seconds without identifying which outer
operation timed out. The original test already applies the same 30-second
constant separately to process start, output collection, the 13 MiB file write,
and forwarder shutdown.

The candidate adds an `anyhow::Context` label to exactly those four existing
timeouts. It retains the same operations, deadline values, large payload,
encryption check, content comparison, exit-code assertions, and shutdown order.
No timing instrumentation or speculative performance change is installed.

The exact original integration test passed on Linux in 9.640 seconds. After the
four-label change, the exact candidate source passed the same original command
in 9.546 seconds, with zero retries:

~~~sh
just test -p codex-exec-server --test forward --locked
~~~

This uses the repository's Rust 1.96.0 toolchain and original runner. These Linux
passes do not close the Mac ARM timeout or imply a measured speed improvement.

## Retained diagnostic experiments

Three separately recorded diagnostic sources measured stages locally. The
original relay with phase clocks completed in 9.205 seconds; enabling TCP_NODELAY
only on the fixture relay completed in 9.661 seconds. A separate build forcing
the pinned AES and Polyval software backends completed in 11.692 seconds, still
inside the unchanged deadline. Both compiler flags were verified in the actual
Cargo fingerprints. Concurrent machine load differs across these observations,
so the times are not a controlled speed comparison.

Neither experiment establishes the Mac failure's cause. The relay was restored
byte-for-byte, and no TCP or cryptographic compiler flag change is submitted.
The software-only build was removed only after preserving its source, flags,
fingerprints, binary identity, complete output, and outcome.

The first native build failures, caused by missing CMake and Clang resource
headers before any tests ran, also remain in the evidence. The matching official
tools were restored without changing repository configuration or TLS checks.

## Evidence and remaining status

[manifest.json](manifest.json) binds both exact source files and the two binary
gzip archives. `windows-fixture-evidence.json.gz` retains both complete official
Windows logs, original and candidate source, the diff, and preservation checks.
`forwarder-evidence.json.gz` retains complete original build failures, source
integrity records, all local diagnostic outcomes, final formatting, and the exact
candidate's native result. Older evidence is not overwritten.

Both archives are below the original 512,000-byte file limit. Their contents are
integrity evidence, not useful-work, production authorization, or release proofs.
The original Windows failure and Mac timeout remain failed observations. The
Windows candidate awaits its actual native gate; the Mac issue awaits a passing
native result or a labeled failure that supports a further repair.
