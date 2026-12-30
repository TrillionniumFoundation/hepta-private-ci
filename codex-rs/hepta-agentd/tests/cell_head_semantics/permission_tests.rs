use super::*;

fn load_with_signature(
    fixture: &mut SemanticFixture,
    signed: &SignedArtifactSelectionV1,
    now: u64,
) -> Result<LoadedCellHeadSemanticRecordV1, CellHeadSemanticErrorV1> {
    let view = fixture.artifacts.current_artifact_view_v2(&signed.artifact_id, now).fixture();
    let files = fixture.publication.files_for_payload_at(&fixture.artifacts,
        &signed.artifact_id, view.manifest().manifest.bytes_digest, now);
    LoadedCellHeadSemanticRecordV1::load(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, signed), files, now)
}

#[test]
fn publication_ack_cannot_replace_an_independent_valid_selection() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let signed = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 400);
    let mut invalid = signed.clone();
    invalid.signature[0] ^= 1;
    assert!(matches!(load_with_signature(&mut fixture, &invalid, /*now*/ 50),
        Err(CellHeadSemanticErrorV1::Selection(ArtifactSelectionError::InvalidSignature))));
    let mut loaded = load_with_signature(&mut fixture, &signed, /*now*/ 50).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    assert!(fixture.resolve(&mut loaded, RECORD, &batch).is_ok());
    pretty_assertions::assert_eq!(loaded.authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn expired_selection_and_changed_revocation_trust_close_the_cached_resolver() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut expired = fixture.load_record(RECORD).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    let short = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 50);
    assert!(matches!(expired.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &short), &batch, /*now*/ 51),
        Err(CellHeadSemanticErrorV1::Selection(ArtifactSelectionError::SelectionContext))));
    assert!(matches!(expired.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &short), &batch, /*now*/ 51),
        Err(CellHeadSemanticErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));

    let mut loaded = fixture.load_record(RECORD).fixture();
    let signed = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 400);
    let mut trust = fixture.selection.trust.clone();
    trust.selectors[0].revoked_at = Some(51);
    let revoked = ArtifactSelectionVerifierV1::new(trust, &fixture.publication.config.trust).fixture();
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&revoked, &signed), &batch, /*now*/ 51),
        Err(CellHeadSemanticErrorV1::Binding("selection trust changed; reload required"))));
    let view = fixture.artifacts.current_artifact_view_v2(&id(RECORD), /*now*/ 51).fixture();
    let files = fixture.publication.files_for_payload_at(&fixture.artifacts,
        &id(RECORD), view.manifest().manifest.bytes_digest, /*now*/ 51);
    assert!(matches!(LoadedCellHeadSemanticRecordV1::load(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&revoked, &signed), files, /*now*/ 51),
        Err(CellHeadSemanticErrorV1::Selection(ArtifactSelectionError::SelectorRevoked))));
}

#[test]
fn withdrawn_head_source_rejects_use_but_preserves_the_real_publication_ack() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    let request = fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    let signed = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 400);
    cell_support::withdraw(&mut fixture.artifacts);
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &signed), &batch, /*now*/ 51),
        Err(CellHeadSemanticErrorV1::Owner(_))));
    assert!(fixture.artifacts.acknowledged_publication_receipt(&request).fixture().is_some());
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &signed), &batch, /*now*/ 51),
        Err(CellHeadSemanticErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
}

#[test]
fn record_expiry_is_checked_at_use_even_with_a_still_valid_selection() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    let signed = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 600);
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &signed), &batch, /*now*/ 501),
        Err(CellHeadSemanticErrorV1::Owner(_))));
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &signed), &batch, /*now*/ 501),
        Err(CellHeadSemanticErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
}
