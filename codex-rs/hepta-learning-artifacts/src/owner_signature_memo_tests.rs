use super::*;

use std::cell::Cell;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use pretty_assertions::assert_eq;

use crate::test_support::FixtureValue;

fn signed(key: &SigningKey, message: Vec<u8>) -> SignatureInput {
    SignatureInput {
        verifying_key: key.verifying_key().to_bytes(),
        signature: key.sign(&message).to_bytes(),
        message,
    }
}

fn counted(
    memo: &SignatureVerificationMemo,
    input: SignatureInput,
    calls: &Cell<usize>,
) -> Result<(), ArtifactOwnerHostError> {
    memo.verify_with(input, |input| {
        calls.set(calls.get() + 1);
        super::super::verify_signature(&input.verifying_key, &input.message, &input.signature)
    })
}

#[test]
fn strict_signature_memo_reuses_only_the_complete_successful_input() {
    let memo = SignatureVerificationMemo::default();
    let key = SigningKey::from_bytes(&[7; 32]);
    let input = signed(&key, b"first".to_vec());
    let calls = Cell::new(0);
    counted(&memo, input.clone(), &calls).fixture("strict initial check");
    counted(&memo, input.clone(), &calls).fixture("exact reuse");
    assert_eq!(calls.get(), 1);
    let changed = signed(&key, b"second".to_vec());
    counted(&memo, changed, &calls).fixture("new valid message");
    assert_eq!(calls.get(), 2);

    let mut changed_message = input.clone();
    changed_message.message.push(b'!');
    assert!(counted(&memo, changed_message.clone(), &calls).is_err());
    assert!(counted(&memo, changed_message, &calls).is_err());
    let mut changed_key = input.clone();
    changed_key.verifying_key = SigningKey::from_bytes(&[8; 32]).verifying_key().to_bytes();
    assert!(counted(&memo, changed_key, &calls).is_err());
    let mut changed_signature = input.clone();
    changed_signature.signature[0] ^= 1;
    assert!(counted(&memo, changed_signature, &calls).is_err());
    assert_eq!(calls.get(), 6);
    counted(&memo, input, &calls).fixture("original still reusable");
    assert_eq!(calls.get(), 6);
    assert_eq!(memo.verified.lock().fixture("memo lock").len(), 2);
}

#[test]
fn strict_signature_memo_busy_or_oversized_inputs_take_the_original_check() {
    let memo = SignatureVerificationMemo::default();
    let key = SigningKey::from_bytes(&[7; 32]);
    let input = signed(&key, b"busy".to_vec());
    let calls = Cell::new(0);
    let guard = memo.verified.lock().fixture("hold memo lock");
    counted(&memo, input.clone(), &calls).fixture("busy cache fallback");
    assert_eq!(calls.get(), 1);
    assert!(guard.is_empty());
    drop(guard);
    counted(&memo, input.clone(), &calls).fixture("insert after contention");
    counted(&memo, input, &calls).fixture("subsequent reuse");
    assert_eq!(calls.get(), 2);

    let oversized = signed(&key, vec![b'x'; MAX_SMALL_RECORD_BYTES - 96 + 1]);
    counted(&memo, oversized.clone(), &calls).fixture("oversized strict check");
    counted(&memo, oversized, &calls).fixture("oversized checked again");
    assert_eq!(calls.get(), 4);
    assert_eq!(memo.verified.lock().fixture("memo lock").len(), 1);
}

#[test]
fn strict_signature_memo_capacity_falls_back_without_new_rejection() {
    let memo = SignatureVerificationMemo::default();
    let key = SigningKey::from_bytes(&[7; 32]);
    let calls = Cell::new(0);
    for index in 0..MAX_HEAD_RECORDS {
        counted(
            &memo,
            signed(&key, format!("entry-{index}").into_bytes()),
            &calls,
        )
        .fixture("verified bounded entry");
    }
    assert_eq!(
        memo.verified.lock().fixture("memo lock").len(),
        MAX_HEAD_RECORDS
    );
    let overflow = signed(&key, b"uncached-but-valid".to_vec());
    counted(&memo, overflow.clone(), &calls).fixture("full cache fallback");
    counted(&memo, overflow, &calls).fixture("full cache repeats strict check");
    assert_eq!(calls.get(), MAX_HEAD_RECORDS + 2);
    counted(&memo, signed(&key, b"entry-0".to_vec()), &calls).fixture("retained exact input");
    assert_eq!(calls.get(), MAX_HEAD_RECORDS + 2);
    assert_eq!(
        memo.verified.lock().fixture("memo lock").len(),
        MAX_HEAD_RECORDS
    );
}
