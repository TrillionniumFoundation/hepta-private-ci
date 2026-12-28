# HCSN native canonical shared-encoder bridge v1

## Result and scope

The frozen v1 provider executed through the real canonical Rust `SharedEncoderDriver`, `SharedEncoderOwnerV1`, and three `CellHeadV1` roles: Predictor, Decision, and Value. Qualification passed 35 accepted native invocations, 105 actual head evaluations, and 210 normal-path owner/head rejection checks. Every accepted invocation shared one feature allocation across its three role cells. The integration executable used all 218 files (4,919,072 bytes) of the unchanged hepta-types, hepta-infer-core, and hepta-neuron crates from main commit `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`.

This is a local provider integration for the bounded, directly authored HCSN operator profile. It does not invoke the earlier 0.1B/0.5B/1B dense bodies, establish their learned capability, register a production provider, authenticate a remote worker, or integrate the `CellOwnerJournalV1` lifecycle. The actual CellOwner/control-port route remains a separate next step. No canonical Rust source, repository manifest, Git index, branch, access control, or commit was changed by this integration work.

## Exact interface and binding

The adapter implements the actual crate trait:

```text
SharedEncoderDriver::encode(&mut self, &SharedEncoderRequestV1)
    -> Result<SharedEncoderOutputV1, SharedEncoderDriverError>
```

Its process configuration fixes the working directory, command arguments, provider scope, encoder identity, generation, expected revision, bounded output, and timeout. A scope represents one history stream. Predictor/Decision/Value heads intentionally consume that same stream. Independent cell or world streams must use separate scopes and driver instances; the canonical numeric request has no cell identity. The adapter validates the provider_scope echo. That echo is a local binding check and is not server-side caller authentication.

Requests use schema `hcsn.shared-encoder.bridge.v1`, a stable request_id, generation >= 1, lowercase 64-hex encoder_digest and input_digest, six signed Q24 integers, and expected_revision. Exact input digest bytes are:

```text
SHA256(
  ASCII("hepta.neuron.shared-encoder.input.q24.v1")
  || uint64_be(number_of_coordinates)
  || concat(int64_be(coordinate))
)
```

The feature digest uses the same framing with domain `hepta.neuron.shared-encoder.feature.q24.v1`. All coordinates must remain representable in canonical Q24 [-8, 8]; the bridge does not clip them.

| Input coordinate | Meaning |
|---|---|
| 0 | Action index, exactly 0 or 1 |
| 1 | Observation index, exactly 0 or 1 |
| 2 | Duration in seconds, matching the action declaration |
| 3 | Power in watts |
| 4 | Resource amount |
| 5 | Budget utility |

| Output coordinate | Meaning |
|---|---|
| 0 | Posterior readiness probability |
| 1 | Predictive readiness for hold |
| 2 | Predictive readiness for emit |
| 3 | Hold action value / 4 |
| 4 | Emit action value / 4 |
| 5 | Optimal value / 4 |
| 6 | Execution cost / 4 |
| 7 | Budget margin / 256 |

The true canonical affine heads use these features: Predictor logits are coordinates 1 and 2; Decision logits are 4 times coordinates 3 and 4; Value has one logit, 4 times coordinate 5. Each head's value channel is 4 times coordinate 5. Its final channel is 1 minus posterior readiness, explicitly a non-ready score, not calibrated epistemic uncertainty or utility variance.

A spawned invocation is treated as indeterminate until the full response has passed schema, request, digest, generation, identity, scope, feature, and next-revision validation. An indeterminate driver is poisoned and refuses another dispatch. Exact replay/reconciliation uses the retained original request id.

## Executed qualifications

The qualifier created six scopes inside one SQLite database: native-a, native-b, baseline-a, baseline-b, fault, and fault-baseline. It ran eight hold events on two distinct observation histories. Each stream was split across two fresh native executable processes and interleaved with the other stream. Complete input/feature/feature-digest/head-output records matched uninterrupted independent baselines exactly.

The last input was identical for both histories: [0, 16777216, 6710886, 16777216, 4194304, 67108864]. The resulting feature vectors differed, and the real Decision head selected hold for one history and emit for the other. This demonstrates retained-state dependence in this bounded profile; it is not a broad intelligence benchmark.

For the post-commit acknowledgement fault, the fixture called the real provider and retained its actual response, then corrupted only the echoed input digest. The native adapter classified the result as indeterminate and refused a second dispatch. Replaying the exact original request returned the original semantic response byte-for-byte as parsed JSON. Continuing at revision 1 matched an uninterrupted two-event reference. There was one underlying commit, no duplicate update.

Bad request generation, input digest, encoder binding, duplicate cell identity, stale head generation, and unlisted cell identity were rejected around each normal invocation. These are concrete canonical and adapter contract checks. They do not establish full repository regression coverage.

## Build and reproduction

The three complete canonical crates were materialized from Git blobs, checked against their object identifiers and SHA256 entries in canonical_sources.json, and built in a temporary external workspace. Original package manifests and crate sources remained unchanged. Only the temporary workspace manifest was synthesized to preserve the required workspace package/dependency/lint settings. Offline dependency versions are recorded in Cargo.lock.

The library was built with `cargo build --offline --lib -p codex-hepta-neuron --message-format=json`; the authored native harness was compiled with rustc against its actual resulting rlibs. This was a build plus executable integration qualification, not `cargo test` and not a claim that the full repository test gate ran.

The executable is retained on Pocket4 at:
`/home/alex/hcsn_direct_7ccdb09f/r2_cell_bridge_build/canonical/hcsn_canonical_bridge`.

Its SHA256 is `cb996e1b763b105cdeaa49c7df1da6f0fe7f60f6a6b1be75361e591bea09db64`, size 26,719,352 bytes, compiled with rustc 1.95.0 (59807616e 2026-04-14). Frozen provider.py SHA256 is `dd5e42c8bc8e80b1ec554665682359755dc480c79bbc55442da725f55d453109`. Model identity is `836827181afaac04934aad1cbad6d37597a2ea2a0859e389a8ae8871dddce890`, canonical generation 1.

Use build_bridge.py and qualify_bridge.py --help for the concrete commands and explicit paths; qualification creates a fresh output directory and SQLite database. The committed evidence contains all JSON configurations, accepted outputs, fault records, build receipt, original format-gate logs, and content hashes. The synthetic SQLite database is retained as a gzip artifact; the executable and compiler target cache remain external.

## Retained limitations and earlier failed attempts

The first sparse-checkout archive attempt timed out while lazily fetching individual blobs. An initial staging write failed because its parent directory did not exist. A batch fetch without the blob filter failed and was corrected by fetching missing object ids with --filter=blob:none. These were build transport/staging failures, not successful qualification runs. Successful native build jobs and the final qualification followed those corrections. The original final qualification durable job is `1a2ba1fdad1-49c7-2182`: exit 0, succeeded, complete durable stdout/stderr, no timeout.

The adapter is currently a local process boundary with host-configured scope ownership. Production registration, authenticated caller authorization, CellOwner journal/provider atomic recovery, a budget-stop v2 profile, broad held-out tasks, and transfer of learned general knowledge into the authored large bodies are not claimed closed by this report.

## Repository formatting and final source identity

The original repository command just fmt --base 143a05e75e0c2bc3bb2b7d23196316dff5968eb0 exited 0. It changed both Rust files after their earlier standalone rustfmt pass. FORMAT_GATE.json records both source hashes. The entire first successful build and qualification are retained under before_repository_format/. The formatted sources were rebuilt and the complete qualification rerun in a fresh directory; all 35 native invocations and recovery checks passed again. Final qualification job 1a2ba25a099-49c7-2228 uses the final executable hash recorded above. An initial command after rebuilding used the wrong qualifier flag --output; argparse rejected it before any integration event. That invocation was corrected to --out, without changing source or provider weights.
