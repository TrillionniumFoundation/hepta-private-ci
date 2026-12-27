# Q32 private consumer: actual boundary and next integration slice

This records the source and live-discovery boundary and the first actual opt-in
consumer qualification. It does not mark native product activation complete. The normal V3
generator continues to use Rust, and every proposed candidate still requires the
existing Rust recomputation, coverage, owner evidence and role attestations.

## What exists

The live discovery receipts in `LIVE_DISCOVERY.json` advertise the integer/bool
scalar ABI and the local consumer API
`HIAAgentService.acquire_slot / invoke_lease / release_slot`. The backend is
`hepta.hia.program.direct-linux-x86_64.v1`; a function with six `i64` arguments and
one `i64` result is representable. This is the ABI of the already qualified
`plasticity_delta` image, whose SHA256 is
`89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.

The observed installation triple is:

| Identity | SHA256 |
|---|---|
| Catalog | `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` |
| Backend | `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe` |
| Worker | `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642` |

A retained Runtime [source-profile record](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/experiments/weight/hia_live_admission_gate_20261221_0b80/SOURCE_PROFILE.json)
has this exact triple and identifies a service implementation file inspected at
Hepta commit `5d680b82367d77337b17fabf0f61dec6d2edb057`. That file reference is not
the identity of a complete installed checkout. An actual fresh isolated checkout
of that commit produced **different** identities:

| Fresh isolated checkout | SHA256 |
|---|---|
| Catalog | `6b6800f9033d8f1e54438b241be86f747f9cb2597258a14fbc478f0eec5b5e18` |
| Backend | `446868e3b5becd42493082d5965901f0349d9d34846bbf819ec80e6e80cf5a4d` |
| Worker | `81b8e5a45808cf310554f63c6ce3dac97aadd85876846ff71fb9845a4e8701a1` |

This is a direct counterexample to inferring the live installation from that
historical source-file reference. Later isolated consumer qualification binds its
own actual inventory and never imports the online service's receipts or newer
owned-lease capabilities. `SOURCE_PINS.json` identifies the exact inspected files.

At that source revision, the [actual service](https://github.com/TrillionniumFoundation/Hepta/blob/5d680b82367d77337b17fabf0f61dec6d2edb057/hepta/hia_agent_service.py)
implements:

| Boundary | Source lines | Behavior |
|---|---:|---|
| Native lookup | 2193 onward | Retained image metadata must match the service installation/context and admitted Core signature. |
| Code adoption | 3059–3112 | Exact build/evaluation/verification receipts, complete evaluation, ABI equality and expected generation/epoch are required. A required net-benefit claim cannot pass from incomplete costs. |
| Acquisition | 3177–3194 | Pins the active retained generation; an empty slot is rejected. |
| Lease admission | 3201–3211 | Checks retained ID, slot, generation, artifact and active status; freezes the admitted lease row. |
| Invocation | 3213–3260 | Requires a retained shared image and matching public signature, freezes arguments, applies context resource caps and returns confirmed termination separately from return/trap/fault. |
| Release | 3262–3272 | Marks the retained lease inactive and keeps the image available for historical generations. |

The [runner](https://github.com/TrillionniumFoundation/Hepta/blob/5d680b82367d77337b17fabf0f61dec6d2edb057/hepta/hia_agent_runner.py)
uses a disposable child. Its loader seals the exact bytes and verifies the actual
loaded symbols against the sealed inode before invoking them (lines 265–300).
An observed `SIGABRT` yields `trapped`; it does not identify the internal trap
cause. Timeout, process fault and malformed report remain distinct outcomes.

## The transport gap

The live catalog has eleven tools. Runtime source at `ba4ff924...` has a newer
twelve-tool catalog including `hia_slot_status`; neither list exposes consumer
invocation. Its [closed tool lists](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/hia_contract.rs)
are at lines 26–55. Its [configured provider](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/hia_provider.rs)
pins the installation root, state root and identities (199–221), validates the
registered catalog before admission (1176–1203), and launches a fixed worker
module with expected identity flags (1237–1271). A new consumer operation cannot
be smuggled through this existing tool catalog.

No `acquire_slot`, `invoke_lease` or `HIAAgentService` call exists in the inspected
`private-ci@26eb2d6` `codex-rs` tree. Thus a locally implemented Python consumer
API and a verified ELF do not yet establish a deployed Agentd consumer path.

The newer [OwnedSlotLeases implementation](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/hepta/hia_owned_leases.py)
binds acquisitions and invocation intents to durable request keys. Pending calls
remain UNKNOWN, and legacy invoke/release reject managed leases. This module is
present at `e8e4620c...`; the examined older `5d680b82...` service has no
`owned_slot_leases` method. The private consumer must not infer that newer
capability from an older installation's manifest.

## Smallest coherent implementation

1. Add a private adapter enabled only by a trusted host configuration. Freeze the
   complete configuration digest, installation root and inventory, private state
   root, slot, expected generation and exact native/build artifacts. Fix the
   exported ABI and function name in the adapter. Model-visible requests contain
   bounded integer data and stable request identity, never an executable path,
   Python import root, symbol choice or authority claim.
2. Use the real service's supported acquisition/invocation/release API. Preserve
   a durable intent before each effectful call. A missing terminal receipt blocks
   retry and release; it cannot be converted into a zero delta or successful
   no-change proposal. On the older API, a crash between acquisition and local
   receipt persistence is an explicit unresolved acquisition, not automatically
   recoverable exactly-once behavior.
3. Check the actual lease against the fixed slot/generation/artifact and inspect
   the retained build receipt's signature. Require exact six-argument `i64`
   values and one exact `i64` return. Keep decimal strings across JSON boundaries
   that could otherwise round values outside JavaScript's exact-integer range.
4. Keep all profile validation, canonical order, checked `u128` trust arithmetic,
   sorting/deduplication, candidate identity, generator digest and coverage on
   the host. Before a proposal is admitted, call the existing full Rust verifier.
   A matching numerical result is data; it does not grant owner or adoption
   authority.

The concrete existing product entry is
[`propose_agentd_plasticity_v1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/plasticity_host.rs)
(725–761). It resolves the current artifact/ledger/owner frontiers and rejects
admission drift. The subsequent
[`propose_authenticated_parameter_plasticity_v1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence/src/plasticity_product.rs)
recomputes the complete generator result (389–397), checks admission binding and
the separated Generator/Observer roles (398–438), then continues the existing
proposal/selection/commit rules. The new numerical adapter must feed this path;
it must not replace its verifier or construct synthetic owner evidence.

## Required observations and limits

- Real source/config preflight and exact mapping/ABI checks must precede the
  first call. Negative tests cover missing configuration, changed installation,
  wrong generation/artifact/signature and malformed integer inputs.
- A finite dedicated-slot qualification must use actual build, verify, evaluate
  and adopt receipts from the real service, then observe actual Q32 return,
  overflow trap and release rejection. Same-program activation is infrastructure
  qualification, not optimization or a learning result.
- Record restart and unknown-result behavior honestly. The old local API lacks
  the newer owned-session protocol. A helper's own journal cannot retroactively
  make an unknown service acquisition atomic.
- Observe an outer call/elapsed-time budget in addition to each service call's
  frozen child cap. The elapsed check is cooperative, including a final check
  after confirmed release; it does not interrupt an in-flight call. V3 can
  require up to 4,096 signal×scale evaluations; spawning
  one process per scalar must be costed. No performance improvement is assumed.
- A Python adapter that calls the real service is still a hosted control path.
  Only the Q32 arithmetic runs in the HIA image. The existing 102-profile
  Rust/HIA differential qualification remains its separate, frozen observation.

This boundary work is independent of the empty-signal context fix, now integrated
at `fb4f2d5` by the parent task. It neither rewrites that regression evidence nor
changes the normal Rust generator.

## Actual private consumer result

The accompanying [private consumer package](../../../tools/cells/hia_q32_consumer_20261226/README.md)
implements the administrator-pinned interface and durable local intent fencing.
On `ai395`, a separate clean `5d680b82...` checkout freshly emitted the exact
`89f1...` ELF, verified/evaluated the unchanged program, activated a task-owned
slot, then used the real consumer API: six scalar returns, two expected overflow
traps, confirmed release and rejection of the released lease. Same-key restart
replay and changed-content conflict were observed. A separate 1 ms elapsed-limit
control made zero native calls and reported budget exhaustion after release.
Both initial and final attempt sources/logs are retained.

This binds the isolated installation triple above, not the online triple. The
helper explicitly returns `profile_binding_verified=false`: its request hash
binds integer data, but the profile label has not been derived from a whole V3
profile. A trusted Agentd transport, exact profile-to-call producer, complete
Rust result verification, owner evidence and proposal/adoption integration remain
open. No generic native callback, Q24 inference seam, F32 research loader or
synthetic owner receipt is used to declare those connections complete.
