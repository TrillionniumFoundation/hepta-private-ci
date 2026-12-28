# Explicit native live PoN Host, development profile

This Linux profile connects the ordinary Agentd automation control route to an
existing Trillionnium live owner. It uses the owner's ordinary protected
`push` and `packet-status` commands. The implementation never opens a local
Node, stops a service, or substitutes a cold snapshot after an endpoint error.

This profile has its own explicitly selected qualification suite. The presence
of those tests is not evidence that they passed: qualification requires actual
receipts binding the exact source, executable and inputs. The separate
closed-local qualification and its earlier failures remain independently
recorded.

## Dependency and trust boundary

The initial interoperability target is the actual native ELF with SHA-256
`fcb313f6260a5ebb7d41b2a938c014e0f6bb28ce6075b0165c8c3579be655440`,
built from Chain base `1537e4bf38af4a87c8039b297b7e465dbbd2f37c` plus its
separately identified, unmerged live/temporary-root overlay. This document does
not establish an integration between the repositories' main branches. A later
CLI containing additional diagnostics is a different pinned artifact.

The live native profile is
`public-protected-native-observation-development-v1`. Submit (operation 1) and
NativePacketStatusV1 (operation 9) reach the existing service's Node owner and
paid resource policy. Other transport profiles are not accepted by this Host.

The Host pins a real ELF and checks descriptor/path identity before and after
each call. The pinned native client verifies the existing signed transport
response; the Host then strictly decodes its typed wrapper and matches the
endpoint, context, operation and exact packet identity. The response field
`verified_transport_response` describes that division of responsibility. It
does not mean that the Host independently reverified or retained the full signed
wire transcript.

The executable, private client-key file and their containing configuration
remain inside the trusted local operator boundary. Identity and metadata
checks detect observed changes; they are not an operating-system sandbox
against a hostile same-UID process or kernel. The existing CLI accepts a
private key pathname and rejects symlinks, so this adapter does not invent a
key-descriptor option. Key bytes are never placed in durable effect attempts,
provider receipts or phase diagnostics.

The server pin authenticates the selected endpoint. It does not bind an
immutable database identity across operator replacement of that endpoint's
storage. Fresh lower generations and locally absent packets remain local
observations; neither grants global absence, retry or finality authority.

## Explicit startup selection

Use the existing `--automation-effect-host-file` option or
`AgentdConfig::with_automation_effect_host_file`. The protected outer JSON has
`schema_version: 3` and `provider_kind: trillionnium-pon-native-live-v1`.
HTTP schema 1 and closed-local schema 2 keep their separate contracts.

The outer FinalUse fields are `final_use_scope_sha256`,
`final_use_signer_id`, `final_use_verifying_key_hex`, and
`final_use_revocations_file`. Only the issuer's verifying key is configured.
The scope must match the computed native provider contract; a mismatch returns
the expected public digest and destination for operator provisioning, and
creates no authorization.

| Field in `pon` | Required binding |
| --- | --- |
| `profile` | `native-live-owner` |
| `executable`, `executable_sha256` | Absolute canonical, one-link regular ELF; exact hash; executable; no shared write permissions |
| `peer` | Fixed numeric socket address with a nonzero port; no unspecified or multicast address |
| `server_public` | Canonical public key for the intended native service |
| `resource_profile_sha256` | Exact native resource policy identity; not learned from an unpinned response |
| `client_secret_file`, `client_public` | Canonical private, one-link regular file with 64 hex bytes and optional newline; its derived public identity must match |
| `network` | `a567a600cd8730adc5dba6c29846aa6f16cbdf8e986999a7a528b3c29c8580b2` |
| `parameters` | `55550d1449accdacacbcdde75db1982de6448fff3f864bcf6b61aa9a7e5d4095` |
| `genesis` | `b903759c2b1e448772c891712526988294b524d93dbefe2ffa0e429310cb30b6` |
| `genesis_time_ms` | `1` |
| `admission_bits` | 8 through 20, with a matching native resource policy |
| `admission_ttl_ms` | 100 through 2000, with a matching native resource policy |
| `packet_max_bytes` | `65536` |
| `control_frame_max_bytes` | `180168`, including the final newline |
| `timeout_ms` | 1000 through 30000, shared by the native preflight and one push |

The profile rejects unknown fields, including local store, backend and
observation-root settings. The provider contract binds the complete declared
configuration and original executable/key file identities. The destination is
`pon-native-live-v1:<contract digest>`. Replacing those files, the endpoint or
its keys requires a new contract; old pending attempts never migrate silently.
Retain the original compatible profile when recovering its attempts.

As in the limited closed-local profile, run and step identifiers cannot contain
`:` because the existing async owner derives a colon-separated logical-effect
identity. This restriction does not alter the HTTP provider contract.

## Ordinary control and durable ownership

`automation_execute_pon_native_live_packet` negotiates capability
`automation.pon_native_live_v1` and sends 49,508 through 65,536 original packet
bytes through `AutomationExecuteEffect`. The selected startup Host fixes the
native executable and endpoint; control requests cannot replace them. The
extended logical frame bound is enforced by the bounded reader before JSON
decoding. Normal HTTP/default payload and frame bounds remain unchanged.

Dispatch first performs a real signed `packet-status` preflight on those exact
bytes. After its await, the Host refreshes revocations, rereads the run/fence
and advances its trusted entry timestamp by actual monotonic elapsed time.
The original lease expiry becomes a fixed monotonic deadline for subsequent
database waits and native work. The synchronous recovery hook checks it again
before FinalUse claim. No wait renews that clock.

The native-only wrapper refreshes the same bounded private revocation file
again after the automation owner's two reads, at its synchronous recovery
hook. The original FinalUse owner then claims against its actually committed
head. File publication and claim are separate operations: this is a checked
snapshot, not atomic or continuously current revocation-feed admission.

After the durable attempt write, the original owner enters its active-effect
guard. The wrapper checks the file again before calling the native transport.
A changed, unreadable or invalid file refuses locally before any `push`;
the guard prevents a different head from being committed at that point.
The consumed nonce and exact durable packet remain. The existing no-contact
path records `proven_absent` and may requeue TaskFlow, but does not create a
grant, dispatch again, or reuse the old nonce. A later trusted refresh may
commit the changed head after the active guard is released. File changes
after the successful driver-entry check follow the existing entered-use
cutoff; they do not retroactively cancel an in-flight effect.

The existing automation owner consumes one FinalUse and atomically writes the
v23 attempt and bounded original packet before calling `push` once. A complete
native acknowledgement must match the packet's block and deny physical
execution. `Succeeded` means durable delivery to the selected owner, without
model execution, training, confirmation or finality authority. An ambiguous
result stays indeterminate, including a lease that expires after a consumed
grant while a durable write is waiting. There is no automatic push retry or
grant replacement.

Reconciliation accepts only the original run, step and attempt. It loads the
committed v23 bytes under the original actor and provider contract and sends
only `packet-status`. Its separate `pon_live` response includes the pinned
endpoint, original packet digest, fresh v3 observation and settlement mode:

| Field | Meaning |
| --- | --- |
| `current: current` | A complete fresh response from the selected endpoint; the packet can be absent or inactive |
| `current: unknown` | No complete fresh response; no absence, retry or new-grant authority |
| `settlement: read_only` | Return observation without changing the delivery journal, TaskFlow or FinalUse state |
| `settlement: current_taskflow_fence` | The original owner tuple and live lease were rechecked after the query; the existing owner may project delivery evidence |

Terminal runs and expired fences can read fresh generations and reorgs without
reviving execution authority. Losing the original fence during the query
downgrades settlement to read-only. Historical delivery remains separate from
current membership. The complete native v3 authority flags must all remain
false; accepted-task fields are diagnostic, not model-settlement permission.

The shared observation append and TaskFlow projection are still separate owner
transactions. They are not one atomic wall-clock lease check across both
commits. A persisted observation can survive a later projection failure, and
repairing that delivery evidence grants no new native execution permission.

## Process bounds and cancellation

One owned permit per loaded profile instance is acquired before entering the
global blocking queue. The
closure retains it through native process reaping and cleanup. A cancelled
queued call continues to hold its permit until cleanup; further calls refuse
without adding more queued work. Every worker checks cancellation and the
original deadline before native spawn. Output uses the shared 128 KiB combined
stdout/stderr cap and nonblocking pipes. Process-group termination precedes
reaping of the direct child.

Both the ordinary client and control server retain their two-second request
budgets. A longer configured native timeout does not extend that outer control
deadline. Synchronous file checks and cleanup are cooperative, not hard
preemption of filesystem operations. Frame/output bounds are logical byte
bounds, not exact RSS guarantees.

## Qualification and remaining scope

The focused tests distinguish parser/transport fixtures from native results.
The empty-output transport fixture cannot produce native acceptance or a
verified observation. The explicit `qualification-pon-native-cli` cases require
the original executable, source manifest and packet-family hashes; missing or
changed artifacts fail rather than skip.

The real cases start ordinary live services for both supported native
backends after all independent fixture preparation. They exercise ordinary UDS
delivery, exact v23 bytes, terminal Host reopen while the native owner stays
alive, fresh generation/reorg, natural endpoint loss, and wrong server/resource
pin refusal before FinalUse. Additional cases inject a real observation-write
failure after native delivery and reopen the Host under either the original
current fence or an expired, read-only fence. Separate real blocking-pool tests
cover cancellation, expiry and permit release. Their actual results must
accompany this source.

This limited development profile does not establish accepted-task/model
settlement, a complete Agentd/App Server process deployment, production
activation, global consensus/finality, arbitrary 1 MiB packets, or production
throughput and availability. Original cold-control flakiness also requires its
own evidence; a later successful live test does not explain an earlier failure.
