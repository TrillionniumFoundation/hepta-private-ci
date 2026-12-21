use crate::source_fixture::*;
use crate::*;
use codex_hepta_head_candidate_research::HeadAdapterError;
use codex_hepta_head_candidate_research::decode_head_v1;
use codex_hepta_learning_artifacts::CellBundlePredecessorV1;
use codex_hepta_learning_artifacts::CellComponentModeV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdatePortV1;
use pretty_assertions::assert_eq;

#[test]
fn actual_publication_read_append_current_and_credit_survive_artifact_reopen() {
    let mut f = Fixture::new(None);
    let mut loaded = f.load();
    let source_bundle = f.bundles.current().unwrap().clone();
    let registry_before = f.service().registry().snapshot();
    let bundle_head_before = f.bundles.head_digest();
    let (association, candidate) = with_admitted_scalar_credit_v1(
        f.owners(),
        &mut loaded,
        f.operation(),
        NOW,
        |association, port| {
            let request = f.request(association, port);
            let outcome = port.propose(&request).unwrap();
            let CellUpdateOutcomeV1::Candidate(meta) = &outcome else {
                panic!("actual candidate required");
            };
            let candidate = port.candidate().unwrap().clone();
            assert_eq!(candidate.payload_digest(), meta.candidate_artifact_digest);
            assert_eq!(
                candidate.source_payload_digest(),
                association.source_payload_digest
            );
            assert_eq!(
                candidate.source_head_digest(),
                association.source_head_digest
            );
            assert_eq!(meta.base_bundle_digest, source_bundle.bundle_digest);
            let attempt = port.attempt().unwrap().clone();
            assert_eq!(attempt.credit_calls_attempted, 1);
            assert_eq!(port.propose(&request).unwrap(), outcome);
            assert_eq!(port.attempt(), Some(&attempt));
            println!("ADMITTED_SOURCE {association:?}");
            println!("ADMITTED_CREDIT_ATTEMPT {attempt:?}");
            (association.clone(), candidate)
        },
    )
    .unwrap();
    assert_eq!(association.bundle_owner_head, bundle_head_before);
    assert_eq!(
        association.source_payload_digest,
        f.head_manifest.manifest.bytes_digest
    );
    assert_eq!(
        association.source_manifest_digest,
        f.head_manifest.manifest_digest
    );
    assert!(!association.authority.grants_any());
    let decoded = decode_head_v1(candidate.payload(), candidate.payload_digest()).unwrap();
    let old = forward(&f.head);
    let new = forward(&decoded);
    assert_eq!(decoded.weights_q24()[0], 5 * Q / 4);
    assert_eq!(new.action_logits_q24.as_ref(), &[9 * Q / 8, -Q / 2]);
    assert_eq!(
        (new.value_q24, new.uncertainty_q24, new.abstain),
        (old.value_q24, old.uncertainty_q24, old.abstain)
    );
    assert_eq!(f.bundles.current(), Some(&source_bundle));
    assert_eq!(f.bundles.head_digest(), bundle_head_before);
    assert_eq!(f.service().registry().snapshot(), registry_before);
    f.reopen();
    let mut reread = f.load();
    let reopened = with_admitted_scalar_credit_v1(
        f.owners(),
        &mut reread,
        f.operation(),
        NOW,
        |receipt, port| {
            assert!(port.attempt().is_none()); // Artifact recovery is not attempt recovery.
            receipt.clone()
        },
    )
    .unwrap();
    assert_eq!(reopened, association);
    println!("ARTIFACT_OWNER_REOPENED {reopened:?}");
}

#[test]
fn actual_owner_objects_do_not_turn_other_scope_generation_or_bytes_into_a_source_head() {
    let mut f = Fixture::new(None);
    let mut loaded = f.load();
    let mut other_scope = f.scope.clone();
    other_scope.run_id = id("controlled.other.run");
    let mut operation = f.operation();
    operation.scope = &other_scope;
    let mut calls = 0;
    assert!(matches!(
        with_admitted_scalar_credit_v1(f.owners(), &mut loaded, operation, NOW, |_, _| {
            calls += 1;
        },),
        Err(SourceAdmissionErrorV1::Binding(_))
    ));
    assert_eq!(calls, 0);
    let parent = f.bundles.current().unwrap().clone();
    let mut child = parent.clone();
    child.bundle_id = id("controlled.bundle.2");
    child.identity.child_id = id("controlled.child.2");
    child.identity.generation = generation(2);
    child.parent_predecessor = Some(CellBundlePredecessorV1 {
        bundle_id: parent.bundle_id.clone(),
        bundle_digest: parent.bundle_digest,
        generation: parent.identity.generation,
        lineage_digest: parent.identity.lineage_digest,
    });
    for component in [&mut child.adapter, &mut child.head] {
        component.mode = CellComponentModeV1::Cloned;
        component.source_artifact_digest = Some(component.artifact.content_digest);
    }
    child.seal().unwrap();
    f.bundles.append(f.bundles.head_digest(), child).unwrap();
    assert!(matches!(
        with_admitted_scalar_credit_v1(f.owners(), &mut loaded, f.operation(), NOW, |_, _| {
            calls += 1;
        },),
        Err(SourceAdmissionErrorV1::Binding(_))
    ));
    assert_eq!(calls, 0);
    // CAS stores ordinary bytes; the strict decoder establishes HEPTACH1 meaning.
    let wrong_format = Fixture::new(Some(b"controlled.non-head.bytes".to_vec()));
    let mut loaded = wrong_format.load();
    assert!(matches!(
        with_admitted_scalar_credit_v1(
            wrong_format.owners(),
            &mut loaded,
            wrong_format.operation(),
            NOW,
            |_, _| {
                calls += 1;
            },
        ),
        Err(SourceAdmissionErrorV1::Head(
            HeadAdapterError::PayloadVersion
        ))
    ));
    assert_eq!(calls, 0);
}

#[test]
fn expired_current_stops_consumption_and_keeps_existing_consumer_closed() {
    let f = Fixture::new(None);
    let mut loaded = f.load();
    let mut calls = 0;
    assert!(matches!(
        with_admitted_scalar_credit_v1(f.owners(), &mut loaded, f.operation(), 1001, |_, _| {
            calls += 1;
        },),
        Err(SourceAdmissionErrorV1::Current(_))
    ));
    assert_eq!(calls, 0);
    assert!(matches!(
        with_admitted_scalar_credit_v1(f.owners(), &mut loaded, f.operation(), NOW, |_, _| {
            calls += 1;
        },),
        Err(SourceAdmissionErrorV1::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert_eq!(calls, 0);
}
