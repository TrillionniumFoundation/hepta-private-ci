# Theta writer-terminal census: source retention and review boundary

The proposed read-only census has NOT run. No receiver, verifier, remote request,
model, optimizer or archive payload read was started by this preparation.

## Recovered source identity

- Source name: writer_terminal_census.py
- Source size: 45014 ASCII/UTF-8 bytes.
- Expected SHA256: 3b48ffbb39b521897dd8233ebb8700ff37070dd778e7b1fd43e3f0f68007b748
- Git blob: ff363b02c7c6c6b69f71d0f364fd8f01d2ebbecf
- Full Git readback is byte-equal to the retained source text.
- No branch or ref is updated by this retention.

The source was written locally through apply_patch. Workspace loss occurred before
its final AST/READY/archive command could create an exec process. A prior complete
43413-byte draft had been AST-parsed and SHA-checked locally:
e88cf1f4948bdc5b3a4c2b1b18274095d52ada19d6c9c47f016e24347acd5abe.

The final text was replayed from the exact sent patches into functions store.
Reversing only the final explicit patch produces precisely that prior observed
43413-byte SHA. The final 45014-byte source SHA is thus tied to that observed
intermediate plus the sent diff. This is source-text retention, not a claim that
the unavailable filesystem was reread after disconnect. Future recovery must
compare existing files before writing anything; do not overwrite unknown history.
The final source has not yet had a new AST pass or independent complete review.

## What it checks

The script binds the original157db protocol and the reviewed controller v3
fa4acef4/bootstrap645902/receiverd56931. It reads the actual frozen admission and
enumerates all749 original batches, delivery intents/results, child entry/terminal
records, source checks, receiver attempts, accepted records, page metadata, HALT,
ingress/failure directories and an explicitly pinned outer request index.

A successful receiver receipt alone does not prove process exit. A child terminal
is written before actual exit. Confirmed delivery needs the parent's original
handle-plus-integer-exit record, consistent original intent/source/child identity,
and the immutable successful receiver receipt. Missing/contradictory evidence
stays unknown. A known failure stays failed and blocks retry even if HALT was not
persisted. No PID query, file-count shortcut, lock-file-existence inference or
new attempt is performed.

Old176 accepted metadata must retain original complete SHA. New2247 metadata
must match producer-page hashes and source offsets. The script does not reopen
the partial or hash original ZIP/model bytes. Full content checking remains the
separately reviewed original final verifier's responsibility.

## Outer inventory and unresolved interface

Filesystem enumeration cannot find every request or prove a controller stopped
scheduling future writes. A trusted operator must supply the original external
request/response inventory with exact files, whole-file SHA and JSON selectors.

Successful data reads should reference the controller's source-check metadata,
not reopen entire Base85 page responses. Original binary-read receipts are
metadata-only alternatives. The script has limited explicit local-exit/read-return
adapters and a proposed remote-PTY adapter. The latter currently expects
session_id, running=false and integer exit_code; actual final PTY provider shape
has NOT been read/qualified in this preparation. Unsupported actual shapes must
remain unknown pending a source-level adapter review. An SSH helper failure,
queued async result or RESULT-file existence never substitutes for original
copy-job termination.

The owner has now reported actual scheduler directories:
endpoints_transfer/batch_transport_v1/scheduler/{network_requests,
original_envelope_pins,controller_requests,exec_tool_receipts,controller_logs,
results,failures}, with tokens batch_0000_attempt_0001.
Their actual file contents/schema have NOT been read by this census author.
The current draft accepts a separately constructed outer index, not an already
qualified automatic adapter for those seven directories. That remains a precise
next step after original local metadata becomes readable. Do not invent its fields.

The owner reports admission completed with749 batches,2734099 bytes,SHA prefix
f27bc18a/suffix31cc5. This note does not substitute for that full original SHA.
The owner also reports two original read requests in flight at disconnect;
there is no authority here to repeat them or infer their terminal states.

## Output and future budget

Output is a read-only JSON witness for manual review. It always keeps
manual_admission_created=false, automatic_permission_to_verify=false,
writer_inventory_complete=false, and controller_stopped_new_writes_proven=false.
It does not create FINAL_ADMISSION_FROZEN.json, clear HALT, delete ingress, run
receiver/verifier, acquire a lock, write the archive, or save Library files.

Proposed future bound: one availableCPU,hard CPU15s,AS256MiB,Python alarm30s,
at most20000 metadata files,128MiB cumulative metadata reads,8MiB JSON report.
Each outer evidence file is at most65536 bytes. Alarm does not cover all external
startup/output persistence; hard failure may leave no complete report.
The caller must freeze actual admission/index/argv and capture a real terminal
receipt. No automatic retries or manual-admission fabrication are implemented.

## Already durable controller repair

Controller v3 (the separate running-transport source, not this new census):
sourcefa4acef45096f350b473356cef6075323c1c270cd9dcb3db1a5ef3db931dc9d3,
independent HIA review8b7f2adf3a700c3279036032d829d6788fab51e0539eee7577ab8340483324cb.
Its full source/review archive was saved once to Library:
libfile_fde3_f-c342b9afd0b481918ccf84abb74b3360_8da960a3c0b48191a74898256d846263,
version0,46573 bytes,ZIP SHAbfc75e894baaf5d2485f92caeb56cdfac60e800bf5993966134f8e4043714a07.
That artifact is unaffected by the unsaved census draft. Do not duplicate its save.
