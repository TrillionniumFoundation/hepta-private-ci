# Dense CellHead publication: independent static review, draft02 plus current-child check

This review read the six product files listed below and the existing native pinned.rs with_verified_registry implementation (lines 258–295). It did not compile, run tests, fit, invoke a teacher, publish an artifact, or execute a candidate. The two new test-support files observed while inventorying the overlay were not reviewed and are excluded from the identity list.

## Reviewed identities

- `codex-rs/hepta-agentd/src/cell_head_artifact_lineage.rs`: 6037 bytes; SHA256 `5571b5080ed43781bdbdf5508e0207075e1346fa487def37951187270c354ca1`; Git blob `9ed86a36de3ef1fb436ce4f43044fae74a6547ab`.
- `codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs`: 15445 bytes; SHA256 `416add0cb484c61157a5d42bd6d806e1d937a76b0762a3b64c82bc7a4ec929a5`; Git blob `4195c854935a9338e145ed47a6b64f6f7bcdf67b`.
- `codex-rs/hepta-agentd/src/cell_head_artifact_shadow.rs`: 5954 bytes; SHA256 `c346d38ab0ddcdd83326fb52c16799886f201cf398d3e652aa244c86c75eba46`; Git blob `68b9204a168c80d1bd235d540fa5fc8a9a94cd17`.
- `codex-rs/hepta-agentd/src/cell_head_memory_source.rs`: 10677 bytes; SHA256 `8e16c3ab81a6aff3036eac7546fd2f6158f10a3cd407bc4a4652f422d1dfd713`; Git blob `967dabc5b94d5ecb0e356c435ed1786b59b9bb5c`.
- `codex-rs/hepta-agentd/src/cognitive_current_cut_host.rs`: 21884 bytes; SHA256 `4479d668862d19c02d34ec5f430a1090b756904f13c0732a33e4120678ffad8a`; Git blob `c12027b3126ee8ba798916a7c665729d6d232a2c`.
- `codex-rs/hepta-neuron/src/cell_head_source_set_training.rs`: 12712 bytes; SHA256 `83ee00bd6cb4abcf65daeaa3667d046929992aba8c7844fac72a70745c8fc1a9`; Git blob `356a717ad0ba7cd2becf4cd90d4ff86261cce8a0`.

## Findings and resolved points

The bounded predecessor closure checks are connected to actual CURRENT: the original parent's full V2 manifest must match generation, bytes/size, binding, normalization and objective; every supplied predecessor is reached from that parent, every referenced edge is present, generation strictly decreases and non-genesis leaves are rejected. Every full validated V2 digest is committed through the legacy registry projection's support_digest. Current validation checks all ancestors' eligibility, time validity and withdrawal admission. Dataset commitments are inherited from the entire supplied signed closure, and child data is included. This is completeness relative to signed manifests, not an attestation that an outside producer disclosed all sources of initial weights.

The existing additional_current field was already present in the baseline. This overlay adds its actual crate-private installation, not the field itself. HostCurrentCut installs a real external-current-cut/registry-authority check while retaining the original current mutex. The nested entry checks its original Memory window before and after that synchronous work; require_training_use rejects a missing installation and matches historical full owners, grants, target and actual rows. A generic public caller cannot supply this extra verifier.

A narrow initial omission was reported: Published::require_current rechecked the child manifest's time/withdrawal and all ancestors, but lacked an explicit check that the child itself still matched an eligible CURRENT record. The reviewed final publication file adds both exact child projection equality and is_eligible. This applies the same current-child requirement after publication acknowledgement as during load and numerical use. The original omission was not an observed numerical execution bypass: the pinned cache performed child admission later; it was an incomplete publication postcheck.

Publication pre-admission or publish failure returns refusal with historical receipt readback as data, not success. Once acknowledged, the receipt and both source/artifact postcheck results survive an unavailable result. Shadow execution separately persists admission through the supplied host callback, checks CURRENT identity after that callback, and checks original Memory again inside the numerical cache callback after Artifact validation work. The execution counter increments only after this final source check and before model.execute.

The existing pinned.rs performs prefix/pin/eligibility checks before consume, invokes consume at line 292, then only marks the cache available and returns Ok(result). It has no later fallible check that discards an already produced numerical result. The overlay retains numerical output with both postchecks and restores its cache only if both succeed. A nested source-check failure before execution returns refusal without incrementing the numerical counter.

## Remaining qualification boundaries

No new blocking source-level issue was found in this reviewed scope. This is not a compilation or native qualification result. In particular:

- The supplied persist_admission callback is an embedding contract. Static review of this generic interface does not prove the concrete host fsyncs its admission record or retains every outer result.
- The original outer Memory consumer's source_postcheck is separate and must be preserved alongside the inner publication/shadow result.
- Per-use current checks are observations under the concrete owner protocol, not a global atomic lock over every independent authority's entire lifetime.
- Memory Replay, historical ModelUpdate completion and independently issued Artifact publication authority remain distinct.
- DENY_ALL, candidate_adopted=false and the read-only shadow scope remain explicit. No selector, effect, live-policy installation, foundation-model quality or useful-work evidence is created.
- Bounds of 32 ancestor manifests, 64 inherited dataset commitments and the existing manifest lineage capacity are finite refusals, not silently truncated history.
