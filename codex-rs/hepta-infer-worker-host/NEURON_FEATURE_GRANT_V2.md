# Feature V2 grant acquisition

This opt-in client carries an existing frozen `NeuronFeaturePlanV2` to an
independent issuer over the protected Unix socket used by
`UnixFinalUseAuthorizer`. It returns a signed wire value that has **not** been
verified or consumed. The existing authorized feature worker remains the sole
claim and final-effect fence.

The implementation does not establish a deployed issuer, an ordinary Agentd
caller, a Cell/Circuit lease, or a source owner's currentness decision. The
in-repository issuer used by tests is a fixture with a separate test key.

## Distinct protocol

The new request has schema `2` and operation `neuron.feature.acquire.v2`.
Its grant destination is the existing `neuron.feature.worker.v2`. The old
schema `1`, `runtime.codex.turn_start` operation and its consuming
`claim_exact` path are unchanged. There is no fallback between them.

The strict JSON request contains schema, operation, plan digest, the exact
`FinalUseBinding` and `NeuronFeatureGrantProposalV2`. The proposal includes
every source snapshot, worker, reservation, deadline, request and runtime
field represented by the V2 plan. Source-tokenizer and model-tokenizer
digests remain separate.

`NeuronFeatureGrantRequestV2::validate` reconstructs the frozen snapshot and
plan using the existing constructors, then compares the derived plan digest
and binding with the requested values. This checks data consistency. It does
not authorize the request.

The original sequence, mask, coordinates and source history represented by
the provider's digests are not reconstructed from this DTO. The real source
owner and issuer must independently admit those facts against the complete
source commitment. A caller-supplied digest is not evidence of currentness,
an owned reservation, or an active Cell/Circuit lease.

The strict response repeats schema, operation and plan digest, includes the
issuer's revocation head, and contains exactly one tagged result:

- `granted`, with `SignedFinalUseGrant`;
- `denied`, with a nonempty bounded reason;
- `unsupported`, with a nonempty bounded reason.

Unknown fields, a different schema/operation/digest, inconsistent grant
binding or epoch, and an expiry beyond the frozen deadline are errors.
Malformed grant structure is also rejected. Signature, freshness, revocation,
single-use and effect authorization remain with the existing worker. A
returned `UnclaimedNeuronFeatureGrantV2` is not a `VerifiedUseToken`.

## Consumer order

1. Obtain the selected artifact, immutable source and genuine owner admission;
   establish the actual reservation, generation, scope and deadline.
2. Freeze the exact V2 plan with the provider. Its ordinary inference request
   must already bind `semantic_digest` to that V2 plan digest.
3. Construct the worker using
   `authorizer.new_neuron_feature_worker(worker_id, generation, scope, metrics)`.
   This delegates to the existing constructor and shares the authorizer's
   persistent revocation/single-use state; it creates no new authority state.
4. Call `authorizer.acquire_neuron_feature_v2(&plan)` once. Pass the returned
   `grant.signed()` to the existing authorized V2 worker/provider entry point
   for that exact plan.
5. Use the existing two-journal recovery API for a completed dispatch. Recovery
   must match both the full control receipt and original worker execution
   fact. It must not reacquire a grant or re-execute a pending/unknown effect.

The client does not expose its verifier handle. Worker construction confers
no admission and preserves the original metrics/scope/generation validation.
A worker constructed before acquisition observes revocation updates through
the same authorizer. The factory resets neither nonce nor revocation state.

## Transport and failure semantics

The private shared transport retains the existing socket and ancestor checks,
peer UID check, optional Linux executable/cgroup/boot pin checks before and
after the exchange, request/response frame limits, and bounded timeout.
Neither protocol chooses a default operation inside that layer. Non-Unix
platforms fail explicitly; this feature is Unix specific.

Acquisition performs one request and has no implicit retry. An unavailable
operation, denial, malformed response, failed revocation update or transport
failure never produces a usable grant. A lost response can leave issuer-side
issuance uncertain; this client does not infer that no grant was issued or
silently send a second request. An independently deployed issuer must define
its own durable issuance/readback policy before a caller automates recovery.

Revocations use the original monotonic store operation. A returned grant may
still be revoked or have an invalid signature; acquisition does not weaken
the worker's validation or consume a nonce to pre-verify it. Ordinary
`turn_start` behavior continues to claim inside its original authorizer path.

## Deployment dependencies

The independent issuer still needs a deployed implementation of
`neuron.feature.acquire.v2`, the real protected socket/configuration, its own
key custody, and policy backed by the genuine source, reservation and
Cell/Circuit owners. It must validate the complete proposal and apply its
policy before issuing a grant. A test server provides none of these facts.

The ordinary consumer still needs a host-selected source/artifact path and
owner state that establishes currentness and admission before it requests
this grant. Adding this typed client does not create those absent owners or
configuration. The code provides an acquisition boundary for that consumer
and independently deployed issuer; it does not establish deployment.

## Qualification scope

Functional tests use a real Unix socket, the existing authority store and
worker, both durable journals, and the existing CPU Q24 Sequence Reader V3
kernel. They check complete proposal binding, an unchanged nonce count during
acquisition, explicit unsupported/denied/schema errors, revocation visibility
to an already-created worker, one numeric dispatch, and cold readback without
another acquisition or backend call. These are client/worker qualification
tests with fixture admission. They do not establish ordinary product or HIA
model deployment.
