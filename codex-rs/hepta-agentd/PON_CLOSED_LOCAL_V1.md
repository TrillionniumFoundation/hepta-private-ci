# Explicit closed-local PoN host, development profile

This is an opt-in Linux adapter for delivering one original native packet to an
existing **closed** Trillionnium namespace. A successful effect means that the
native owner durably accepted those bytes. It grants no model execution,
training, confirmation, finality, or production activation authority.

The adapter uses the ordinary Agentd automation control route and the existing
FinalUse and TaskFlow owners. HTTP schema version 1 remains unchanged. The PoN
adapter requires a separate, protected startup configuration with schema
version 2 and provider kind `trillionnium-pon-closed-local-v3`.

Both explicit native profiles share the original-owner revocation snapshot
checks: after the automation reads and before claim, and after the durable
attempt write at guarded driver entry. The latter refuses a changed file
before native contact while preserving the consumed nonce and recovery bytes.
The existing owner records local no-contact evidence and may requeue TaskFlow;
it does not create a grant or dispatch again. File publication is separate from
owner head commitment; changes after driver entry follow the existing
entered-use cutoff. See the revocation boundary in `PON_NATIVE_LIVE_V1.md`.

## Dependency and release status

The native CLI dependency includes the explicit `--observation-temp-root`
contract and its `observation_temp_root_bound: true` response. The original CLI
deliberately uses `/tmp` and ignores caller `TMPDIR` for its supervisor; setting
an environment variable does not implement this contract. Agentd refuses an
old or incompatible observation wrapper.

The development qualification uses an exact Chain source overlay based on
`1537e4bf38af4a87c8039b297b7e465dbbd2f37c`. That overlay has its own source
manifest and ELF hash. Its publication is still subject to the Chain source
gate. This Hepta branch does not establish that either project's `main` has
integrated the complete distributed system.

Real CLI qualification is an explicit test feature, not a default test that
silently skips missing tools. The input manifest binds the actual executable,
source base plus source manifest, and original packet bytes. Evidence must
identify the exact artifact used; a build containing an uncommitted overlay
must not be attributed to its base commit alone.

## Startup contract

Select the protected JSON file through the existing
`--automation-effect-host-file` Agentd option or
`AgentdConfig::with_automation_effect_host_file`. Runtime control requests
cannot select the native executable, namespace, temporary root, chain context,
timeouts, provider scope, or FinalUse signer.

The `pon` object contains these fields:

| Field | Requirement |
| --- | --- |
| `profile` | Exactly `closed-local-owner`. |
| `executable` | Absolute canonical path to a regular native ELF. One link, executable, no group/world writes. |
| `executable_sha256` | Exact SHA-256 of the selected ELF, checked at startup. |
| `namespace` | Existing canonical private native directory; original directory, SQLite file, and owner-lock identities are pinned. |
| `observation_temp_root` | Existing canonical private directory, separate from the original namespace and its ancestors/descendants. Its identity is pinned. |
| `network` | `a567a600cd8730adc5dba6c29846aa6f16cbdf8e986999a7a528b3c29c8580b2` |
| `parameters` | `55550d1449accdacacbcdde75db1982de6448fff3f864bcf6b61aa9a7e5d4095` |
| `genesis` | `b903759c2b1e448772c891712526988294b524d93dbefe2ffa0e429310cb30b6` |
| `genesis_time_ms` | Exactly `1`, matching the fixed native development Settings. |
| `state_backend` | `legacy-v2` or `authenticated-v1`; current packet-family qualification covers `legacy-v2`. |
| `packet_max_bytes` | Exactly `65536`. |
| `control_frame_max_bytes` | Exactly `180168`, including the newline. |
| `timeout_ms` | 1000 through 30000, shared by context preflight and submit. |
| `observation_snapshot_max_bytes` | 1 through 67108864. |

The outer file also specifies `final_use_scope_sha256`,
`final_use_signer_id`, `final_use_verifying_key_hex`, and
`final_use_revocations_file`. The scope must equal the adapter's computed
contract digest, including all settings and original file identities. A scope
mismatch reports the expected public digest and destination for operator
provisioning. It never mints a grant or accepts an arbitrary declared scope.

Provision FinalUse grants through the existing issuer workflow for the computed
destination `pon-closed-local-v1:<contract digest>`. The Agentd file contains
only a verifying key. Replacing the binary or namespace requires a new startup
contract; old attempts do not migrate silently to another provider.

This profile excludes `:` in run and step identifiers because the existing
async owner derives a colon-separated logical-effect identity. HTTP identifier
behavior is unchanged.

## Dispatch and recovery

1. Agentd validates the caller's intent, exact payload digest, selected
   destination, subject, and current TaskFlow ownership.
2. It runs bounded, read-only native `packet-status` on the same packet before
   FinalUse claim. The native owner validates the existing namespace's storage
   context. A complete local observation can describe an absent packet; it is
   used here only to verify that the configured context is readable.
3. After that asynchronous read, Agentd reloads the run and revocation head and
   adds actual monotonic elapsed time to the trusted request timestamp. An
   expired lease or changed authorization cannot reuse the entry-time decision.
   It also converts that original lease expiry to a fixed monotonic deadline.
   Later automation database waits cannot restart the lease: the synchronous
   recovery hook checks the deadline again immediately before nonce claim, and
   the driver and native worker check it before submitting.
4. The existing automation owner consumes FinalUse and atomically persists the
   immutable v23 attempt with its bounded original packet. Only then may the
   driver call native `submit`.
5. A strict native acknowledgement for the exact packet produces a successful
   **delivery** receipt. Process failure, cancellation, malformed output, or an
   uncertain result remains indeterminate.

The context preflight costs an additional cold snapshot. It cannot eliminate a
namespace change or failure that occurs after the read. A later ambiguous
failure can leave a consumed grant and durable pending attempt. Recovery reads
that attempt; it does not submit again or consume another grant.

If a durable-attempt write waits until after lease expiry, the claimed nonce
stays consumed and the attempt stays recoverable. The driver refuses native
submission and reports indeterminate delivery. It does not manufacture a
global-absence proof or return the nonce to the issuer.

`automation_execute_pon_closed_local_packet` negotiates the explicit capability
`automation.pon_closed_local_v1`. It transports packets of 49,508 through 65,536
bytes through the existing `AutomationExecuteEffect` method. The frame limit
comes from real canonical serialization of the complete bounded envelope,
including all 128 dependencies, grant material, identifiers, signature, and
newline. It is a logical byte bound, not a per-byte RSS guarantee. Ordinary
HTTP/default limits remain 24 KiB for payload and 64 KiB for the control frame.

Reconciliation accepts only run, step, and attempt identifiers. It reads the
committed v23 packet; it does not accept replacement packet bytes from the
caller. The response has a separate `pon_local` namespace:

| Value | Meaning |
| --- | --- |
| `current: unknown` | No complete fresh native observation. This proves no global absence and permits no redispatch. |
| `current: current` | A complete fresh local observation, which may describe an inactive or locally absent packet. |
| `settlement: read_only` | No current original TaskFlow fence; return observation only and do not settle the attempt. |
| `settlement: current_taskflow_fence` | The original owner tuple and live lease were rechecked after the native read; the existing owner may settle delivery evidence. |

All owner/epoch/generation/fencing-token fields must still match after the
native await. Losing the lease during the query downgrades the observation to
read-only. No settlement runs before that asynchronous query. Terminal runs can
therefore inspect fresh native generations and reorgs without reviving their
historical TaskFlow authority.

The observation append and TaskFlow projection remain separate existing owner
transactions. They validate the recorded owner/fence identity and observation
timestamp; this adapter does not add an atomic wall-clock lease check across
both commits. Evidence can therefore persist when a later projection fails.
Delivery repair grants no new native execution permission. The post-query
lease check is not a claim of linearizable lease validity at every later SQL
commit, nor can a synchronous clock check prevent arbitrary operating-system
descheduling between that check and the existing nonce owner's own checks.

The full native v3 observation is preserved, including accepted-task identities
when present. Those task fields remain diagnostic. Every native confirmation,
finality, execution, global-absence, and production authority flag must be
false. The receipt is not a model-quality or decentralized-training proof.

## Resource and ownership boundaries

The adapter acquires one owned admission slot per configured host before it
enqueues a blocking worker. The closure keeps that slot through process reaping
and temporary-directory cleanup. Cancelling a control future does not free the
slot while its closure is still queued; later calls refuse immediately instead
of accumulating cancelled work in the global blocking pool. It
pins the executable and namespace, rejects a live/busy native owner, and uses
one absolute budget from `prepare_dispatch` through preflight and submit,
shortened by the original lease deadline when dispatch is authorized.
Earlier Host database reads are included in authority freshness calculations,
not in that native-process deadline. A queued worker cannot start a process
after its deadline or cancellation.

The ordinary control server and default client retain their existing two-second
request timeout. That tighter outer budget can cancel a native operation before
the configured native timeout. Raising the native field alone does not extend
the ordinary control request.

Native stdin is bounded, stdout plus stderr share a 128 KiB cap, and pipe I/O
is nonblocking. The worker signals its process group and reaps its direct
child. Each invocation owns an outer temporary directory; the native
supervisor must attest the explicit root binding after successful cleanup.
The Host cleans only its own outer directory. Synchronous filesystem checks
and cleanup remain cooperative; this is not hard preemption of kernel I/O or
an operating-system sandbox against a hostile pinned executable.

## Qualification scope

The default focused tests cover parsers, real process cancellation and pipe
bounds, the ordinary UDS frame reader, HTTP compatibility, failed context
preflight, real blocking-pool occupancy and cancelled queue admission, and real
SQLx recovery. Their explicit empty-output executable and
indeterminate driver are failure injectors. They never demonstrate native
acceptance or successful PoN work.

The `qualification-pon-native-cli` feature requires
`HEPTA_PON_NATIVE_QUALIFICATION_MANIFEST`. Missing, mismatched, or oversized
inputs fail. Its real CLI tests cover ordinary UDS delivery, original-byte
recovery after an observation-write fault, terminal-run restart and reorg,
expired-fence read-only recovery, wrong-context refusal before grant claim,
and lease/revocation changes during queued native reads. Additional cases delay
the continuation of a real SQLx read and hold a real SQLite writer transaction
past lease expiry, covering both preclaim refusal and postclaim no-submit.
The lease-race fixtures allow ten seconds for their independent durable setup,
then wait on the original real lease until only the tested one-second or
1.5-second operation window remains. They do not renew the lease, substitute a
clock, or extend native/control/test deadlines. A held profile permit confirms
that the call actually reached the native blocking queue before the test
changes authority; a first pending Store future alone is not that evidence.
They use legitimate
empty-transaction packets. They do not establish accepted-task/model
settlement, full Agentd/App Server process deployment, live-owner networking,
arbitrary 1 MiB packets, or production throughput.

The live-owner profile is separate work. This closed-owner profile never stops
a running service for the caller and never presents a cold snapshot as an
online query of the live Node owner.
