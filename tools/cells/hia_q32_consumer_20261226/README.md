# Private Q32 consumer through the real HIA service

This opt-in helper consumes an administrator-selected HIA slot through the real
`HIAAgentService.acquire_slot`, `invoke_lease`, and `release_slot` methods. Its
output is a bounded **numeric observation**. It does not activate itself in
Agentd, replace the default Rust generator, construct owner evidence, sign a
proposal, or authorize a parameter/model adoption.

The final helper was executed on `ai395` against a clean, separate checkout of
`TrillionniumFoundation/Hepta@5d680b82367d77337b17fabf0f61dec6d2edb057`.
The actual service compiled, verified, evaluated and activated the Q32 image in a
new task-owned state directory. The helper then observed six exact scalar
returns and two expected overflow traps, followed by confirmed release. A later
invocation of that released lease was rejected with `E_HIA_LEASE`.

## Administrator configuration

`consumer.py` takes an absolute configuration path and the SHA256 of its exact
bytes as trusted host startup arguments. These arguments must never come from an
agent/model request. This package adds no public tool or daemon route.

The fixed configuration includes explicit `enabled: true`, the helper source
digest, installation root and complete worker/backend/catalog identity triple,
operator-owned private service/journal directories, target slot and expected
generation, service-issued native/build-receipt references, exact ABI, call count
and elapsed-time limits. This helper accepts only image SHA256
`89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.

The fixed ABI contains `q32_mul(i64,i64)->i64` and
`plasticity_delta(i64,i64,i64,i64,i64,i64)->i64`. Requests can invoke only
`plasticity_delta`; they cannot choose a symbol, executable, import path,
installation, state directory, or authority role. Each request has at most 64
calls and an elapsed observation limit between 1 and 60,000 ms. Each actual
native child also uses the retained HIA context's resource limits.

Before acquisition, the helper reads the complete retained build receipt via
`hia_read`, verifies its bytes, installation, shared-image kind, artifact and ABI,
then inspects the current slot. It checks the actual acquired lease against the
fixed slot/generation/artifact. A mismatch rejects execution; it does not discover
or select a substitute installation.

Filesystem ownership/permission checks assume a trusted, stable operator
installation. They do not defend against an administrator or another process
with the same authority replacing source during import. The trusted host should
launch a fixed interpreter and helper in isolated Python mode, as qualification
does:

```sh
/usr/bin/python3 -I -B /absolute/path/consumer.py \
  --admin-config /absolute/private/path/operator.json \
  --expected-config-sha256 <administrator-pinned-sha256> < request.json
```

The configurations under `evidence/` are historical isolated-state receipts.
Their paths, artifact IDs and journals are not portable deployment configuration.
There is no auto-install or auto-enable step.

## Request and response

The request has exactly `schema`, `request_id`, `profile_transport_sha256`, and
`calls`, with schema `hepta.q32.private-consumer-request.v1`. Each call is six
canonical signed-i64 decimal **strings**: eligibility, modulator, eta, scale,
lower bound, upper bound. Duplicate keys, JSON numbers in argument positions,
noncanonical integers, extra fields and oversized inputs are rejected.

The existing [Q32 contract](../hia_plasticity_q32_20261226/NUMERICAL_CONTRACT.md)
applies: three checked toward-zero multiplications in order, then clamp. A trap
remains a trap and is never changed into zero or a successful no-change proposal.
`SIGABRT` alone cannot identify which internal check trapped.

The response binds the entire canonical request hash, artifact/generation,
ordered observations, confirmed release and elapsed measurement. Its scope is
`numeric_observation_only`. It explicitly returns
`profile_binding_verified: false`: the supplied profile digest is an opaque
label. This helper does not parse or prove correspondence to a whole V3 profile,
policy, scale order, candidate list, generator digest or coverage terminal.

Exit zero means a structured observation was delivered, including possibly
`budget_exceeded`. A caller must check the outcome, completion flag, every call
status and the full Rust proposal path. Rejected or unresolved work exits 2;
unclassified exceptions also fail and cannot be interpreted as observations.

## Durable intent, replay and budgets

The real SQLite journal uses WAL and `synchronous=FULL`, pins one configuration
digest, and binds each request key to the complete canonical request. It persists
intent before acquisition, every invocation and release. Only a confirmed
matching release permits a terminal `complete` entry.

| Existing journal state | Same-key behavior |
|---|---|
| Complete and identical request | Return the historical observation without opening the service. |
| Complete with changed content | Reject the conflict. |
| Acquiring/acquired/invoking/releasing | Fence automatic retry and automatic release. |
| Different configuration digest | Reject the journal. |

Completed replay is not a fresh check that the slot remains current. It cannot
authorize a proposal after admission/frontier drift. The older service API has
no durable owned acquisition key: a crash between service acquisition and local
receipt persistence can leave an unknown acquisition. This helper does not claim
atomic exactly-once acquisition. Recovery requires actual retained service state;
deleting a journal is not a reconciliation protocol.

The elapsed limit is cooperative, not a hard deadline that kills an in-flight
call. It is checked before each call and again after confirmed release. A final
call/release crossing the limit therefore produces `budget_exceeded`, even if
all numerical calls returned. `wall_ns` covers observe entry through confirmed
release, excluding terminal journal commit, stdout, process startup and caller
overhead. Full cost accounting must also include those costs and the service's
compile/evaluate/activation work.

## Actual qualification

`qualify_service.py` requires the exact clean source revision and Core SHA256
`735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b`.
It calls the actual service through its existing qualification client and uses
a fresh private state; no simulated native callback supplies the result.

The workload covers signed endpoints, negative subquantum truncation, sequential
rounding, clamp, overflow before a later zero factor, and negation of `i64::MIN`.
The evaluator used the same image as baseline and candidate under
`artifact_bytes`/`allow_unchanged`, with core-admission and encoding-check
receipts. This is activation of an unchanged program, not optimization.
External costs are explicitly incomplete; there is no net-benefit/performance
claim.

| Check | Final observation |
|---|---|
| Filesystem/configuration/SQLite boundary tests | Six passed on Python 3.14.4. |
| Exact clean source and inventory before/after | Matched; Git status empty both times. |
| Newly emitted image | Exact previously qualified `89f1...` bytes. |
| Actual consumer calls | Six exact returns and two isolated expected traps. |
| Fresh-process replay | Byte-identical historical observation. |
| Same key with changed request | Rejected, exit 2. |
| Released lease invoked again | Actual `E_HIA_LEASE`. |
| Separate 1 ms budget control | Zero native calls, confirmed release, budget exceeded. |

The 1 ms control exercises admission overhead exhausting the budget. It does not
experimentally force the last native call across the deadline. The final
post-release check also covers that case in code. The first qualification passed
its narrower checks; review then identified the possible final-overrun
misclassification. Both attempts and original source bytes are retained. No
nonexistent failing test is claimed.

Final durable process `1a2b6cc4288-d253-3c5c4` succeeded with exit 0, complete
output, no timeout or log truncation. Full commands/stdout/stderr are in
`evidence/RUN_ATTEMPT_V2.json`. The final `qualification-v2/RESULT.json` SHA256 is
`8dbe5c2217a6bbde66d4e619a6869ff5909409b7fe815542c480e213f6cceb33`.
The raw service log retains thirteen actual requests and responses.
`ARTIFACT_RECEIPTS.json` exports seven retained receipt payloads through the real
read API with exact byte hashes, plus both terminal journal rows; its export
performed no native invocation.

Run the configuration/journal tests from this directory:

```sh
python3 -B -m unittest consumer_tests -v
```

For real-service qualification, obtain the exact clean Hepta checkout and use a
new output directory:

```sh
python3 -B qualify_service.py \
  --installation-root /absolute/clean/Hepta \
  --core ../hia_plasticity_q32_20261226/native/program.core.json \
  --out /absolute/new/private/qualification
```

This creates an isolated task-owned slot; it does not change the installed
online provider's state.

## Remaining product connection

The [boundary audit](../../../research/cell_system_audit_20261226/native_consumer_boundary/README.md)
records the transport gap and the difference between the online installation
identity and this isolated checkout. A historical source-file reference does not
identify the entire online installation. This package neither reconfigures that
provider nor borrows the newer `OwnedSlotLeases` protocol.

A trusted Agentd host must still supply the fixed private transport/configuration
and bind each request to the admitted V3 profile and deterministic signal/scale
order. Whole-result Rust recomputation, coverage validation, owner/frontier
admission, separated Generator/Observer attestations, selection and adoption
remain mandatory. The existing `propose_agentd_plasticity_v1` and
`propose_authenticated_parameter_plasticity_v1` retain authority.

These product connections remain open. This finite service integration resolves
an execution-API uncertainty; it is not evidence of autonomous learning, RSI,
seven trainable cell networks, or complete production adoption.
