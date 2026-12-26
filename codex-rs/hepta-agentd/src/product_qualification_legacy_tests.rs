//! Real same-file, signed historical-format readback. These regressions do not
//! claim current cohort authorization or a physical storage-fault reproduction.

use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use pretty_assertions::assert_eq;

use super::*;
use crate::OriginalProductQualificationErrorV1;

#[path = "product_qualification_legacy_fixture.rs"]
mod support;
use support::Flavor;
use support::LegacyFixture;

#[test]
fn historical_publication_reopens_original_bytes_without_current_cohort_authority() {
    let fixture = LegacyFixture::new(Flavor::Legacy);
    let path = fixture.current.directory.path().to_path_buf();
    let (mut fixture, source_before) = fixture.snapshot_sources();
    let mut owner = recover_publication(&path);
    let first = checked(fixture.readback(&mut owner));
    assert_eq!(first.decision(), &fixture.decision);
    assert_eq!(first.temporal_execution_digest(), fixture.execution_digest);
    assert_eq!(first.original_record(), fixture.record);
    assert_eq!(
        first.publication_digest(),
        Digest32::of_bytes(&fixture.record)
    );
    assert!(!first.authority().grants_any());
    assert_eq!(fixture.current.provider_calls, (1, 1));
    // The old key/signatures cannot be admitted through the current API.
    assert!(fixture.current.readback(&mut owner).is_err());
    assert!(fixture.current.publish(&mut owner).is_err());
    let (mut owner, before) = snapshot_publication(owner, &path);
    fixture.current.evidence.generator_plan.signature.fill(0);
    fixture.current.evidence.evaluator_bundle.signature.fill(0);
    fixture.current.context.generator.principal_id = id("discarded-legacy-caller-context");
    let (mut fixture, source_after) = fixture.snapshot_sources();
    assert_eq!(source_after, source_before);
    assert_eq!(checked(fixture.readback(&mut owner)), first);
    drop(owner);
    assert_eq!(publication_bytes(&path), before);
    let (mut fixture, source_after) = fixture.snapshot_sources();
    assert_eq!(source_after, source_before);
    let mut owner = recover_publication(&path);
    assert_eq!(checked(fixture.readback(&mut owner)), first);
    drop(owner);
    assert_eq!(publication_bytes(&path), before);
}

#[test]
fn historical_reader_revalidates_trust_and_never_falls_back_across_versions() {
    let fixture = LegacyFixture::new(Flavor::Legacy);
    let path = fixture.current.directory.path().to_path_buf();
    let (mut fixture, source_before) = fixture.snapshot_sources();
    let owner = recover_publication(&path);
    let (mut owner, before) = snapshot_publication(owner, &path);
    let original_verifier = fixture.current.verifier.clone();
    let mut revoked = fixture.current.trust.clone();
    revoked.signers[1].revoked_at = Some(clock() - 1);
    fixture.current.verifier = checked(LearningEvidenceVerifierV1::new(revoked));
    assert!(fixture.readback(&mut owner).is_err());
    fixture.current.verifier = original_verifier;
    assert_eq!(
        checked(fixture.readback(&mut owner)).original_record(),
        fixture.record
    );
    drop(owner);
    assert_eq!(publication_bytes(&path), before);
    let (_fixture, source_after) = fixture.snapshot_sources();
    assert_eq!(source_after, source_before);

    let fixture = LegacyFixture::new(Flavor::LegacyWrongVersion);
    let path = fixture.current.directory.path().to_path_buf();
    let (mut fixture, source_before) = fixture.snapshot_sources();
    let owner = recover_publication(&path);
    let (mut owner, before) = snapshot_publication(owner, &path);
    assert!(matches!(
        fixture.readback(&mut owner),
        Err(OriginalProductQualificationErrorV1::Binding(
            "legacy qualification record format"
        ))
    ));
    drop(owner);
    assert_eq!(publication_bytes(&path), before);
    let (_fixture, source_after) = fixture.snapshot_sources();
    assert_eq!(source_after, source_before);
}

#[test]
fn historical_execution_signature_and_current_cohort_bytes_remain_mandatory() {
    let fixture = LegacyFixture::new(Flavor::LegacyBadSignature);
    let path = fixture.current.directory.path().to_path_buf();
    let (mut fixture, source_before) = fixture.snapshot_sources();
    let owner = recover_publication(&path);
    let (mut owner, before) = snapshot_publication(owner, &path);
    assert!(fixture.readback(&mut owner).is_err());
    drop(owner);
    assert_eq!(publication_bytes(&path), before);
    let (_fixture, source_after) = fixture.snapshot_sources();
    assert_eq!(source_after, source_before);

    let fixture = LegacyFixture::new(Flavor::CurrentChangedCohort);
    let path = fixture.current.directory.path().to_path_buf();
    let (mut fixture, source_before) = fixture.snapshot_sources();
    let owner = recover_publication(&path);
    let (mut owner, before) = snapshot_publication(owner, &path);
    assert!(matches!(
        fixture.current.readback(&mut owner),
        Err(OriginalProductQualificationErrorV1::Binding(
            "conflicting complete qualification material"
        ))
    ));
    assert!(fixture.readback(&mut owner).is_err());
    drop(owner);
    assert_eq!(publication_bytes(&path), before);
    let (_fixture, source_after) = fixture.snapshot_sources();
    assert_eq!(source_after, source_before);
}
