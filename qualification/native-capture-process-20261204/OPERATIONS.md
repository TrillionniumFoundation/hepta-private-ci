# Explicit native terminal capture

This is the current candidate interface. Final combined native qualification
is recorded separately from the earlier stage 5 results in `README.md`.

The native Worker can send an observed terminal to one explicitly configured
Agentd capture owner. This path records the existing independent Observer's
signed Outcome and its relation to the original Generator Decision, current
Memory Replay source, and actual Agentd run. It does not train a Cell, publish an
artifact, measure model improvement, or establish proof of useful work.

Capture is disabled by default in both executable entry points. Selecting it
causes the Worker's bounded terminal output and capture binding to be persisted
in its existing private durable journal and sent to the configured Observer.
The ledger stores the authenticated Outcome and support commitment. This is
terminal capture, not a complete prompt, tool-call, or hidden reasoning trace.

## Existing owners required

The operator must provide all of these before starting capture:

- The existing Agentd Fleet identity and its registered Memory source owner.
- A current Replay grant for the exact consumer, workspace, parameter scope,
  and artifact consumer. A file containing a policy digest grants no access.
- An existing acknowledged learning ledger and its independent witness, plus
  the exact ledger binding. Neither file may be empty or missing.
- An existing learning trust root and its already signed distribution,
  including the actual Generator and independent Observer identities.
- The exact original Decision, Generator signature, and original predecessor.
  The learning owner must acknowledge it before provider preflight; the explicit
  Linux Decision command below can admit it for a current live run.
- A live ContextAttached Agentd run and its exact revision, context, and
  envelope. The native provider's FinalUse authority is still separately
  required for model dispatch.

The capture-only owner holds the sole learning writer and is mutually exclusive
with the shared terminal model owner and the intuition policy host. It does not
generate credentials, grants, Decisions, signatures, or an artifact service.
The explicit Decision port admits already legitimate Generator evidence for
new current runs through that same writer. It does not generate a Decision,
supply a missing Generator, qualify a policy, or extend an owner lifetime.
The configured ledger record bound, run bound and frozen trust lease still
apply; this is a bounded online entry point, not unlimited history retention.

## Agentd selection

Start the normal Agentd binary with its existing identity environment and add
both flags:

```sh
codex-hepta-agentd \
  --native-capture-descriptor /absolute/agent-home/capture.json \
  --native-capture-descriptor-digest "$CAPTURE_DESCRIPTOR_SHA256"
```

The descriptor is a private, bounded, directly contained file in the current
Agentd home. Its exact bytes must match the supplied SHA-256. Its fields are:

| Field | Meaning |
| --- | --- |
| `schema` | `hepta.agentd.native-capture-process.v1` |
| `agent_id`, `spawn_generation` | Exact current process identity |
| `source_owner`, `policy_id`, `parameter_scope` | Existing Memory Replay owner and purpose |
| `ledger_path`, `witness_path`, `ledger_binding` | Existing canonical private owner files and their binding |
| `max_records` | Ledger recovery bound, between 1 and 8192 |
| `trust.root`, `trust.signed` | Original root and complete signed distribution, encoded by `NativeCaptureTrustWireV1` |

The owner opens Memory with SQLite read-only, no-create flags and validates the
original schema and recovery generation under its shared recovery lock. The
ledger and witness retain their original exclusive writer locks. Files and
their immediate directories must be owner-controlled and private; symlinks,
hard-linked files, empty history, and an unknown source owner are rejected.
These checks assume an owner-controlled namespace and cooperating recovery.
They do not claim to withstand arbitrary concurrent namespace replacement or
joint ledger/witness rollback by another process with the same OS authority.

The root and distribution are frozen for this daemon instance. The earliest
root expiry, distribution expiry, or declared root revocation limits every
capture admission and commit. The original trust activation checked those
delivery bounds only at startup; this process profile additionally retains the
limit until append. Editing the descriptor does not hot-rotate the running
owner. Administrative withdrawal of that frozen instance requires stopping or
isolating the owner, or waiting for its expiry. Memory Replay revocation is
independently read live. Future hot rotation requires a real writer-owned trust
rotation protocol and generation fence.

## Explicit admission of a new signed Decision

On Linux, an authorized producer can first prepare a complete original intent
file, then invoke the actual Worker executable independently of model dispatch:

```sh
hepta-infer-worker capture-decision \
  --operation admit \
  --config /absolute/private-owner/decision.json \
  --config-digest "$ORIGINAL_DECISION_CONFIG_SHA256"
```

The strict configuration has `schema: hepta.worker.capture-decision.v1`, the
exact `agentd_socket`, `owner_descriptor_digest`, a positive `timeout_ms` no
greater than 30000, and an `original` object. That object contains the current
`agent_id`, `spawn_generation`, `ledger_binding`, `run_id`, `handoff_revision`,
`context_digest`, `envelope_digest`, `policy_id`, `deadline_ms`, and the complete
original signed `decision` wrapper. The wrapper preserves its predecessor,
canonical Decision, and original Generator evidence without rewriting them.

The input and its canonical parent must be private owner-controlled files. The
Linux command reads the existing protected bounded file, verifies its complete
SHA-256, and syncs that same file descriptor and its parent directory before its
single IPC send. It neither creates a ledger nor takes over a Generator key.
This durability path is explicitly limited to Linux; Unix socket support alone
is not a qualification of directory/file sync semantics on every Unix platform.
The original input must remain available and unchanged for reconciliation.

The owner reads its actual retained immutable RunSnapshot, not a snapshot
claimed by the producer. It compares the Decision's episode, objective and
snapshot commitment with that actual run, alongside current context, envelope,
revision, generation, fence and deadline. The configured current Replay source
is read before and after append. The original sole `append_decision` API
continues to verify the complete Generator signature, role, scope, objective,
learning authority epoch and candidate completeness. Learning authority epochs
remain distinct from run and provider effect epochs.

After any unknown reply, retain the exact input and request only history:

```sh
hepta-infer-worker capture-decision \
  --operation history \
  --config /absolute/private-owner/decision.json \
  --config-digest "$ORIGINAL_DECISION_CONFIG_SHA256"
```

History authenticates only the original Decision, original predecessor and
original evidence against the existing ledger and independent witness. It does
not reopen a source grant or dispatch a provider, and an absent receipt does not
authorize a retry. A known but unwitnessed commit is reported separately from a
witness acknowledgement. An acknowledged Decision still is not a permission to
run a model: ordinary Worker preflight and FinalUse authorization remain
required. No client automatically rebases a stale predecessor or re-signs an
intent after another append.

## Worker selection

Run the ordinary native Worker with its existing provider authority and actual
Agentd handoff, and add both flags:

```sh
hepta-infer-worker \
  --profile native-app-server \
  --agentd-socket "$AGENTD_SOCKET" \
  --agent-id "$AGENT_ID" --generation "$SPAWN_GENERATION" \
  --model "$MODEL" --journal "$PRIVATE_JOURNAL" \
  --request-id "$ORIGINAL_REQUEST_ID" --maximum-in-flight 1 \
  --final-use-authority-config "$FINAL_USE_CONFIG" \
  --intelligence-run-id "$RUN_ID" --intelligence-revision "$REVISION" \
  --intelligence-context-digest "$CONTEXT_DIGEST" \
  --intelligence-envelope-digest "$ENVELOPE_DIGEST" \
  --native-capture-config "$PRIVATE_CAPTURE_CONFIG" \
  --native-capture-config-digest "$CAPTURE_CONFIG_SHA256"
```

The Worker reads one prompt from stdin. Its separately protected, bounded
capture configuration has these fields:

| Field | Meaning |
| --- | --- |
| `schema` | `hepta.worker.native-capture.v1` |
| `agent_id`, `generation` | Exact Worker/Agentd process identity |
| `owner_socket` | Fleet's existing compact per-agent control socket path with the `.cap` extension, derived by `native_capture_socket_path_v1` |
| `owner_descriptor_digest` | Exact descriptor digest of the running capture owner |
| `policy_id` | The owner's configured Replay policy |
| `decision` | Complete original signed Decision and predecessor, encoded by `NativeCaptureDecisionWireV1` |
| `observer_socket`, `observer_uid`, `observer_principal` | Existing independent Observer endpoint and admitted learning principal |
| `timeout_ms` | Positive bounded capture transport timeout, at most 30000 |

The config digest pins its complete bytes, including signatures. Unknown fields
and malformed identity/signature shapes are refused. The configuration supplies
public claims; it does not confer Generator, Observer, or Memory authority.
Same-UID Unix peer checks are transport constraints and do not substitute for
any of these authorizations.

## Ordering, concurrency, and recovery

Before a new provider dispatch, the Worker verifies the protected Observer
endpoint and obtains read-only preflight from the running capture owner. The
owner reads current Memory permission, the actual ContextAttached run, the
exact acknowledged Generator Decision, and the current admitted Observer.
Preflight is bound to this owner, original operation, model, native payload,
handoff, policy, Decision, Observer, and deadline. Its admission digest also
binds every field of the actual immutable run snapshot. The server retains a
private Arc pin for that exact run incarnation; even releasing and recreating
the same run ID with byte-equivalent snapshot and identical revision cannot
reuse that admission. The pin never crosses IPC or creates signing authority.
Preflight appends nothing and does not allocate a terminal operation.

After the original native driver observes the terminal, Prepare and Commit
repeat the existing full live checks. The private Prepared object stays in the
server connection; only its canonical signing material crosses IPC. The
Worker syncs the exact Observer request before Submit and the complete signed
response before Commit. Commit samples time inside the writer critical section
after current source, run, and witnessed Decision reads, and refuses a passed
admission deadline before appending. For process capture, the original runtime
and run locks remain held through the synchronous append after the incarnation
check, so release/recreation cannot fit between that check and the write. No
Memory or Observer await occurs under those locks.
It also rechecks the existing Memory receipt's known time window after writer
lock waiting. Live before/after reads remain necessary for revision and
revocation; this time check does not create a cross-store revocation lock.

One fair permit covers preparation through commit and post-append checks.
Two concurrent terminal captures therefore obtain different actual ledger
predecessors without rewriting or re-signing the first intent. Waiting counts
toward the same connection timeout and original admission lifetime. Preflight
and historical queries do not occupy this lane. Explicit new Decision admission
uses the same lane so it cannot stale an Observer's prepared predecessor. Serialized Observer waiting
is an explicit throughput limit for one owner; adding Workers does not remove
it. The server bounds connections to 16, pending/tombstoned admissions to 64,
each IPC frame to 65536 bytes, and each connection to 30 seconds.

The existing FinalUse nonce owner separately holds an exclusive lock for its
configured state directory. Multiple Worker processes sharing that directory
cannot run simultaneously. Qualification of concurrent capture uses distinct
explicit effect issuers, signer identities, keys, and nonce owners while
retaining one learning writer. Splitting one signer's nonce state across fresh
directories is not a supported way to bypass its replay protection.

A provider timeout, disconnection, or unknown outcome follows the original
`DurableInferenceControl` recovery rules. It does not authorize another
provider call. A lost Commit reply is reconciled only through the original
durable signed intent and read-only historical lookup. Missing history is not
proof that an in-flight commit will never finish, and is not a retry grant.
Neither an expired grant nor a withdrawn Observer erases an already witnessed
historical fact.

The reconnect described here reopens the Worker against the same live Agentd
owner. If Agentd itself must restart after its bootstrap trust or Replay grant
has expired or been withdrawn, the normal capture bootstrap still refuses to
activate. The retained historical data then requires a separately qualified
read-only recovery path; this profile does not bypass bootstrap authorization
to restart a writable owner.

Opt-in Worker output contains separate `output` and `capture` objects.
`known_commit` includes either a witness acknowledgement or a known but
unacknowledged ledger commit. `historical_outcome_receipt` reports the original
historical identity. `pending` and `signed_intent_stored` preserve uncertainty;
they do not report a successful append. Ordinary Worker output is unchanged
when capture is not selected. Provider success never supplies a usefulness
label by itself; a censored Outcome retains `None`.

## Qualification

The focused unit qualification covers original signatures, source revocation,
cross-owner Prepared rejection, deadlines inside the writer, and read-only
Memory recovery. `tests/native_terminal_capture_process.rs` launches the
actual Agentd and Worker binaries with explicit fixture authorities and a
protocol fixture provider. Its cases include default opt-out, pre-dispatch
refusals, witnessed append, concurrent lawful runs, a dropped actual Commit
reply, historical reopen, and a live grant withdrawal while an Observer waits.
New qualifications additionally exercise actual-bin live Decision admission,
original-intent history after a lost Decision reply, wrong canonical snapshot
refusal, and exact release/recreate rejection after an Observer has signed.
The separately composed dense Cell loader and durable training owner do not
turn these terminals into feature batches or model-update permission. These
controlled processes are not real-user capture, independent usefulness
measurement, Cell training from a provider, or a production deployment.
