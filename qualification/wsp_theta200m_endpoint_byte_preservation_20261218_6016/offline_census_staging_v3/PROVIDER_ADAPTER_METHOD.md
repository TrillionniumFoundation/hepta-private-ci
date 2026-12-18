# Original copier PTY receipt adapter: preparation v3

## State and scope

This is a source-only extension of the retained writer-terminal census v2. It
does not run a census, a controller, a receiver, the final ZIP verifier, a remote
command, a model, a solver, or a DP. No manual admission is written. The local
workspace remains unavailable; the final Python AST check is still pending.

The new rule is named "h_original_copy_complete_capture_v1". It is intentionally
limited to the two original, immutable receipt files listed below. It does not
claim to implement every h PTY version, arbitrary session, partial stream, or
future result shape. The previous "remote_pty_exit" rule remains unqualified
and unchanged. All four global non-admission flags remain false.

The new source has 58,550 ASCII bytes, SHA256
df55511648949cf69dd1246639e4abf725b0ba59808765dad3422d73cc3202ea.
Its Git blob is 8ed58e38645502c2ee0d678b8967cf46899851e6.
The prior v2 source remains 46,043 bytes, SHA256
3b5346ae3d472bb07fae95543ceab2cffd53e2c402713793ac31ecfd2b5bd0ad,
blob 4d71d1484d1c9b1c50dee61b1bdb0339b77a1178.

## Original sources actually read

Repository: TrillionniumFoundation/hepta-private-ci.
Immutable commit: 238b9eecbfe4ecdd44d8fe8db19ea9387c0c9ad4.
Directory:
qualification/wsp_theta200m_endpoint_byte_preservation_20261218_6016/actual_copy/.

| Original file | Bytes | SHA256 | Git blob |
| --- | ---: | --- | --- |
| COPY_COMPLETE_EXECUTION_AND_MANIFEST_INFO.json | 14821 | 1d094191cd1c26835cbdf01445b826c4ef11dd18869fd9fbf0920d544d512155 | 8145d7860fe0c8cd55db7a5debf2d3b4c1577afe |
| COPY_ORIGINAL_IDENTITY_RECONCILIATION_2_RUNNING.json | 19190 | 7b7da24e171af8872cffe57307940ef1ae82895b60174527ff7ab89f398c45dc | 7a4d4b0126abd53af77c9ddfb3c3a68387d35042 |

Both full Git texts were read and hashed. The metadata comparison was performed
with JavaScript JSON parsing and SHA calculations, not by running the proposed
Python adapter. The whole source-file SHA, the original typed request content,
and the retained MCP response are the identity evidence. The reconciliation
record also contains original_request_file_sha256=749f8e87...b188b and
typed_request_exactly_equal_original=true; this increment preserves those
fields but does not independently reread the separate original REQUEST file.

The complete typed launch request is canonically serialized by sorted keys,
compact separators, UTF-8, and one final newline. Its 17,926 bytes hash to
9c0f860d3f284fd919acab80f014bd22cbdbfd0405bb9b9f8acb620e8ae58255.
This canonical digest is distinct from the historical pretty-file digest.

The launch record binds host ai395, the original idempotency key
wsp601614-theta-endpoint-byte-sidecars-20261218-v1, /usr/bin/python3, the
exact arguments, and the actual provider session
dpty-7a1c229a1c02b478b8e4f568f57683e59f11f22e4bbd531bfde725d4308465d6.

The recorded bootstrap has 1201 bytes and SHA
ff82072951c108b673c5123e6eac144337766e202c302e2b4d39e0262b4d56dd.
For static review only, the two base64 source arguments were decoded to text;
their original worker/protocol SHAs and lengths matched:
7110 bytes / da9d226d5a8c0707a9453130101cb34881e1d0ec3023c1c664c544ee72407692;
5042 bytes / 157db887d7d4f1238d5709d9a2b9f7d23fb38196a6380cee0491bb3dfec8e989.
No decoded source was executed. The bootstrap executes the worker in the same
interpreter, and the inspected worker contains synchronous file operations,
not a subprocess/fork or asynchronous writer. The adapter itself nevertheless
makes no general detached-descendant or complete-writer-inventory assertion.

## Provider parsing contract

The original completion record contains a Promise-all-settled style wrapper:
pty_response.status is "fulfilled", with the original MCP value in "value".
That value has exactly content, isError, structuredContent; isError is false
and structuredContent is null. content is exactly one block with type="text".
The original PTY object is strict JSON inside content[0].text. There is no
fallback to a guessed structuredContent field or a duplicate terminal summary.

The adapter decodes that original JSON using the census's duplicate-key and
nonfinite-constant rejection. Its semantic JSON content must equal the retained
"terminal" mirror. That mirror alone cannot establish an exit.

The original read request has host/session exactly equal to the launch receipt,
offset=0, limit=16384, and raw_bytes=true. The row's outer "request" selector
points to the full original launch request; the row's "response" selector is
the entire completion file, including its original read request and envelope.
Both whole-file pins and both selector shapes are checked by the new adapter.

| Gate | Actual saved value | Interpretation |
| --- | --- | --- |
| status.state | exited | Provider-observed process termination |
| status.exit_code | integer 0 | Successful exit of this one session |
| output_complete, status.output_complete | true, true | Both provider completeness fields agree |
| status.capture_error | null | No provider capture error reported |
| offset | integer 0 | Captured range begins at byte zero |
| next_offset, available_end | 1588, 1588 | One returned range reaches the saved end |
| status.bytes_seen, status.bytes_stored | 1588, 1588 | No observed/store byte deficit |
| text_is_lossy, utf8_pending, truncated_before_offset | false, false, false | Exact complete text/raw capture |
| status.closed | false | Preserved actual flag; not interpreted as "running" |
| reconciliation.reused | false | Preserved actual acknowledgement; not rewritten |
| boot, created_unix_ms, pid, owner_pid | Equal in start/end metadata | Identity consistency only; no PID liveness test |

The raw output is exactly 3176 lower-case hex characters / 1588 bytes. Its
SHA256 is dd737246438216c58de1afe6befd7ec3ca3fd4928254eda5467580a241acbf2b.
The decoded bytes must equal the original UTF-8 text and the provider's
chunk_sha256. The output consists of two JSON records separated by CRLF,
including the final CRLF. The first freezes the exact worker/protocol identity.
The second must semantically equal actual_result from the same pinned file.

The second record reports passed=true, error=null, original_modified=false,
zero model/forward/optimizer/new-archive operations, the unchanged full ZIP SHA
and version, 176 excluded original chunks, 2247 copied chunks, and 4493 pages.
Its manifest JSON/gzip lengths and SHAs are checked. The original successful
manifest file-info metadata is separately decoded and bound to the captured
path/hash/size/version/link count. This only links metadata; the adapter does
not read or independently hash the manifest gzip, any page, or the 158 MB ZIP.

## Source change and validation boundary

Exactly three unique literal insertions extend v2:

1. Fixed original-receipt constants after COPY_KEY.
2. known_original_copy_terminal before outer_ledger.
3. A branch for h_original_copy_complete_capture_v1 before the still-unqualified
   generic remote_pty_exit branch.

All existing v2 valid-token propagation, receiver result handling, counts,
resource limits, CLI, output schema, file-reader behavior and global false
admission flags are unchanged. The splice record is a literal edit record,
not a unified git-apply patch.

On successful validation of these exact known receipts, the one outer row may
be classified observed_original_copy_exit_and_complete_capture with
terminal_supported=true and exit_code=0. It does not settle a local receiver,
the byte scheduler, another read request, an unknown prior acknowledgement, or
a detached process. It does not turn copy success into full ZIP receipt.

The existing budgets remain CPU hard 15 seconds, AS 256 MiB, a 30-second Python
alarm, one available CPU, 20000 metadata files, 128 MiB cumulative metadata
reads and an 8 MiB report. The extra receipt reads are within the existing
64 KiB-per-outer-receipt limit. No budget is enlarged.

## Template and remaining gates

ORIGINAL_COPIER_OUTER_ROW_TEMPLATE.json contains only this row. Its state is
explicitly TEMPLATE, its local paths require exact restoration, and its
operator statement is null. It is not a frozen writer inventory or executable
admission. Existing original files must be restored without changing any
bytes and independently hash-checked before substituting actual local paths.

Before any eventual census run: complete the source's Python AST check,
independent review of this delta, exact immutable input/argv pinning, and the
current full scheduler/receiver/request inventory. No PID absence or accepted
chunk count can replace a missing process terminal. Every earlier failed or
unknown record remains retained. The caller evidence at the cited immutable commit records one
returned INVALID_ARGUMENT read, two later local pre-network rejections,
zero receiver calls, and the original 176 accepted chunks. This source-only
increment does not refresh live status.

The final whole ZIP verifier remains a separate one-time operation under its
own frozen contract, after an explicit genuine writer-terminal review. This
source creates no manual admission and authorizes none of those later steps.
