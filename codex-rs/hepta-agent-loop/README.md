# Native agent loop

This crate implements a bounded, transport-independent model/tool loop. It has
no dependency on Codex Core or App Server. It is a library component, not a
replacement production agent or a second conversation store.

## Owner integration

`TurnOwner` adapts the existing context and TaskFlow owner. A `Frame` is an owned
view of that owner's current cursor. Committing a model/tool observation must
atomically append it and advance the same durable cursor using compare-and-swap.
A model request is frozen until a terminal observation. Preparing the following
request uses the existing context compiler, memory and compaction owners, with
mandatory instructions and unfinished calls protected. The loop checks payload
bytes against their digest and enforces context, output, tool, round and total
token bounds. Compiled `input_tokens` is distinct from the explicit
`maximum_provider_input_tokens` reservation, which includes provider framing and
tool schemas. Preflight reserves that input bound plus output capacity; terminal
accounting charges actual provider-reported usage. The inference owner retains
actual usage even when it exceeds a reservation and the loop rejects the result.

`InferenceOwner` owns dispatch admission and recovery. Its first call may dispatch
an authorized request. Later calls with the same binding and request ID must
observe that dispatch or return `Unresolved`; an ambiguous connection failure
does not authorize another provider call. A recovered terminal output may be
replayed. Live streams begin at byte zero; EOF without `Completed` pauses the
loop without committing partial text or executing proposed tools.
Completion must name the exact request and reference the owner-retained full
provider continuation. The text/tool projection cannot replace encrypted
reasoning or other opaque provider-native items needed by the next request.

`EffectOwner` adapts the existing kernel operation/destination owner or a scoped
runtime operation. It must durably bind the deterministic operation key before
execution. Same-key recovery observes the original effect. Authorization,
destination idempotency and terminal evidence are the effect owner's duties.
The key binds run, turn, generation, admission, round, call ID, tool and arguments.

Cancellation is retained before requesting cancellation from both owners. The
loop declares cancellation complete only after both acknowledge it. Timeout or
unknown cancellation leaves `CancellationPending`. Persistence/owner errors
retain the original cursor for recovery; they do not become successful results.
Replaying a completed frame through cancellation or an expired deadline checks
the same caller round and total-token limits as ordinary entry. An active
turn over those limits still requests cancellation from both existing owners.

## Qualification scope

`tests/owner_loop.rs` exercises the public loop with controlled owner adapters.
It checks model/tool continuation, partial-stream recovery, same-key ambiguous
effects, a failed durable-commit boundary, cancellation acknowledgement, deadline,
duplicate calls and context limits. These are orchestration contract tests.
They do not establish provider authorization, real model quality, a durable
product owner implementation, context-compaction preservation, native runtime
process recovery, or performance parity with Codex. Those require the concrete
owner composition and a matched model/task benchmark.

Run `just test -p codex-hepta-agent-loop` from the workspace.

## Existing context compiler adapter

The optional context-v2 feature consumes the existing V2 compilation, exact
serialization, attachment and verified current admission snapshot. It reuses
prepare_delivery_v2, preserves the owner-serialized bytes, checks objective
binding and reserves provider input plus output capacity inside the same model profile. The
returned preparation must still be bound to a real provider invocation; it
grants no dispatch authority. Tests exercise mandatory instruction/tool
retention during recompilation and reject revoked or foreign context. Semantic
summarization, persisted product continuation and same-model task quality
remain outside this adapter qualification.

The default crate suite declares 35 tests. Run
`just test -p codex-hepta-agent-loop --features context-v2` to include the five
context-compiler adapter tests, for 40 test declarations at this revision.
These counts describe the source; execution qualification requires the original
test gates on the integrated candidate.

## Responses adapters

The optional `responses-api` feature projects the existing Responses parser
into this loop's bounded text/function-tool profile. It keeps the full typed
continuation with the supplied owner before publishing completion and exposes
redacted, bounded failure categories. `managed-responses` also enables this
feature and accepts a caller-admitted policy lease, scoped authentication and
the exact encoded-body observer. It uses the existing sensitive-route HTTP
client and one transport attempt; it does not add provider admission or retries.

When the supplied lease requires final-request observation, the managed adapter
installs an observer on the same dispatch metadata. Observation temporarily owns
that same lease; cancellation returns it before terminal settlement can consume
it. Terminal supervision still attempts both original owner writes and does not
acknowledge completion unless both succeed. A lease with no such requirement
retains its existing payload-blind behavior. A conflicting observer rejects the
send while retaining the original terminal owners.

The ordinary typed request has no hard output-cap field. The explicit
`stream_admitted_bounded_opaque` API uses the current
`RequestedOutputLimit` encoder to add `max_output_tokens`, requires the same
reservation, and retains incomplete usage through the supplied owner. Encoding
that request does not establish backend enforcement or billing cancellation.
See [OPAQUE_RESPONSES_CONTINUATION.md](OPAQUE_RESPONSES_CONTINUATION.md),
[RESPONSES_DIAGNOSTICS.md](RESPONSES_DIAGNOSTICS.md) and
[RESPONSES_PROVIDER_ERROR_DETAILS.md](RESPONSES_PROVIDER_ERROR_DETAILS.md).

Run `just test -p codex-hepta-agent-loop --features managed-responses` for the
Responses bridge, loopback HTTP and same-lease cancellation cases. The Bazel
crate explicitly enables both named features, because rules_rust does not
expand Cargo feature relationships. Both build systems still require their
original dependency generation and integrated test gates. The controlled
fixtures do not establish live-provider authorization or qualification.

## Existing TaskFlow and effect owners

The optional `taskflow-owner` feature adds `TaskFlowTurnOwner`, which retains a
bounded frame and its complete observations in the caller's existing
AutomationStore cursor. It takes the original fence, initial request and limits;
it creates no store, run or lease. Read-only recovery preserves the exact
initial request, model usage, continuation receipts and prepared successor.
Cancellation can read a live waiting, retry or indeterminate owner without
authorizing another model or tool dispatch.

`automation-effects` also enables `taskflow-owner`. It adds the separately
admitted status and runtime-process effect adapters described in
[AUTOMATION_EFFECTS.md](AUTOMATION_EFFECTS.md). These call the existing
FinalUse and TaskFlow owners, including their one-unfinished-effect and pending
cancellation rules. The runtime port supplies terminal output evidence; this
crate itself starts no process. A stop reply alone cannot complete cancellation.

The adapters resolve provider occurrence identity through the same
AutomationStore before dispatch, observation or runtime cancellation. A new
logical step uses the current V2 identity. A retained first attempt keeps its
original V1 or V2 identity, including a keyless legacy row. Reconnection never
turns a historical effect into a fresh occurrence.

Run `just test -p codex-hepta-agent-loop --features taskflow-owner,context-v2,automation-effects,managed-responses`
for the combined source features. The Bazel crate lists each feature explicitly
because it does not expand Cargo feature dependencies. The controlled SQLite,
file-provider and process-port fixtures do not establish production activation,
physical process cancellation, provider capability or native gate success.
