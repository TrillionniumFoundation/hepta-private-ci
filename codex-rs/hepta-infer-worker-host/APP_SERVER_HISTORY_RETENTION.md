# App Server history-retention contract

## Scope

The hosted native profile currently creates one ephemeral App Server thread per
durable inference request. This contract defines the minimum history behavior
required before restart reconciliation may be treated as an operational product
capability. It does not change the no-replay rule.

## Required retained identity

For at least the configured reconciliation horizon, the App Server owner must
retain an authenticated, immutable mapping for:

- Agent ID and generation;
- App Server version, protocol and Codex home identity;
- session and original connection identity;
- durable request/client-message ID;
- thread and turn IDs;
- exact original user input;
- model and model-provider identity;
- terminal status, ordered terminal items and terminal correlation;
- cumulative usage events when the provider supplied them.

`thread/read` must return one unambiguous matching turn or no result. Duplicate
matching turns, rewritten input, provider/session drift, missing terminal
correlation or conflicting usage are hard conflicts, not best-effort matches.

## Retention horizon

A deployment must select and publish a bounded history horizon based on the
largest supported worker outage plus incident-response delay. The horizon must
not be shorter than the maximum request timeout and must be measured on the
actual target host. Repository source intentionally provides no universal
production number.

Deletion is legal only after one of the following is durably established:

1. the native journal already contains a matching terminal observation and any
   required provider receipt has been archived; or
2. an externally governed permanent-unresolved disposition has been recorded,
   including the retained request/dispatch identity and capacity consequence.

Deletion, compaction, backup restoration or session rotation may never imply
that a missing turn was not sent.

## Recovery behavior

After worker restart:

- recovery uses only the original durable thread/request identity;
- `turn/start` is never called for an existing dispatch;
- unavailable history returns no evidence and leaves the operation
  indeterminate;
- exact terminal history may settle terminality;
- absent usage stays unknown;
- independently signed provider receipts are the supported terminal/usage fallback
  for history loss. Current plan-bound records use the independently governed
  recovery actor; the historical receipt format is restricted to unbound,
  unprotected, non-retired trusted-host records. Dual-control retirement is an
  unresolved-policy outcome, not evidence that a provider succeeded.

## Qualification

Target-host qualification must inject process death and history-service outage
at every boundary from durable dispatch through terminal usage. Evidence must
show bounded history, no duplicate provider call, deterministic conflict
handling, restore/rollback behavior and alerts before the configured retention
horizon is exhausted. A repository mock server is not target-host retention
qualification.

## Current recovery interfaces

Current production execution keeps `NativeReconcilerActor::reconcile` and its
verified recovery receipt. It retains the original execution plan's model,
quota, resource and data-policy bindings; expiration of dispatch authority does
not create permission to dispatch again or disclose expired protected output.

For a legacy trusted-host record, `AppServerModelDriver::resolve_indeterminate`
requires the same configured Agent, generation and model and the exact original
prompt/request binding. It uses only `thread/read`; a cached complete terminal
record needs no provider call. `resolve_with_provider_receipt` rechecks the
verified receipt's time window immediately before the existing journal
settlement. Both reject governed, protected or retired records.

The feature-gated `LocalModelWorker::resolve_indeterminate` is also inspection
only. It checks the complete original request, reservation and assignment and a
live grant before inspecting, including after the original request deadline.
It rechecks the grant after inspection. Unknown or cancelled inspection keeps
the existing resource charge and generation fence. A restarted worker restores
that bounded charge before inspection. Neither this path nor a successful
inspection clears a generation fence.

New local execution deadlines must be in the future, no more than 24 hours from
the trusted clock and no later than grant expiry. Checked arithmetic constructs
the monotonic limit. These are admission limits, not a retention TTL.

## Source and qualification distinction

The default hosted build, legacy receipt validation and experimental local
feature remain separate profiles in `src/profiles.rs`. Physical weights,
device isolation, retained history and deployed issuer/key custody still need
their owner evidence. Unit fixtures and source-level profile eligibility do not
establish those facts.

The consolidated CI uses `.github/workflows/hepta-inference-maintenance.yml`
and the current full Rust workflow. The former retains its exact-source and
prospective-merge guards and explicitly tests the experimental local feature.
The historical `hepta-inference-worker.yml` fan-out and its retired
`inference-worker-*` push routing are not recreated. Linux/macOS qualification
of the experimental feature, complete binary/all-target checking and deployed
retention evidence remain applicable verification obligations; no historical
queued run is a current pass.

## Explicit physical-measurement mode

The experimental local profile also exposes
`local_model::measurement::MeasuredLocalModelWorker`. Selecting this wrapper
requires both the current verified grant and the historical signed
device/model/KV/transient contract, verified for the same issuer key and actual
current authority owner. All shared identities must match, and current limits
cannot exceed the signed physical bounds. The default worker grant encoding,
shared nonce state, device lease and load-instance identities are unchanged.

The wrapper keeps the current worker private. Its actual load, run, inspection
and unload calls use the same execution driver and independent resource observer,
with additional measurement methods on those instances. Load requires matching
weights/runtime/device digests and independent resident bytes. A terminal run or
inspection requires an exact operation/handle binding and matching model, KV and
transient measurements from both sources. KV and transient memory each have
their own selected and signed upper bound; their checked sum must also equal
the unchanged current aggregate observation. A caller cannot substitute one
memory class for the other merely because the total fits.

The signed physical grant witness and selected manifest limits participate in
the current handle's attestation digest. Existing request, payload and assignment
digests already bind that attestation. Reopening a request with changed physical
limits therefore cannot settle the old assignment. Recovery still requires the
exact original request/input and live grants, including after the original
request deadline. Input in this explicit mode retains the historical 4 MiB cap.

Only verified unload terminality, sufficient released bytes and an independent
matching device/generation observation of absent, zero memory allow the wrapper
to clear its cached handle after the current worker finalizes unload. Rejected
proof, unknown effects and dropped futures preserve current resource retention
and generation fencing. A retained failed unload keeps the current
Zombie/Draining/RepairRequired distinction; no automatic cleanup or repair is
implied.

This remains a generation-owned, single-selected-model experimental adapter.
Driver and observer implementations must supply actual target evidence.
It establishes neither cross-process device arbitration nor measured hardware
qualification. Current terminal replay preserves the terminal observation digest
and explicit token/usage values, including observed zero; it does not store the
original output digest or synthesize missing usage.
