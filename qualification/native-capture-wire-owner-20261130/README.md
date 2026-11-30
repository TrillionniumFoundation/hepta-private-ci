# Native capture wire claims and original ledger binding

## Purpose

Durable capture recovery needs exact signed Outcome bytes and an unambiguous original ledger. The old process-local preparation did not expose that ledger binding, and transport claims had no bounded lossless representation.

This layer pins the original durable ledger in the opaque preparation, rechecks it before Commit, and exports strict wire claim conversion plus the existing canonical capture payload decoder. It preserves the original signed v1 payload and authority checks.

Decoding grants no permission and verifies no signature. It retains full Observer identities, both evidence envelopes and signatures, censoring, signed timestamps and raw fixed-point values. Invalid shapes, roles, signature lengths, trailing payload bytes and unknown fields are rejected.

## Layer boundary

This is the five-file owner prerequisite for a separate concrete Observer transport and durable public driver. It does not install an endpoint, sign evidence, query an external service, append on recovery or grant model use.

A historical generic Outcome receipt proves an exact old Outcome append and witness. It does not prove that the separate capture relation or full capture admission was authenticated. The dependent caller must preserve that distinction; the original combined caller context in the archive is not claimed to close historical capture admission.

## Validation and source identity

Canonical parent: #7587 `cebad159455d9fdfe6a7eb078f5dcf6470979d71`.

The original real workspace gate passed **7 selected Capture tests**, including the new actual owner fixture for exact wire claims and malformed forms. The same source epoch also passed **2 public driver integration tests**; those dependent caller files are not part of this layer.

Both packages with all targets passed strict await and unused-import Clippy. Scoped `just fix` changed no production bytes, removed one redundant fixture wrapper in the dependent caller, and restored three unrelated existing suggestions. Explicit `just fmt --base` covered all twelve combined paths. Owner final bytes have only formatting changes from tested checkpoint `67ef9c204d38756bea7f384479316aad8a0c9d9c`; final local checkpoint is `2e7ca740d1098bb2355ecadf4d967d4a397d75e6`. Tests were not rerun merely after formatting.

The source diff is 414 production additions / 4 removals and 76 test additions across five files. No dependency or lockfile changed. The initial build failure from a missing canonical MODULES include asset is preserved and was resolved by restoring the exact parent asset, not by changing code.

[Validation identity](VALIDATION.json) pins the five final owner files and the scope of the combined gates. [Evidence index](EVIDENCE_MEMBERS.json) lists 26 original records in [the lossless raw archive](caller-context-evidence.tar.gz), including failed and successful gates and mechanical finishing patches.

This layer is neither proof of live-user training nor full tool trajectory capture, usefulness, selection, adoption or FinalUse.
