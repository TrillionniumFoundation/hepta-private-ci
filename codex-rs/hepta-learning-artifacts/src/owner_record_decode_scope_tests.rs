use std::cell::Cell;

use super::super::ArtifactPublicationPhaseV1;
use super::super::ArtifactRevocationBindingV2;
use super::super::AuthorityPosture;
use super::super::Digest32;
use super::super::Generation;
use super::super::RegistryHeadWitnessV1;
use super::super::StableId;
use super::super::decode_checkpoint_uncached;
use super::super::decode_signed_head_uncached;
use super::super::encode_checkpoint;
use super::super::encode_signed_head;
use super::super::push_id;
use super::*;
use crate::StateChange;

fn id(value: &str) -> Result<StableId, ArtifactOwnerHostError> {
    StableId::new(value.to_owned()).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)
}

fn checkpoint(
    operation: &str,
) -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError> {
    Ok(ArtifactOwnerPublicationCheckpointV1 {
        revocation: None,
        operation_id: id(operation)?,
        phase: ArtifactPublicationPhaseV1::Prepared,
        intent_digest: Digest32::from_array([1; 32]),
        admission_digest: Digest32::from_array([2; 32]),
        withdrawal_scope_digest: Digest32::from_array([3; 32]),
        withdrawal_head_digest: Digest32::from_array([4; 32]),
        expected_registry_predecessor_head: Digest32::from_array([5; 32]),
        state_digest: Digest32::from_array([6; 32]),
        original_writer_lease_digest: Digest32::from_array([7; 32]),
        registry_receipt: None,
        witness_receipt: None,
        acknowledged_at: None,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn head() -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
    Ok(SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: Digest32::from_array([3; 32]),
        binding: Digest32::from_array([4; 32]),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("decode-registry")?,
            generation: Generation::new(1)
                .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
            head_digest: Digest32::from_array([5; 32]),
            predecessor_head_digest: Digest32::from_array([6; 32]),
            authority_epoch: 1,
            signer_id: id("decode-signer")?,
            signing_key_digest: Digest32::from_array([7; 32]),
            issued_at: 1,
            expires_at: 2,
        },
        // This is inert codec data, not a verified or authorized head.
        signature: [8; 64],
    })
}

fn revocation_checkpoint() -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError> {
    let mut value = checkpoint("decode-revocation")?;
    let binding = ArtifactRevocationBindingV2 {
        change: StateChange {
            event_id: value.operation_id.clone(),
            artifact_id: id("decode-artifact")?,
            evaluator_id: id("decode-evaluator")?,
            reason_digest: Digest32::from_array([8; 32]),
        },
        signed_head_digest: Digest32::from_array([9; 32]),
    };
    let mut intent = b"hepta.learning-artifacts.revocation-intent.v2".to_vec();
    push_id(&mut intent, &value.operation_id);
    intent.extend_from_slice(binding.encode_suffix().as_bytes());
    intent.extend_from_slice(value.withdrawal_scope_digest.as_array());
    intent.extend_from_slice(value.withdrawal_head_digest.as_array());
    intent.extend_from_slice(value.expected_registry_predecessor_head.as_array());
    value.intent_digest = Digest32::of_bytes(&intent);
    value.admission_digest = Digest32::ZERO;
    value.revocation = Some(binding);
    value.state_digest = Digest32::ZERO;
    value.state_digest = Digest32::of_parts(&[
        b"hepta.learning-artifacts.revocation-state.v2",
        &encode_checkpoint(&value),
    ]);
    Ok(value)
}

#[test]
fn exact_checkpoint_bytes_decode_once_and_return_owned_values() -> Result<(), ArtifactOwnerHostError>
{
    let expected = checkpoint("decode-one")?;
    let bytes = encode_checkpoint(&expected);
    let parses = Cell::new(0);
    with_artifact_record_decode_scope(|| {
        for _ in 0..3 {
            let mut value = decode_checkpoint(&bytes, || {
                parses.set(parses.get() + 1);
                decode_checkpoint_uncached(&bytes)
            })?;
            assert_eq!(value, expected);
            value.operation_id = id("caller-local-change")?;
            assert_ne!(value, expected);
        }
        assert_eq!(parses.get(), 1);
        assert_eq!(checkpoint_hit(&bytes), Some(expected.clone()));
        Ok::<(), ArtifactOwnerHostError>(())
    })?;
    assert_eq!(checkpoint_hit(&bytes), None);
    Ok::<(), ArtifactOwnerHostError>(())
}

#[test]
fn signed_head_bytes_are_inert_and_separate_from_checkpoints() -> Result<(), ArtifactOwnerHostError>
{
    let expected = head()?;
    let bytes = encode_signed_head(&expected);
    let parses = Cell::new(0);
    with_artifact_record_decode_scope(|| {
        for _ in 0..2 {
            assert_eq!(
                decode_head(&bytes, || {
                    parses.set(parses.get() + 1);
                    decode_signed_head_uncached(&bytes)
                })?,
                expected
            );
        }
        assert_eq!(parses.get(), 1);
        assert!(decode_checkpoint(&bytes, || decode_checkpoint_uncached(&bytes)).is_err());
        assert_eq!(checkpoint_hit(&bytes), None);
        assert_eq!(head_hit(&bytes), Some(expected.clone()));
        Ok::<(), ArtifactOwnerHostError>(())
    })
}

#[test]
fn changed_bytes_and_failed_decodes_do_not_reuse_prior_values() -> Result<(), ArtifactOwnerHostError>
{
    let first = checkpoint("decode-before")?;
    let second = checkpoint("decode-after")?;
    let first_bytes = encode_checkpoint(&first);
    let second_bytes = encode_checkpoint(&second);
    let failed = Cell::new(0);
    with_artifact_record_decode_scope(|| {
        assert_eq!(
            decode_checkpoint(&first_bytes, || decode_checkpoint_uncached(&first_bytes))?,
            first
        );
        assert_eq!(checkpoint_hit(&second_bytes), None);
        assert_eq!(
            decode_checkpoint(&second_bytes, || decode_checkpoint_uncached(&second_bytes))?,
            second
        );
        for _ in 0..2 {
            assert!(
                decode_checkpoint(b"\xff", || {
                    failed.set(failed.get() + 1);
                    decode_checkpoint_uncached(b"\xff")
                })
                .is_err()
            );
        }
        assert_eq!(failed.get(), 2);
        assert_eq!(checkpoint_hit(b"\xff"), None);
        Ok::<(), ArtifactOwnerHostError>(())
    })
}

#[test]
fn reads_outside_the_frame_reexecute_the_original_parser() -> Result<(), ArtifactOwnerHostError> {
    let bytes = encode_checkpoint(&checkpoint("decode-outside")?);
    let parses = Cell::new(0);
    for _ in 0..2 {
        decode_checkpoint(&bytes, || {
            parses.set(parses.get() + 1);
            decode_checkpoint_uncached(&bytes)
        })?;
    }
    assert_eq!(parses.get(), 2);
    assert_eq!(checkpoint_hit(&bytes), None);
    Ok::<(), ArtifactOwnerHostError>(())
}

#[test]
fn revocation_checkpoint_parsing_and_validation_are_never_retained()
-> Result<(), ArtifactOwnerHostError> {
    let value = revocation_checkpoint()?;
    let bytes = encode_checkpoint(&value);
    assert_eq!(decode_checkpoint_uncached(&bytes)?, value);
    let parses = Cell::new(0);
    with_artifact_record_decode_scope(|| {
        for _ in 0..2 {
            assert_eq!(
                decode_checkpoint(&bytes, || {
                    parses.set(parses.get() + 1);
                    decode_checkpoint_uncached(&bytes)
                })?,
                value
            );
        }
        assert_eq!(parses.get(), 2);
        assert_eq!(checkpoint_hit(&bytes), None);
        let mut invalid = value.clone();
        invalid.state_digest = Digest32::ZERO;
        let invalid_bytes = encode_checkpoint(&invalid);
        for _ in 0..2 {
            assert!(
                decode_checkpoint(&invalid_bytes, || decode_checkpoint_uncached(
                    &invalid_bytes
                ))
                .is_err()
            );
        }
        assert_eq!(checkpoint_hit(&invalid_bytes), None);
        Ok::<(), ArtifactOwnerHostError>(())
    })
}

#[test]
fn full_record_budget_falls_back_without_rejecting_valid_input()
-> Result<(), ArtifactOwnerHostError> {
    with_artifact_record_decode_scope(|| {
        for index in 0..MAX_RECORDS {
            let value = checkpoint(&format!("decode-{index}"))?;
            let bytes = encode_checkpoint(&value);
            assert_eq!(
                decode_checkpoint(&bytes, || decode_checkpoint_uncached(&bytes))?,
                value
            );
        }
        let value = checkpoint("decode-over-capacity")?;
        let bytes = encode_checkpoint(&value);
        let parses = Cell::new(0);
        for _ in 0..2 {
            assert_eq!(
                decode_checkpoint(&bytes, || {
                    parses.set(parses.get() + 1);
                    decode_checkpoint_uncached(&bytes)
                })?,
                value
            );
        }
        assert_eq!(parses.get(), 2);
        assert_eq!(checkpoint_hit(&bytes), None);
        Ok::<(), ArtifactOwnerHostError>(())
    })
}

#[test]
fn oversized_raw_key_is_not_retained() -> Result<(), ArtifactOwnerHostError> {
    let value = checkpoint("decode-oversized")?;
    let bytes = vec![0; MAX_INPUT_BYTES + 1];
    with_artifact_record_decode_scope(|| {
        retain_checkpoint(&bytes, &value);
        assert_eq!(checkpoint_hit(&bytes), None);
        let normal = encode_checkpoint(&value);
        assert_eq!(
            decode_checkpoint(&normal, || decode_checkpoint_uncached(&normal))?,
            value
        );
        Ok::<(), ArtifactOwnerHostError>(())
    })
}

#[test]
fn nested_scope_starts_empty_and_restores_parent_after_error() -> Result<(), ArtifactOwnerHostError>
{
    let bytes = encode_checkpoint(&checkpoint("decode-parent")?);
    with_artifact_record_decode_scope(|| {
        let expected = decode_checkpoint(&bytes, || decode_checkpoint_uncached(&bytes))?;
        let inner: Result<(), ArtifactOwnerHostError> = with_artifact_record_decode_scope(|| {
            assert_eq!(checkpoint_hit(&bytes), None);
            decode_checkpoint(&bytes, || decode_checkpoint_uncached(&bytes))?;
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        });
        assert!(inner.is_err());
        assert_eq!(checkpoint_hit(&bytes), Some(expected));
        Ok::<(), ArtifactOwnerHostError>(())
    })?;
    assert_eq!(checkpoint_hit(&bytes), None);
    Ok::<(), ArtifactOwnerHostError>(())
}

#[test]
fn scope_unwind_restores_parent_and_top_level_drop_clears_values()
-> Result<(), ArtifactOwnerHostError> {
    let bytes = encode_checkpoint(&checkpoint("decode-unwind")?);
    with_artifact_record_decode_scope(|| {
        let expected = decode_checkpoint(&bytes, || decode_checkpoint_uncached(&bytes))?;
        let panic = std::panic::catch_unwind(|| {
            with_artifact_record_decode_scope(|| {
                assert_eq!(checkpoint_hit(&bytes), None);
                panic!("controlled record decode scope unwind");
            });
        });
        assert!(panic.is_err());
        assert_eq!(checkpoint_hit(&bytes), Some(expected));
        Ok::<(), ArtifactOwnerHostError>(())
    })?;
    assert_eq!(checkpoint_hit(&bytes), None);
    Ok::<(), ArtifactOwnerHostError>(())
}

#[test]
fn a_scope_borrow_conflict_falls_back_to_the_original_parser() -> Result<(), ArtifactOwnerHostError>
{
    let bytes = encode_checkpoint(&checkpoint("decode-borrow")?);
    with_artifact_record_decode_scope(|| {
        ACTIVE.with(|active| {
            let held = active.borrow_mut();
            let value = decode_checkpoint(&bytes, || decode_checkpoint_uncached(&bytes))?;
            assert_eq!(value.operation_id, id("decode-borrow")?);
            drop(held);
            assert_eq!(checkpoint_hit(&bytes), None);
            Ok::<(), ArtifactOwnerHostError>(())
        })
    })
}
