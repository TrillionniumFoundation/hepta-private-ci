# Original Decision handoff

The ordinary worker needs the complete original Generator intent to reconcile a Decision against its live learning owner. The ledger stores authentication and completeness commitments; its public snapshot does not retain all original signature/completeness bytes. The simplified `LearningDecisionV1` also converts the exact Q32 propensity to parts per million. Neither is a substitute for the original intent.

The new `encode_native_terminal_decision_v1` and `decode_native_terminal_decision_v1` preserve the full `NativeTerminalDecisionV1`: original predecessor, complete `ProductionDecisionV2`, full completeness receipt, exact Q32 probability and all `SignedLearningEvidenceV1` bytes. The strict versioned JSON is capped at 262,144 bytes, accepts at most 128 candidates, rejects unknown fields and requires the Generator role and exactly 64 signature bytes. Existing production completeness validation still applies.

This codec does not verify current authority, create signatures or reconstruct missing evidence. The original owner must still reconcile the historical record and witness, then enforce current source/readiness checks at actual capture.

The real-workspace qualification passed **54 selected Agentd tests, 246 skipped, one library binary**, with Rust 1.96.0. `just fmt` and scoped `just fix --bin codex-hepta-agentd` completed. All four candidate files and prior qualified sources were unchanged after testing. The unrelated compaction Clippy diff was retained and restored.

The added positive test writes a genuinely durable original Decision using synthetic fixture credentials, performs a lossless encode/decode, verifies identical signing payload, and reconciles the original acknowledged history. Changing signature bytes remains a shape-valid claim but is rejected by the original historical owner. Rejections also cover wrong role, malformed signature, out-of-range probability, incomplete candidate proof, unknown fields and candidate/byte bounds.

This is the ordinary caller's evidence prerequisite. It does not claim that the CLI has executed a native task, that a new HCSN model was selected, or that independent production outcome evidence exists. Exact hashes and test commands are retained in `ORIGINAL_DECISION_HANDOFF_QUALIFICATION.json`.
