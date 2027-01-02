//! Original signed registry + detached selector + immutable coordinator files.
//! These tests qualify refusals and retained reads, never a Gaussian adoption.

use pretty_assertions::assert_eq;

use crate::gaussian_parameter_material::GaussianParameterMaterialErrorV1;
use crate::gaussian_parameter_material::GaussianParameterMaterialV1;
use crate::gaussian_parameter_material::gaussian_parameter_material_semantics_v1;
use crate::gaussian_parameter_material::tests::synthetic_material;
use crate::gaussian_parameter_material::tests::synthetic_material_for_word;

use super::*;

fn gaussian_registry(dir: &Path, selector: &SigningKey, material: &[u8]) -> Result<Registry> {
    registry_with_payload(
        dir,
        selector,
        RegistryPayload {
            content_digest: Digest32::of_bytes(material),
            encoded_size_bytes: u64::try_from(material.len())?,
            compatibility_digest: gaussian_parameter_material_semantics_v1(),
        },
    )
}

fn inputs<'a>(
    material: &'a [u8],
    saved: &'a Saved,
    registry: &'a Registry,
    trust: &'a ledger::ActivatedLearningTrustV1,
) -> Result<GaussianRetainedAdoptionInputsV1<'a>> {
    Ok(GaussianRetainedAdoptionInputsV1 {
        material_bytes: material,
        original_owner: Some(GaussianRetainedOwnerEvidenceV1 {
            checkpoint: File::open(&saved.file)?,
            pins: saved.pins(registry, trust),
            ticket: &registry.ticket,
            selector_attestation: &saved.attestation,
        }),
    })
}

#[test]
fn gaussian_retained_read_refuses_adoption_and_reopens_exact_original_checkpoint() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let material = synthetic_material()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = gaussian_registry(dir.path(), &selector, &material)?;
    let saved = save(dir.path(), &registry, &trust, &selector, "gaussian-retain")?;
    let checkpoint_before = std::fs::read(&saved.file)?;
    let registry_before = std::fs::read(dir.path().join("registry"))?;
    let original = art::read_learning_iteration_snapshot(
        File::open(&saved.file)?,
        saved.pin,
        saved.scope.clone(),
    )?;
    let refusal = reject_gaussian_adoption_at_retained_selection_v1(
        inputs(&material, &saved, &registry, &trust)?,
        NOW,
    )?;
    assert_eq!(
        refusal.reason(),
        GaussianAdoptionRefusalReasonV1::GaussianUseEvidenceNotPresented
    );
    assert_eq!(refusal.wait(), art::RetainedUseWaitV1::NextTask);
    assert_eq!(refusal.checkpoint(), saved.pin);
    assert_eq!(refusal.material().as_bytes(), material);
    assert_eq!(refusal.material().shrink_word(), 1_u64 << 23);
    assert_eq!(
        refusal.retained_bundle(),
        original.snapshot().request.selected_bundle.digest()?
    );
    assert_eq!(
        refusal.original_selection(),
        registry
            .policy
            .verify(&registry.ticket, &registry.current, NOW)?
            .selection_digest()
    );
    drop(refusal);
    drop(original);
    // Reopening checks the independently retained original file pin and scope,
    // not a new pin calculated from a candidate-produced snapshot.
    let reopened = art::read_learning_iteration_snapshot(
        File::open(&saved.file)?,
        saved.pin,
        saved.scope.clone(),
    )?;
    assert_eq!(reopened.snapshot().head_digest, saved.pin.head_digest);
    assert_eq!(reopened.snapshot().receipts.len(), 5);
    assert_eq!(
        reopened.disposition(),
        art::LearningIterationDispositionV1::NoUpdate
    );
    assert_eq!(
        reopened.next_stage(),
        Some(art::LearningIterationStageV1::NextUse)
    );
    assert_eq!(
        reopened.next_task_bundle(),
        Some(&reopened.snapshot().request.selected_bundle)
    );
    assert_eq!(std::fs::read(&saved.file)?, checkpoint_before);
    assert_eq!(std::fs::read(dir.path().join("registry"))?, registry_before);
    Ok(())
}

#[test]
fn gaussian_changed_model_or_selection_claim_cannot_reuse_old_retention() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let material = synthetic_material()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = gaussian_registry(dir.path(), &selector, &material)?;
    let saved = save(
        dir.path(),
        &registry,
        &trust,
        &selector,
        "gaussian-no-substitution",
    )?;
    let before = std::fs::read(&saved.file)?;

    let new_word_material = synthetic_material_for_word((1_u64 << 23) + 1)?;
    let mut new_selection_claim = material.clone();
    new_selection_claim[192..224].copy_from_slice(digest("other-D5-selection").as_array());
    // Both candidates remain well-formed content. Neither has the original
    // selector's signature over its complete material digest.
    for changed in [new_word_material, new_selection_claim] {
        GaussianParameterMaterialV1::decode(&changed)?;
        assert!(matches!(
            reject_gaussian_adoption_at_retained_selection_v1(
                inputs(&changed, &saved, &registry, &trust)?,
                NOW,
            ),
            Err(GaussianRetainedAdoptionErrorV1::MaterialNotSelected)
        ));
        assert_eq!(std::fs::read(&saved.file)?, before);
    }
    // A full-model mutation with an unchanged tag is rejected independently
    // of the old selector signature, rather than compared by tag alone.
    let mut changed = material;
    changed[256 + 1_600] ^= 1;
    assert!(matches!(
        reject_gaussian_adoption_at_retained_selection_v1(
            inputs(&changed, &saved, &registry, &trust)?,
            NOW,
        ),
        Err(GaussianRetainedAdoptionErrorV1::Material(
            GaussianParameterMaterialErrorV1::ModelIdentity
        ))
    ));
    assert_eq!(std::fs::read(&saved.file)?, before);
    Ok(())
}

#[test]
fn gaussian_missing_owner_or_invalid_detached_selection_never_advances_iteration() -> Result<()> {
    let material = synthetic_material()?;
    assert!(matches!(
        reject_gaussian_adoption_at_retained_selection_v1(
            GaussianRetainedAdoptionInputsV1 {
                material_bytes: &material,
                original_owner: None,
            },
            NOW,
        ),
        Err(GaussianRetainedAdoptionErrorV1::MissingOriginalOwner)
    ));
    let dir = tempfile::tempdir()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = gaussian_registry(dir.path(), &selector, &material)?;
    let mut saved = save(
        dir.path(),
        &registry,
        &trust,
        &selector,
        "gaussian-missing-proof",
    )?;
    let before = std::fs::read(&saved.file)?;
    saved.attestation.signature[0] ^= 1;
    assert!(matches!(
        reject_gaussian_adoption_at_retained_selection_v1(
            inputs(&material, &saved, &registry, &trust)?,
            NOW,
        ),
        Err(GaussianRetainedAdoptionErrorV1::Original(
            RetainedSelectionErrorV1::Evidence(_)
        ))
    ));
    assert_eq!(std::fs::read(&saved.file)?, before);
    Ok(())
}

#[test]
fn gaussian_expired_or_wrong_owner_checkpoint_keeps_original_bytes() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let material = synthetic_material()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = gaussian_registry(dir.path(), &selector, &material)?;
    let mut saved = save(
        dir.path(),
        &registry,
        &trust,
        &selector,
        "gaussian-currentness",
    )?;
    let before = std::fs::read(&saved.file)?;
    assert!(matches!(
        reject_gaussian_adoption_at_retained_selection_v1(
            inputs(&material, &saved, &registry, &trust)?,
            90,
        ),
        Err(GaussianRetainedAdoptionErrorV1::Original(_))
    ));
    saved.pin.file_digest = digest("another-owner-checkpoint");
    assert!(matches!(
        reject_gaussian_adoption_at_retained_selection_v1(
            inputs(&material, &saved, &registry, &trust)?,
            NOW,
        ),
        Err(GaussianRetainedAdoptionErrorV1::Original(
            RetainedSelectionErrorV1::Checkpoint(_)
        ))
    ));
    assert_eq!(std::fs::read(&saved.file)?, before);
    Ok(())
}
