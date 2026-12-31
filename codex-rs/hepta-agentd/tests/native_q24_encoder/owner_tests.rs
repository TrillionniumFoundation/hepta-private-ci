use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::AuthorityPosture;
use crate::{TestResult, cell_support, q24_artifacts::Q24Artifacts, selection_support::SelectionFixture};
use crate::q24_publication::{Q, LIVE_MS, milliseconds};

#[test]
fn actual_payloads_bind_the_complete_current_bundle_and_head() -> TestResult<()> {
    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let expected_base = fixture.base.clone();
    let expected_adapter = fixture.adapter.clone();
    let expected_encoder = native_q24_encoder_digest_v1(&expected_base, &expected_adapter)?;
    let head_digest = fixture.candidate.head().head_digest();
    let bundle = fixture.bundles.current().ok_or("current bundle")?.clone();
    let mut loaded = fixture.load()?;
    let actual = fixture.session(&mut loaded).material(milliseconds()?)?;
    std::assert_eq!(actual.base(), &expected_base);
    std::assert_eq!(actual.adapter(), &expected_adapter);
    std::assert_eq!(actual.binding().encoder_digest(), expected_encoder);
    std::assert_eq!(actual.binding().base_payload_digest(), expected_base.payload_digest());
    std::assert_eq!(actual.binding().adapter_payload_digest(), expected_adapter.payload_digest());
    std::assert_eq!(actual.binding().bundle_digest(), bundle.bundle_digest);
    std::assert_eq!(actual.binding().current_head_digest(), head_digest);
    std::assert_eq!(actual.binding().generation().get(), 8);
    std::assert_eq!(bundle.identity.generation.get(), 1);
    std::assert_eq!(actual.authority(), AuthorityPosture::DENY_ALL);
    Ok(())
}

#[test]
fn incomplete_shapes_roles_and_changed_numeric_payloads_do_not_alias() -> TestResult<()> {
    assert!(NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Base, /*input_width*/ 1025, /*output_width*/ 1, vec![Q; 1025], vec![0]).is_err());
    assert!(NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Base, /*input_width*/ 2, /*output_width*/ 1, vec![Q], vec![0]).is_err());
    assert!(NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Adapter, /*input_width*/ 1, /*output_width*/ 1, vec![9 * Q], vec![0]).is_err());
    let base = NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Base, /*input_width*/ 1, /*output_width*/ 1, vec![Q], vec![0])?;
    let adapter = NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Adapter, /*input_width*/ 1, /*output_width*/ 1, vec![Q], vec![0])?;
    let changed = NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Adapter, /*input_width*/ 1, /*output_width*/ 1, vec![Q], vec![1])?;
    assert_ne!(native_q24_encoder_digest_v1(&base, &adapter)?, native_q24_encoder_digest_v1(&base, &changed)?);
    assert!(native_q24_encoder_digest_v1(&adapter, &base).is_err());
    Ok(())
}

#[test]
fn swapped_actual_payloads_and_unselected_claims_are_rejected() -> TestResult<()> {
    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let now = milliseconds()?;
    let files_base = fixture.publication.files_for_payload_at(&fixture.artifacts,
        &fixture.base_manifest.manifest.artifact_id, fixture.base.payload_digest(), now);
    let files_adapter = fixture.publication.files_for_payload_at(&fixture.artifacts,
        &fixture.adapter_manifest.manifest.artifact_id, fixture.adapter.payload_digest(), now);
    assert!(matches!(LoadedNativeQ24EncoderV1::load(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, NativeQ24EncoderSelectionsV1 {
            base: (&fixture.selector.verifier, &fixture.base_selection),
            adapter: (&fixture.selector.verifier, &fixture.adapter_selection),
        }, files_adapter, files_base, now), Err(NativeQ24EncoderArtifactErrorV1::Pin(_))));
    fixture.base_selection.signature[0] ^= 1;
    assert!(fixture.load().is_err());
    Ok(())
}

#[test]
fn replaced_disk_tensor_never_replaces_the_pinned_numbers() -> TestResult<()> {
    for base in [true, false] {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let mut loaded = fixture.load()?;
        let original = fixture.session(&mut loaded).material(milliseconds()?)?;
        let manifest = if base { &fixture.base_manifest } else { &fixture.adapter_manifest };
        let path = fixture.publication.directory.path().join("payloads").join(format!(
            "{}-{}.bin", manifest.manifest.artifact_id, manifest.manifest.bytes_digest));
        std::fs::write(path, b"not the selected full parameter bytes")?;
        assert!(fixture.load().is_err());
        // Existing caches own the immutable earlier bytes. This is not a claim
        // that later file replacement poisons every already loaded allocation.
        let still_pinned = fixture.session(&mut loaded).material(milliseconds()?)?;
        std::assert_eq!(still_pinned, original);
    }
    Ok(())
}

#[test]
fn either_selection_expiry_closes_both_loaded_components() -> TestResult<()> {
    for base in [true, false] {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let now = milliseconds()?;
        let expiry = now + 60_000;
        if base { fixture.base_selection = fixture.selector.sign(&fixture.artifacts,
            &fixture.base_manifest.manifest.artifact_id, now, expiry); }
        else { fixture.adapter_selection = fixture.selector.sign(&fixture.artifacts,
            &fixture.adapter_manifest.manifest.artifact_id, now, expiry); }
        let mut loaded = fixture.load()?;
        // Controlled owner time after a real readback: the pure check cannot
        // borrow the earlier CURRENT read's time across an unrelated owner wait.
        {
            let mut session = fixture.session(&mut loaded);
            session.material(now)?;
            session.revalidate_readback(now)?;
            assert!(matches!(session.revalidate_readback(expiry + 1),
                Err(NativeQ24EncoderArtifactErrorV1::Selection(_))));
        }
        assert!(matches!(fixture.session(&mut loaded).material(now),
            Err(NativeQ24EncoderArtifactErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
    }
    Ok(())
}

#[test]
fn every_retained_component_rejects_expiry_after_real_current_readback() -> TestResult<()> {
    for component in 0..3 {
        let mut lifetimes = [LIVE_MS; 3];
        lifetimes[component] = 60_000;
        let mut fixture = Q24Artifacts::with_lifetimes(/*width*/ 1024, lifetimes)?;
        let now = milliseconds()?;
        let expiry = fixture.created_at + lifetimes[component];
        let mut loaded = fixture.load()?;
        {
            let mut session = fixture.session(&mut loaded);
            // A session has no retained view until an actual current read.
            assert!(session.revalidate_readback(now).is_err());
        }
        // The intentional no-readback error closed both caches.
        let mut loaded = fixture.load()?;
        {
            let mut session = fixture.session(&mut loaded);
            session.material(now)?;
            session.revalidate_readback(now)?;
            // Both selectors and writer/witness remain live. This specifically
            // includes the true head, not just the two numerical payloads.
            assert!(session.revalidate_readback(expiry + 1).is_err(), "{component}");
        }
        assert!(matches!(fixture.session(&mut loaded).material(now),
            Err(NativeQ24EncoderArtifactErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
    }
    Ok(())
}

#[test]
fn either_selector_rotation_requires_actual_new_trust_and_cold_load() -> TestResult<()> {
    for base in [true, false] {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let mut loaded = fixture.load()?;
        let mut rotated = SelectionFixture::rotated(&fixture.publication.config.trust);
        rotated.trust.selectors[0].expires_at = fixture.created_at + LIVE_MS;
        rotated.verifier = ArtifactSelectionVerifierV1::new(rotated.trust.clone(), &fixture.publication.config.trust)?;
        let now = milliseconds()?;
        let base_signed = rotated.sign(&fixture.artifacts, &fixture.base_manifest.manifest.artifact_id,
            now, fixture.created_at + LIVE_MS);
        let adapter_signed = rotated.sign(&fixture.artifacts, &fixture.adapter_manifest.manifest.artifact_id,
            now, fixture.created_at + LIVE_MS);
        let selection = NativeQ24EncoderSelectionsV1 {
            base: if base { (&rotated.verifier, &base_signed) }
                else { (&fixture.selector.verifier, &fixture.base_selection) },
            adapter: if base { (&fixture.selector.verifier, &fixture.adapter_selection) }
                else { (&rotated.verifier, &adapter_signed) },
        };
        assert!(matches!(loaded.session(&fixture.artifacts, &fixture.bundles, &mut fixture.head,
            selection).material(now), Err(NativeQ24EncoderArtifactErrorV1::Binding(
                "current selection trust changed; reload required"))));
        fixture.selector = rotated;
        fixture.base_selection = base_signed;
        fixture.adapter_selection = adapter_signed;
        let mut reloaded = fixture.load()?;
        std::assert_eq!(fixture.session(&mut reloaded).material(now)?.binding().encoder_digest(),
            native_q24_encoder_digest_v1(&fixture.base, &fixture.adapter)?);
    }
    Ok(())
}

#[test]
fn either_weight_or_head_dataset_withdrawal_closes_the_loaded_pair() -> TestResult<()> {
    for dataset in [cell_support::digest("fixture:base-dataset"),
        cell_support::digest("fixture:adapter-dataset"), cell_support::source().dataset_digest]
    {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let mut loaded = fixture.load()?;
        fixture.withdraw(dataset)?;
        assert!(fixture.session(&mut loaded).material(milliseconds()?).is_err());
        assert!(matches!(fixture.session(&mut loaded).material(milliseconds()?),
            Err(NativeQ24EncoderArtifactErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
    }
    Ok(())
}

#[test]
fn every_full_component_manifest_is_required_again_at_current_use() -> TestResult<()> {
    for component in 0..3 {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let mut loaded = fixture.load()?;
        let manifest = [&fixture.base_manifest, &fixture.adapter_manifest, &fixture.head_manifest][component];
        let path = fixture.publication.directory.path().join("manifests")
            .join(format!("{}.manifest-v2", manifest.manifest_digest));
        std::fs::remove_file(path)?;
        assert!(fixture.session(&mut loaded).material(milliseconds()?).is_err());
        assert!(matches!(fixture.session(&mut loaded).material(milliseconds()?),
            Err(NativeQ24EncoderArtifactErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
    }
    Ok(())
}

#[test]
fn an_actual_new_head_needs_new_current_selection_binding_and_generation() -> TestResult<()> {
    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let mut loaded = fixture.load()?;
    let old = fixture.session(&mut loaded).material(milliseconds()?)?;
    let old_contract = fixture.contract()?;
    fixture.advance_head()?;
    assert!(matches!(fixture.session(&mut loaded).material(milliseconds()?),
        Err(NativeQ24EncoderArtifactErrorV1::Binding("current bundle/head/selection changed"))));
    let mut next = fixture.load()?;
    let material = fixture.session(&mut next).material(milliseconds()?)?;
    std::assert_eq!(material.binding().generation().get(), 9);
    std::assert_eq!(material.base(), old.base());
    std::assert_eq!(material.adapter(), old.adapter());
    std::assert_eq!(material.binding().encoder_digest(), old.binding().encoder_digest());
    assert_ne!(material.binding().digest(), old.binding().digest());
    let new_contract = fixture.contract()?;
    std::assert_eq!(new_contract.generation.get(), 9);
    assert_ne!(new_contract.prior_digest, old_contract.prior_digest);
    std::assert_eq!(old_contract.generation.get(), 8);
    Ok(())
}
