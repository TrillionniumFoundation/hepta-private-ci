use super::*;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct CountingEcho(Arc<AtomicUsize>);

impl SharedEncoderDriver for CountingEcho {
    fn encode(&mut self, request: &SharedEncoderRequestV1) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        cell_support::Echo.encode(request)
    }
}

#[test]
fn an_old_encoder_owner_cannot_retag_outputs_and_a_new_owner_really_calls_its_driver() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let input = vec![Q / 2];
    let request = SharedEncoderRequestV1 {
        request_id: id("request:current-generation"), generation: record.contract().generation,
        encoder_digest: record.contract().encoder_digest,
        input_digest: canonical_shared_encoder_input_digest_v1(&input), input_features_q24: input,
    };
    let old_calls = Arc::new(AtomicUsize::new(0));
    let mut old = SharedEncoderOwnerV1::new(request.encoder_digest,
        codex_hepta_types::Generation::new(7).fixture(), CountingEcho(Arc::clone(&old_calls))).fixture();
    let old_request = SharedEncoderRequestV1 { generation: old.generation(), ..request.clone() };
    let cells = std::slice::from_ref(fixture.candidate.head().cell_id());
    let old_batch = old.encode_for_cells(&old_request, cells).fixture();
    pretty_assertions::assert_eq!(old_calls.load(Ordering::SeqCst), 1);
    pretty_assertions::assert_eq!(old.encode_for_cells(&request, cells), Err(SharedEncoderError::GenerationMismatch));
    pretty_assertions::assert_eq!(old_calls.load(Ordering::SeqCst), 1);

    let new_calls = Arc::new(AtomicUsize::new(0));
    let mut new = SharedEncoderOwnerV1::new(request.encoder_digest, request.generation,
        CountingEcho(Arc::clone(&new_calls))).fixture();
    let batch = new.encode_for_cells(&request, cells).fixture();
    pretty_assertions::assert_eq!(new_calls.load(Ordering::SeqCst), 1);
    pretty_assertions::assert_eq!(old_batch.generation().get(), 7);
    pretty_assertions::assert_eq!(old.generation().get(), 7);
    pretty_assertions::assert_eq!(batch.generation().get(), 8);
    pretty_assertions::assert_eq!(batch.encoder_digest(), record.contract().encoder_digest);
    pretty_assertions::assert_eq!(old_batch.feature_vector_q24(), batch.feature_vector_q24());
    let mut rejected = fixture.load_record(RECORD).fixture();
    assert!(matches!(fixture.resolve(&mut rejected, RECORD, &old_batch),
        Err(CellHeadSemanticErrorV1::Binding("actual feature projection"))));
    let mut accepted = fixture.load_record(RECORD).fixture();
    assert!(fixture.resolve(&mut accepted, RECORD, &batch).is_ok());
}

#[test]
fn lambda_bounds_and_a_solver_lambda_different_from_the_actual_pinned_prior_are_rejected() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    for lambda in [0, -1, MAX_CELL_HEAD_Q24_V1 + 1] {
        assert!(matches!(PreparedCellHeadSemanticRecordV1::declare(&fixture.artifacts,
            &fixture.bundles, &mut fixture.head, id("fixture:producer"),
            fixture.candidate.declaration().contract.action_ids.clone(), lambda, /*now*/ 50),
            Err(CellHeadSemanticErrorV1::Prior(AnchoredHeadRidgeErrorV1::InvalidPrior))));
    }
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    let declaration = fixture.resolve(&mut loaded, RECORD, &batch).fixture();
    let statistics = HeadStatisticsV1::from_rows(declaration.contract.clone(), &[
        HeadTrainingRowV1 { sample_id: digest("fixture:lambda-check"),
            features_q24: batch.feature_vector_q24().to_vec(), targets_q24: vec![Q, 0] },
    ]).fixture();
    assert!(matches!(propose_cell_head_ridge_v1(fixture.candidate.head(), &declaration,
        &statistics, 2 * Q, 8 * Q as u64),
        Err(CellHeadRidgeErrorV1::Ridge(AnchoredHeadRidgeErrorV1::ContractMismatch))));
    // A deliberately chosen valid lambda is allowed only as a different
    // explicit record/contract. It never changes an already selected record.
    let changed = PreparedCellHeadSemanticRecordV1::declare(&fixture.artifacts,
        &fixture.bundles, &mut fixture.head, id("fixture:producer"),
        declaration.contract.action_ids, 2 * Q, /*now*/ 50).fixture();
    assert_ne!(changed.payload(), record.payload());
    assert_ne!(changed.contract().prior_digest, record.contract().prior_digest);
}

#[test]
fn selector_rotation_requires_a_new_cold_load_under_the_actual_new_trust() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let rotated = selection_support::SelectionFixture::rotated(&fixture.publication.config.trust);
    let signed = rotated.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 400);
    let batch = cell_support::batch(fixture.candidate.head());
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&rotated.verifier, &signed), &batch, /*now*/ 50),
        Err(CellHeadSemanticErrorV1::Binding("selection trust changed; reload required"))));
    let view = fixture.artifacts.current_artifact_view_v2(&id(RECORD), /*now*/ 50).fixture();
    let files = fixture.publication.files_for_payload(&fixture.artifacts,
        &id(RECORD), view.manifest().manifest.bytes_digest);
    let mut reloaded = LoadedCellHeadSemanticRecordV1::load(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&rotated.verifier, &signed), files, /*now*/ 50).fixture();
    let declaration = reloaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&rotated.verifier, &signed), &batch, /*now*/ 50).fixture();
    pretty_assertions::assert_eq!(declaration.contract, *record.contract());
}

#[test]
fn an_old_current_selection_is_not_reused_after_an_actual_registry_append() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let signed = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 400);
    fixture.publish_record(&record, "artifact:another-semantic-record");
    let batch = cell_support::batch(fixture.candidate.head());
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &fixture.bundles,
        &mut fixture.head, (&fixture.selection.verifier, &signed), &batch, /*now*/ 50),
        Err(CellHeadSemanticErrorV1::Selection(ArtifactSelectionError::CurrentHeadMismatch))));
    let mut reloaded = fixture.load_record(RECORD).fixture();
    assert!(fixture.resolve(&mut reloaded, RECORD, &batch).is_ok());
}

#[test]
fn loss_of_any_component_or_semantic_full_manifest_is_detected_after_loading() {
    for target in ["base", "adapter", "head", "semantic"] {
        let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
        let record = fixture.declare().fixture();
        fixture.publish_record(&record, RECORD);
        let mut loaded = fixture.load_record(RECORD).fixture();
        let bundle = fixture.bundles.current().fixture();
        let manifest_digest = match target {
            "base" => bundle.shared_base.manifest_digest,
            "adapter" => bundle.adapter.artifact.manifest_digest,
            "head" => bundle.head.artifact.manifest_digest,
            "semantic" => fixture.artifacts.current_artifact_view_v2(&id(RECORD), /*now*/ 50)
                .fixture().manifest().manifest_digest,
            _ => panic!("unknown component"),
        };
        let body = fixture.publication.directory.path().join("manifests")
            .join(format!("{manifest_digest}.manifest-v2"));
        std::fs::remove_file(body).fixture();
        let batch = cell_support::batch(fixture.candidate.head());
        assert!(matches!(fixture.resolve(&mut loaded, RECORD, &batch),
            Err(CellHeadSemanticErrorV1::Owner(_)) | Err(CellHeadSemanticErrorV1::Head(_))));
        assert!(matches!(fixture.resolve(&mut loaded, RECORD, &batch),
            Err(CellHeadSemanticErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
    }
}

#[test]
fn replaced_payload_bytes_never_replace_the_loaded_meaning_and_cold_load_fails() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let original = String::from_utf8(record.payload().to_vec()).fixture();
    let changed = original.replace("\"head_generation\":8", "\"head_generation\":7");
    assert_ne!(original, changed);
    let payload = fixture.publication.directory.path().join("payloads")
        .join(format!("{RECORD}-{}.bin", Digest32::of_bytes(record.payload())));
    std::fs::write(payload, changed.as_bytes()).fixture();
    assert!(matches!(fixture.load_record(RECORD), Err(CellHeadSemanticErrorV1::Pin(_))));
    // The existing cache contract retains exact previously checked bytes. A
    // disk replacement cannot mutate that decoded value; it is not reloaded.
    // Fresh CURRENT/full manifests/permissions remain mandatory at each use.
    let batch = cell_support::batch(fixture.candidate.head());
    let declaration = fixture.resolve(&mut loaded, RECORD, &batch).fixture();
    pretty_assertions::assert_eq!(declaration.semantic_owner_record_digest, Digest32::of_bytes(record.payload()));
    pretty_assertions::assert_eq!(declaration.contract, *record.contract());
}
