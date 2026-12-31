# Local PoN packet effect adapter

This opt-in adapter connects the existing Agentd authorized effect execute and
reconcile routes to a separately configured native Chain executable. It preserves
the original AutomationStore, TaskFlow fence, FinalUse authority, dispatch barrier,
and terminal effect projection. HTTP schema version 1 remains digest-only.

The implemented effect is retention of the exact packet bytes in one configured
closed development store. A completed effect does not assert global confirmation,
finality, model execution, independent operators, real demand, payment, or production
activation. An exact retained orphan can still complete this local retention effect.

## Explicit configuration

The existing protected automation effect host configuration accepts schema version
2 only with `provider_kind` equal to `trillionnium-pon-local-v3` and native profile
`closed-development-store-v1`. Linux and macOS are supported by this profile's
process ownership implementation. Other platforms reject the profile at loading.

The required outer fields are:

| Field | Meaning |
| --- | --- |
| `schema_version` | Exactly `2` |
| `provider_kind` | Exactly `trillionnium-pon-local-v3` |
| `provider_scope` | Bounded operator label, included in the configured target binding |
| `destination_id` | Existing FinalUse and authorized intent destination |
| `final_use_scope_sha256` | Existing authority scope digest |
| `final_use_signer_id` | Existing trusted FinalUse signer identity |
| `final_use_verifying_key_hex` | Existing 32-byte verification key in hexadecimal |
| `final_use_revocations_file` | Protected file consumed by the original authority refresh |
| `native` | The fixed native configuration below |

The native object requires `profile`, absolute canonical `binary`, the executable's
`binary_sha256`, absolute canonical existing `store`, `state_backend`, positive
`genesis_time`, `evaluation_policy`, `task_profile`, `model_profile`, `workers`, and
`timeout_ms`. The backend is `legacy-v2` or `authenticated-v1`; workers are 1 through
16; timeout is 1 through 30,000 milliseconds. Unknown fields are rejected. The
adapter accepts no caller-supplied extra command arguments.

The executable must be a bounded regular executable file, at most 256 MiB. The
store must already contain its regular `native.sqlite`. On Unix, executable, store,
and database cannot be group/world writable; the executable cannot be setuid or
setgid. The adapter checks the executable digest and opened/named identity before
each invocation. Dynamic-loader overrides are removed only from the native child;
the host environment and sandbox settings are preserved. This profile assumes
operator control of the configured pathnames. It does not create an isolated release
owner or claim an fd-based launch resistant to a malicious process with the same
filesystem authority. In particular, the file used by `validate_paths()` is closed
before `Command::new(binary_path)` resolves the executable again. Qualification
therefore assumes the same-UID owner does not replace the pathname or modify the
executable bytes between validation and exec. Digest and inode checks do not make
that launch atomic. The repository's private bundled-bubblewrap fd launch replaces
its own process and is not the supervised asynchronous child API used here; no
handle-bound executable launch guarantee is claimed by this adapter.

The durable provider effect key uses a derived scope that includes the entire
native configuration and the opened store/database device and inode identities.
Changing a binary pin, configured target, profile, or database identity cannot
silently adopt an old pending attempt under the same human label. Historical
reconciliation requires the original configuration and namespace. An authorized
cross-host namespace migration or binary-upgrade handoff is a separate requirement.

## Bounded public control ingress

The native profile advertises `automation.exact_packet_v1` version 1 in addition to
the existing external-effect capability. The existing client method negotiates this
capability before sending a body larger than the original 24 KiB limit. HTTP and
older peers retain the original limit. No local file path or unverified artifact
reference substitutes for the authenticated original payload.

| Boundary | Original inline profile | Exact public packet profile |
| --- | --- | --- |
| Decoded packet bytes | 1 through 24,576 | 1 through 1,048,576 |
| Ordinary request / response frame | 65,536 bytes | 65,536 bytes |
| Effect request frame | 65,536 bytes | Exact hex body length plus at most 65,536 metadata bytes |
| Absolute connection read ceiling | 65,536 bytes | 2,162,688 bytes |

The client, server reader, method bound, decoder, host and durable owner use the
same explicit profile and packet ceiling. Only a configured exact-packet host opens
the larger read ceiling. After strict JSON parsing, ordinary methods retain their
original frame limit, and extra metadata cannot borrow the packet's allowance.
Empty, odd, non-hex, oversized and unadvertised bodies are rejected before dispatch.
Response frames, connection capacity and the existing control I/O timeout are not
increased. This profile supports bounded native packets up to 1 MiB; it does not
assert that every future legal Chain packet fits this transport.

The current identified development CLI produced a 49,508-byte packet (99,016 hex
bytes), demonstrating why both the payload and frame contracts had to be connected.
The actual CLI interoperability test now traverses the public client and control
socket, in addition to original authorization, durable retention and native readback.
Its App Server readiness signal is an explicit fixture; this baseline test starts
no model consumer.

An additional opt-in HCSN/task1 integration test uses the existing signed-artifact
and Replay owner setup, runs `LoadPenPhase` and `PredictPenPhase` through the real
shared terminal runtime, and attaches the effect host to that same Agentd state.
The first public effect submits the ordinary development task reservation. The
actual prediction's ten little-endian `f32` logits and little-endian `u16` spike
count form 42 raw output bytes. The ordinary contracts codec
`HcsnPenTaskResultV1` binds these exact bytes to the network, parameters, task,
artifact-ID digest, model digest, manifest digest and input digest. Its fixed
276-byte `HCPENR01` representation rejects non-finite logits while preserving
finite output bits. The complete envelope's SHA-256 is used in the provider
receipt and customer acceptance transactions; the raw output's separate SHA-256
is retained as an observation. The second public effect submits that exact
acceptance packet. The test checks the real v3/task1 observation against the task,
owner, provider, output and acceptance transaction, then verifies that source
revocation refuses another forward while the prior effect remains historical.

This is an executable functional bridge using existing frozen model weights and
development credentials. The artifact publication signature, Replay grant, customer
and provider keys, and App Server readiness notification are explicit fixtures.
It is not a live customer session, independent operator custody, training
attestation or production payment. The legacy task reservation does not freeze a
complete model/input specification. The accepted output now commits that context
through the canonical envelope, but neither the codec nor the Chain observation
proves that a model was executed. The effect receipt still means local exact-packet
retention. The existing native CLI does not expose per-account balances or task
reserve amounts. The test retains status before and after terminal replay and
checks the tip, height, state root and generation, among other canonical state
fields, remain unchanged; this is an observation of no new native state transition,
not a direct balance or reserve-release readback.

`HEPTA_PON_NATIVE_TEST_EVIDENCE_DIR`, when supplied to the ignored test, retains
model bytes, complete diagnostic manifest fields and the original owner registry
snapshot, input bytes, original output and canonical result bytes, both packets,
native task1 readback and replay status snapshots with
create-only file writes. Each rerun needs a fresh directory so that it cannot
overwrite a failed run. The initial raw-output-only bridge and its first compiler
failure remain separate historical evidence.

The separate ignored
`native_cli_hcsn_fetched_model_is_accepted_by_same_owner_task1_route` test requires
`HEPTA_PON_FETCHED_MODEL_FILE`. It opens that actual file with a strict byte bound,
checks the established model length and digest, and passes those bytes through
the same original artifact publication, load, forward, authorization and task1
path. It has no fallback to repository fixture bytes. The repository and fetched
cases retain evidence in distinct subdirectories, while each invocation still
needs a fresh outer evidence directory. A file digest identifies the consumed
bytes; the independent transport receipt must establish how that file was
obtained. This file-consumption test alone makes no claim of independent operators
or supplier availability.

## Original payload ownership

Only the explicit PoN adapter selects `ExactPublicPacket`. The original synchronous
authorized effect API validates the packet digest, claims the existing FinalUse
grant, and inserts the dispatch attempt and exact packet in the same SQLite
transaction before provider contact. Migration 23 adds
`taskflow_effect_packet_payload_v1`; it does not rewrite historical migrations or
old attempt bytes. Update and delete triggers keep the new rows immutable.

The packet must contain 1 through 1,048,576 bytes. Each AutomationStore owner can
retain at most 4,096 packet rows and 64 MiB of logical packet payload. Capacity
exhaustion rejects before provider contact and rolls back the attempt insertion.
These limits do not claim to bound SQLite/WAL overhead or all other TaskFlow state.
Terminal packet rows continue to count against both limits. At the measured
49,508-byte packet size, the byte cap admits at most 1,355 such retained packets;
at the maximum packet size it admits only 64. Existing terminal replay and pending
reconciliation can continue, but new exact-packet effects are refused once full.
There is currently no owner-authorized retirement or compaction path for terminal
payloads. This is a fail-closed finite capacity boundary, not a proof of sustained
service availability. Safe retirement, crash recovery and historical reconciliation
across a retention migration remain open state-growth requirements; the immutable
triggers are not weakened and no cleanup policy is silently invented.

Recovery reads the original table and rebinds run, step, attempt, intent digest,
payload digest, FinalUse binding digest, destination, authority epoch, grant ID,
provider key, and original start timestamp. It also hashes the loaded bytes. A
legacy digest-only attempt returns no packet and remains indeterminate; replaying
an execute request cannot backfill bytes into that historical attempt.

## Provider contact and observations

The adapter writes the original bytes to the ordinary CLI's `--packet-stdin`, closes
stdin, drains bounded stdout/stderr, and waits for the child. It invokes `submit`
first. A successful exit alone cannot complete the effect: it must then invoke
ordinary `packet-status` with the same original bytes and the same dispatch deadline.

The accepted response is exactly the ordinary CLI envelope with
`clock_scope: local-wall`, `production_activation: false`, and a result of schema
`pon-native-exact-packet-observation-v3`. Nullable fields must still be present.
The parser validates exact hexadecimal widths, bounded ancestry counters, height
and work-depth consistency, and all authority-denial flags. A nullable accepted
task, when present, must have schema version 1, canonical identifiers,
`accepted_in_exact_packet: true`, and `current_status: settled`.
This is the current native CLI's optional customer-acceptance projection. Its
64-byte acceptance payload is distinct from a funded arbitrator decision; the
latter is not promoted into this convenience field.

Resource-owned wrappers, bare native results, old schemas, omitted fields,
duplicate fields, unknown fields, logical-test clocks, and malformed task records
are rejected. The adapter does not strip resource-owned wrappers or claim the
authority of a nested observation. The pinned executable, original packet, fixed
arguments, and configured target binding supply the local producer association.

`stored_exact: true` produces a terminal local retention acknowledgement bound to
the original provider effect key and payload digest. Its operation digest is stable
across a local reorganization. Missing local data, output errors, late output,
process failure after start, or unavailable historical bytes remain unknown. None
of these observations creates global absence or permission to redispatch. Only a
provable failure before child creation uses the original local no-contact path.

## Deadline and process ownership

A successful dispatch result must fit one original entry window bounded by the
signed grant's expiration and the TaskFlow lease. Hash validation, thread setup,
submit, and the following status query consume that window; they do not create new
timeout budgets. Recovery is a read-only query under the current TaskFlow lease and
records a fresh observation time. Cleanup may finish after the acceptance window;
a late cleanup cannot turn late bytes into successful evidence. Kernel I/O delays
and failed termination remain unknown, not a claim of a completed physical cleanup.

Each native invocation gets its own process group because ordinary packet-status
itself owns a supervisor and reader. The adapter observes exit with
`waitid(WNOWAIT)` while retaining exclusive wait ownership of the child leader.
It closes the process group before reaping the leader, then disarms the group guard
before `Child::wait`. Normal return cannot send a signal to an already-reaped,
reusable PGID. Async cancellation drops the group guard before the still-owned
child. A failure of the cleanup/ownership check stays unknown. These are local
process ownership rules, not a cross-platform or distributed resource quota.

The public execute route retains its existing synchronous FinalUse revocation
fence through the bounded driver call. Aborting its enclosing async request does
not preempt that synchronous call; the original deadline still controls native
work. Read-only reconciliation awaits the adapter directly, so dropping that
future drops the process-group guard. A lost response after the dispatch barrier
must still be resolved through the original durable reconciliation path.

## Verification

Run the ordinary scoped repository test entry point for the affected packages:

```sh
just test -p codex-hepta-automation -p codex-hepta-agent-protocol -p codex-hepta-agentd --test-threads 2
```

Process fixtures test dispatch, exact stdin EOF, cold recovery, legacy unknowns,
revocation, executable/target changes, local absence, timeouts, and async
cancellation. They do not count as a native Chain interoperability result.

The separate ignored test requires an explicitly identified native executable via
`HEPTA_PON_NATIVE_TEST_BINARY`. It initializes an independent development store,
constructs an original packet with `make`, then uses the public Agentd control
client, actual adapter and strict v3 readback. It checks the block returned by the real CLI and cold terminal
receipt replay, and reports binary and packet digests. Run it explicitly:

```sh
just test -p codex-hepta-agentd --run-ignored only \
  -E 'test(native_cli_v3_roundtrip_uses_original_packet_and_terminal_replay)'
```

Passing that test establishes only the stated functional development interoperation.
It does not establish real consumer execution, settlement, a multi-operator custody
deployment, or eligibility for production or post-quantum migration.
