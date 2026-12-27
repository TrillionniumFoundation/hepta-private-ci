# Shared Stem FinalUse and Worker receipt content link (research V1)

**Scope: a content witness with a test-only legacy execution adapter; returned
authority stays DENY_ALL.** This preserves the V1 intent from ordinary head
`000f2c8459fab7f90875d79072cc1dea0f66a50e` while composing it with the
current Worker lifecycle fence and aggregate memory accounting.

## Original intent and current execution path

A binding digest alone does not identify which claimed one-use token,
revocation head and typed Worker result belong to an execution. The restored
`StemFinalUseEntryEvidenceV1` joins those commitments with the exact scoped
Stem reference and the Worker input digest.

The adapter first validates the current resource grant, source/access epoch
and generation, scope and principal, selected Head identity and loaded weights,
request and reservation identities, token ceilings and exact lease/payload
digests. It never repairs a supplied authorization to make it match. The
independent issuer must sign the binding returned by
`expected_stem_final_use_binding_v1`.

`run_verified_stem_feature_receipt_v1` consumes the non-cloneable
`VerifiedUseToken` through the existing
`FinalUseAuthority::with_verified_effect`. That boundary checks the same
authority instance, exact binding, live revocation and authority-clock expiry,
then holds its active effect fence across the synchronous Worker call. The
authority must come from an independently protected host composition; a caller
choosing its own authority is not authenticated by this adapter.

The call uses the current `run_neuron_features_receipt` implementation.
Other loaded models, the input allocation, the selected model and transient
outputs remain inside the original memory grant. Unknown driver effects,
missing terminality, over-reported memory and invalid outputs preserve the
existing permanent Worker fence. No lifecycle state is reset.

Both non-WAL execution methods are crate-private under `cfg(test)`. Public
evidence structs, the content validator and the unsigned proposal method remain
available. Actual durable dispatch uses the separate V2 owner described in
`DURABLE_STEM_DISPATCH.md`; this is an explicit execution-surface restriction,
not an assertion that the two APIs or receipt layouts are interchangeable.

## Evidence and its limits

After the Worker call returns a typed receipt, the adapter records:

- The claimed authority epoch, revocation revision and head digest.
- The witness digest of the same consumed token.
- The digest of the exact FinalUse binding checked at entry.
- The returned typed Worker receipt digest.
- A domain-separated link to those values, the scoped Stem reference and input.

The original digest encoding is retained: domain
`hepta.infer-worker.stem-final-use-entry-evidence.v1`, two big-endian u64
values, then the six 32-byte digests in their original order. The receipt's
status is preserved, including Failed, Cancelled or Indeterminate when the
underlying path returns that status; a content witness does not turn it into
success. The signed entry rejects an already-cancelled authorization before
dispatch.

`validate_stem_final_use_entry_evidence_v1` checks the required nonzero
commitments, binding equality, receipt-digest equality, recomputed link and
both DENY_ALL postures. It checks a digest join, not the complete receipt body
against its original request. Independent receipt verification still uses
`verify_neuron_feature_receipt_v1` with that request. An internal unsigned
execution has no FinalUse evidence and fails the join validator.

Anyone who can construct a fake transcript can recompute these hashes. The
link is not a signature, installed-model attestation, Artifact CAS receipt,
authenticated principal, checkpoint recovery proof or NDU acceptance.
Production trust-root selection, signed grant retention, model provenance,
current generation/frontier and real driver qualification remain separate
requirements. This module creates no issuer, signing key, replacement clock
or nonce owner, and adds no production caller that selects such authority.

## Regression scope and qualification

The separate test module preserves the eleven original Stem, signed-entry and
golden-digest regressions. Its private issuer/Driver are test fixtures. Current
Core binding errors are handled explicitly; test claims use the canonical
`claim_final_use` entrypoint. The two original memory-overrun assertions use
independent workers because the first overrun now permanently fences its
owner. Additional assertions prove that fence is never reset.

Two additive tests bind the signed adapter to current behavior: a typed
Indeterminate receipt keeps the Worker fenced, and a second resident model
cannot be omitted from the memory envelope. The original current Worker test
file remains unchanged.

The original `hepta-neuron-stem-worker-bridge.yml` has four distinct
requirements: Python byte conformance, transitive owner/replay contracts,
focused signed-Stem tests, and strict Core/Worker checks with the actual App
Server executable available for the full integration fixtures. The focused
and full integration results must bind the same final merged SHA. Its old
Rust 1.95 pin and test-module selector need an explicit modern adaptation;
the absent workflow is not counted as current qualification.

Official formatting, the actual package tests, strict Clippy and the unchanged
closed-world caller verifier must run on the final merged source. A focused
content-witness test cannot replace the full integration, hardware, model,
native-platform, authenticated host or recovery requirements.
