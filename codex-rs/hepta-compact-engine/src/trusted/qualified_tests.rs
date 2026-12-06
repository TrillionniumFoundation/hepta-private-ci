use super::*;

use std::collections::BTreeMap;

use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::build_snapshot;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_types::Revision;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("valid generation: {error}"))
}

fn revision(value: u64) -> Revision {
    Revision::new(value).unwrap_or_else(|error| panic!("valid revision: {error}"))
}

fn snapshot_key() -> CognitiveSnapshotKeyV1 {
    CognitiveSnapshotKeyV1::new(LaneCGenerationVectorV1 {
        scope_id: id("scope:compact"),
        purpose_id: id("purpose:consolidation"),
        memory_ledger_frontier: 20,
        knowledge_fact_frontier: 14,
        tombstone_frontier: 6,
        source_ledger_frontier: 21,
        knowledge_graph_generation: generation(3),
        compact_checkpoint_generation: generation(1),
        prompt_registry_revision: revision(4),
        retrieval_profile_digest: digest("retrieval"),
        encoder_preprocessor_digest: digest("encoder"),
        authority_epoch: 8,
        model_digest: digest("model"),
        tokenizer_digest: digest("tokenizer"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tool-schema"),
    })
    .unwrap_or_else(|error| panic!("valid snapshot key: {error}"))
}

fn tokenizer() -> (TrustedTokenizerV1, SigningKey) {
    let signing_key = SigningKey::from_bytes(&[5_u8; 32]);
    let trusted = TrustedTokenizerV1 {
        tokenizer_digest: digest("tokenizer"),
        implementation_digest: digest("tokenizer-implementation"),
        attestation_digest: digest("tokenizer-attestation"),
        verifying_key: signing_key.verifying_key().to_bytes(),
    };
    (trusted, signing_key)
}

fn tokenization_receipt(
    subject_digest: Digest32,
    encoded_bytes: u64,
    token_count: u64,
) -> TokenizationReceiptV1 {
    let (trusted, signing_key) = tokenizer();
    let mut receipt = TokenizationReceiptV1 {
        subject_digest,
        tokenizer_digest: trusted.tokenizer_digest,
        tokenizer_implementation_digest: trusted.implementation_digest,
        encoded_bytes,
        token_count,
        signature: [0_u8; 64],
    };
    receipt.signature = signing_key.sign(&receipt.signing_bytes()).to_bytes();
    receipt
}

fn record(
    record_id: &str,
    revision_value: u64,
    predecessor_digest: Option<Digest32>,
    state: RecordState,
) -> MemoryRecord {
    MemoryRecord {
        record_id: id(record_id),
        revision: revision(revision_value),
        kind: MemoryKind::Fact,
        content_digest: digest(&format!("{record_id}:{revision_value}:{state:?}")),
        predecessor_digest,
        citations: Vec::new(),
        state,
    }
}

fn input_with_cost(
    record: MemoryRecord,
    priority: u32,
    encoded_bytes: u64,
    token_count: u64,
) -> CompactionInputRecordV3 {
    let receipt = tokenization_receipt(record.record_digest(), encoded_bytes, token_count);
    CompactionInputRecordV3 {
        retention_reason_digest: digest(&format!("reason:{}", record.record_id)),
        record,
        retention_priority: priority,
        encoded_bytes,
        token_count,
        tokenization_receipt: receipt,
    }
}

fn input(record: MemoryRecord, priority: u32) -> CompactionInputRecordV3 {
    input_with_cost(record, priority, 64, 8)
}

fn policy(maximum: u32, protected: Vec<StableId>) -> CompactionPolicyV3 {
    CompactionPolicyV3 {
        policy_id: id("policy:compact"),
        algorithm_digest: digest("algorithm"),
        compatibility_digest: digest("compatibility"),
        tokenizer_digest: digest("tokenizer"),
        tokenizer_implementation_digest: digest("tokenizer-implementation"),
        maximum_retained_records: maximum,
        maximum_retained_bytes: 4096,
        maximum_retained_tokens: 512,
        maximum_payload_bytes: 2048,
        maximum_payload_tokens: 256,
        protected_record_ids: protected,
    }
}

fn semantic_payload(
    snapshot: &CognitiveSnapshotKeyV1,
    source_memory_snapshot: &CognitiveSnapshot,
) -> CompactionSemanticPayloadV2 {
    let payload = vec![0x5a; 256];
    let payload_digest = Digest32::of_bytes(&payload);
    CompactionSemanticPayloadV2 {
        source_snapshot_digest: snapshot.vector_digest,
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        payload_digest,
        payload,
        generator_implementation_digest: digest("semantic-generator"),
        generator_receipt_digest: digest("semantic-generator-receipt"),
        tokenizer_digest: snapshot.vector.tokenizer_digest,
        encoded_bytes: 256,
        token_count: 32,
        tokenization_receipt: tokenization_receipt(payload_digest, 256, 32),
    }
}

fn source_memory_snapshot(inputs: &[CompactionInputRecordV3]) -> CognitiveSnapshot {
    let mut heads = BTreeMap::<StableId, MemoryRecord>::new();
    for input in inputs {
        heads
            .entry(input.record.record_id.clone())
            .and_modify(|record| {
                if input.record.revision > record.revision {
                    *record = input.record.clone();
                }
            })
            .or_insert_with(|| input.record.clone());
    }
    build_snapshot(generation(21), heads.into_values().collect())
        .unwrap_or_else(|error| panic!("valid source memory snapshot: {error}"))
}

fn build(
    policy: &CompactionPolicyV3,
    inputs: Vec<CompactionInputRecordV3>,
) -> Result<QualifiedCompactionCandidateV3, QualifiedCompactionError> {
    let snapshot = snapshot_key();
    let source_memory_snapshot = source_memory_snapshot(&inputs);
    let semantic = semantic_payload(&snapshot, &source_memory_snapshot);
    let (trusted_tokenizer, _) = tokenizer();
    build_qualified_candidate(
        snapshot,
        &source_memory_snapshot,
        generation(2),
        Some(digest("predecessor-checkpoint")),
        policy,
        &semantic,
        &trusted_tokenizer,
        inputs,
    )
}

fn evaluator() -> (TrustedCompactionEvaluatorV1, SigningKey) {
    let signing_key = SigningKey::from_bytes(&[7_u8; 32]);
    let evaluator = TrustedCompactionEvaluatorV1 {
        evaluator_id: id("evaluator:independent"),
        implementation_digest: digest("evaluator-implementation"),
        attestation_digest: digest("attestation"),
        verifying_key: signing_key.verifying_key().to_bytes(),
    };
    (evaluator, signing_key)
}

fn signed_qualification(
    candidate: &QualifiedCompactionCandidateV3,
    evaluator: &TrustedCompactionEvaluatorV1,
    signing_key: &SigningKey,
) -> CompactionQualificationV3 {
    let mut qualification = CompactionQualificationV3 {
        tokenizer_implementation_digest: candidate.policy.tokenizer_implementation_digest,
        tokenizer_attestation_digest: candidate.tokenizer_attestation_digest,
        tokenizer_key_digest: candidate.tokenizer_key_digest,
        evaluator_id: evaluator.evaluator_id.clone(),
        evaluator_implementation_digest: evaluator.implementation_digest,
        evaluation_artifact_digest: digest("evaluation-artifact"),
        attestation_digest: evaluator.attestation_digest,
        retained_query_suite_digest: digest("queries"),
        reconstruction_obligation_digest: digest("reconstruction"),
        contradiction_holdout_digest: digest("contradictions"),
        retained_queries_passed: true,
        reconstruction_passed: true,
        contradictions_preserved: true,
        deletion_non_resurrection_passed: true,
        signature: [0_u8; 64],
    };
    qualification.signature = signing_key
        .sign(&qualification.signing_bytes(candidate.candidate_digest()))
        .to_bytes();
    qualification
}

