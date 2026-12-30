use super::*;

fn actual_batch(
    encoder: Digest32,
    generation: codex_hepta_types::Generation,
    cell: codex_hepta_types::StableId,
    input: Vec<i64>,
) -> SharedFeatureBatchV1 {
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, cell_support::Echo).fixture();
    owner.encode_for_cells(&SharedEncoderRequestV1 {
        request_id: id("request:semantic-projection"), generation, encoder_digest: encoder,
        input_digest: canonical_shared_encoder_input_digest_v1(&input),
        input_features_q24: input,
    }, &[cell]).fixture()
}

#[test]
fn genuine_wrong_generation_encoder_cell_or_width_batches_are_rejected() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let head = fixture.candidate.head();
    let batches = [
        actual_batch(head.encoder_digest(), codex_hepta_types::Generation::new(7).fixture(), head.cell_id().clone(), vec![Q / 2]),
        actual_batch(digest("fixture:other-encoder"), head.generation(), head.cell_id().clone(), vec![Q / 2]),
        actual_batch(head.encoder_digest(), head.generation(), id("cell:other"), vec![Q / 2]),
        actual_batch(head.encoder_digest(), head.generation(), head.cell_id().clone(), vec![Q / 2, Q / 2]),
    ];
    for batch in batches {
        let mut loaded = fixture.load_record(RECORD).fixture();
        assert!(matches!(fixture.resolve(&mut loaded, RECORD, &batch),
            Err(CellHeadSemanticErrorV1::Binding("actual feature projection"))));
        let valid = cell_support::batch(fixture.candidate.head());
        assert!(matches!(fixture.resolve(&mut loaded, RECORD, &valid),
            Err(CellHeadSemanticErrorV1::Pin(PinnedCandidateLoadError::Unavailable))));
    }
}

#[test]
fn a_legal_bundle_cas_advance_invalidates_the_old_record_and_false_component_pins_fail() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let reference = fixture.bundles.current().fixture().head.artifact.clone();
    let successor = fixture.successor_bundle(reference.clone());
    fixture.bundles.append(fixture.bundles.head_digest(), successor).fixture();
    let batch = cell_support::batch(fixture.candidate.head());
    assert!(matches!(fixture.resolve(&mut loaded, RECORD, &batch),
        Err(CellHeadSemanticErrorV1::Binding("current record differs"))));
    let refreshed = fixture.declare().fixture();
    assert_ne!(record.payload(), refreshed.payload());
    pretty_assertions::assert_eq!(record.contract(), refreshed.contract());

    let mut false_reference = fixture.successor_bundle(reference);
    false_reference.adapter.mode = CellComponentModeV1::Reinitialized;
    false_reference.adapter.source_artifact_digest = None;
    false_reference.adapter.artifact.content_digest = digest("fixture:not-the-stored-adapter");
    semantic_support::reseal(&mut false_reference);
    fixture.bundles.append(fixture.bundles.head_digest(), false_reference).fixture();
    assert!(matches!(fixture.declare(),
        Err(CellHeadSemanticErrorV1::Binding("bundle component readback"))));
    pretty_assertions::assert_eq!(fixture.artifacts.registry().records().len(), 4);
}

#[test]
fn a_different_valid_bundle_scope_does_not_satisfy_the_selected_record() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    fixture.publish_record(&record, RECORD);
    let mut loaded = fixture.load_record(RECORD).fixture();
    let mut other = CellParameterBundleOwnerV1::new(digest("fixture:other-scope")).fixture();
    let mut bundle = fixture.bundles.current().fixture().clone();
    bundle.identity.scope_digest = other.scope_digest();
    bundle.seal().fixture();
    other.append(Digest32::ZERO, bundle).fixture();
    let signed = fixture.selection.sign(&fixture.artifacts, &id(RECORD), /*now*/ 50, /*expires_at*/ 400);
    let batch = cell_support::batch(fixture.candidate.head());
    assert!(matches!(loaded.declaration_for_features(&fixture.artifacts, &other,
        &mut fixture.head, (&fixture.selection.verifier, &signed), &batch, /*now*/ 50),
        Err(CellHeadSemanticErrorV1::Binding("current record differs"))));
}

#[test]
fn arbitrary_published_bytes_do_not_gain_a_semantic_capability_on_decode() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    let original = String::from_utf8(record.payload().to_vec()).fixture();
    let incorrect_generation = original.replace("\"head_generation\":8", "\"head_generation\":7");
    assert_ne!(incorrect_generation, original);
    let unknown = format!("{},\"unknown\":1}}", &original[..original.len() - 1]);
    let duplicate = format!("{},\"head_generation\":8}}", &original[..original.len() - 1]);
    let cases = [
        ("generation", incorrect_generation.into_bytes()),
        ("lambda", original.replace("\"lambda_q24\":16777216", "\"lambda_q24\":33554432").into_bytes()),
        ("unknown", unknown.into_bytes()),
        ("duplicate", duplicate.into_bytes()),
        ("noncanonical", format!("{original}\n").into_bytes()),
        ("oversize", vec![b' '; 16 * 1024 + 1]),
    ];
    for (case, payload) in cases {
        let artifact = format!("artifact:semantic-invalid-{case}");
        let request = fixture.record_request(&record, &artifact, payload);
        let before = fixture.artifacts.registry().records().len();
        assert!(matches!(record.publish(&mut fixture.artifacts, &fixture.bundles,
            &mut fixture.head, request.clone(), /*now*/ 50),
            Err(CellHeadSemanticErrorV1::Binding("publication bytes"))));
        pretty_assertions::assert_eq!(fixture.artifacts.registry().records().len(), before);
        // A real content publisher can publish these bytes. Its genuine ACK
        // and a genuine independent selection still do not prove their meaning.
        fixture.artifacts.publish(request).fixture();
        let error = fixture.load_record(&artifact);
        match case {
            "generation" | "lambda" => assert!(matches!(error,
                Err(CellHeadSemanticErrorV1::Binding("current record differs")))),
            "unknown" | "duplicate" => assert!(matches!(error,
                Err(CellHeadSemanticErrorV1::Encoding(_)))),
            "noncanonical" => assert!(matches!(error,
                Err(CellHeadSemanticErrorV1::Binding("canonical record")))),
            "oversize" => assert!(matches!(error,
                Err(CellHeadSemanticErrorV1::Binding("record load envelope")))),
            _ => panic!("unknown fixture case"),
        }
    }
}

#[test]
fn a_correctly_signed_manifest_cannot_change_the_record_normalization() {
    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let record = fixture.declare().fixture();
    let original = fixture.record_request(&record, RECORD, record.payload().to_vec());
    let mut manifest = original.admission.validated_manifest.manifest;
    manifest.normalization_digest = digest("fixture:different-units");
    let request = fixture.publication.request_payload_at(&fixture.artifacts, manifest,
        original.payload, support::PublicationAttempt {
            operation_id: id("publish:wrong-units"),
            registry_generation: codex_hepta_types::Generation::new(4).fixture(), now: 50,
        });
    assert!(matches!(record.publish(&mut fixture.artifacts, &fixture.bundles, &mut fixture.head,
        request, /*now*/ 50),
        Err(CellHeadSemanticErrorV1::Binding("semantic manifest binding"))));
    pretty_assertions::assert_eq!(fixture.artifacts.registry().records().len(), 3);
}
