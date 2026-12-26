use super::*;

use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::super::TokenizationReceiptV1;

fn fixture() -> (CompactionInputRecordV2, TrustedTokenizerV1) {
    let key = SigningKey::from_bytes(&[19; 32]);
    let tokenizer = TrustedTokenizerV1 {
        tokenizer_digest: Digest32::of_bytes(b"parallel-validator-tokenizer"),
        implementation_digest: Digest32::of_bytes(b"parallel-validator-implementation"),
        attestation_digest: Digest32::of_bytes(b"parallel-validator-attestation"),
        verifying_key: key.verifying_key().to_bytes(),
    };
    let record = MemoryRecord {
        record_id: StableId::new("memory:parallel-validation").expect("fixture identity"),
        revision: Revision::new(1).expect("fixture revision"),
        kind: MemoryKind::Fact,
        content_digest: Digest32::of_bytes(b"parallel-validator-content"),
        predecessor_digest: None,
        citations: Vec::new(),
        state: RecordState::Live,
    };
    let mut receipt = TokenizationReceiptV1 {
        subject_digest: record.record_digest(),
        tokenizer_digest: tokenizer.tokenizer_digest,
        tokenizer_implementation_digest: tokenizer.implementation_digest,
        encoded_bytes: 64,
        token_count: 8,
        signature: [0; 64],
    };
    receipt.signature = key.sign(&receipt.signing_bytes()).to_bytes();
    let input = CompactionInputRecordV2 {
        record,
        retention_priority: 1,
        retention_reason_digest: Digest32::of_bytes(b"parallel-validator-reason"),
        encoded_bytes: 64,
        token_count: 8,
        tokenization_receipt: receipt,
    };
    (input, tokenizer)
}

#[test]
fn worker_counts_keep_original_strict_verifier_result() {
    let (input, tokenizer) = fixture();
    let inputs = vec![input; 128];
    let original = inputs
        .iter()
        .try_for_each(|input| input.validate(&tokenizer));
    assert_eq!(original, Ok(()));
    for workers in [0, 1, 2, MAX_VALIDATION_WORKERS, MAX_VALIDATION_WORKERS + 1] {
        assert_eq!(
            validate_with_workers(&inputs, &tokenizer, workers),
            original
        );
    }
    assert_eq!(validate_with_workers(&[], &tokenizer, 4), Ok(()));
}

#[test]
fn earlier_signature_failure_keeps_priority_over_a_later_fast_error() {
    let (input, tokenizer) = fixture();
    let mut inputs = vec![input; 128];
    inputs[6].tokenization_receipt.signature[0] ^= 0x80;
    inputs[INPUTS_PER_CHUNK].encoded_bytes = 0;
    let original = inputs
        .iter()
        .try_for_each(|input| input.validate(&tokenizer));
    assert_eq!(
        original,
        Err(QualifiedCompactionError::InvalidTokenizerSignature)
    );
    for workers in [1, 2, 4, MAX_VALIDATION_WORKERS] {
        assert_eq!(
            validate_with_workers(&inputs, &tokenizer, workers),
            original
        );
    }
}

#[test]
fn large_input_failure_keeps_original_field_and_input_order() {
    let (input, tokenizer) = fixture();
    let mut inputs = vec![input; MIN_PARALLEL_INPUTS];
    inputs[0].retention_reason_digest = Digest32::ZERO;
    inputs[INPUTS_PER_CHUNK].tokenization_receipt.signature[0] ^= 0x80;
    let original = inputs
        .iter()
        .try_for_each(|input| input.validate(&tokenizer));
    assert_eq!(
        original,
        Err(QualifiedCompactionError::EmptyDigest("retention_reason")),
    );
    assert_eq!(validate(&inputs, &tokenizer), original);
    assert_eq!(validate_with_workers(&inputs, &tokenizer, 4), original);
}
