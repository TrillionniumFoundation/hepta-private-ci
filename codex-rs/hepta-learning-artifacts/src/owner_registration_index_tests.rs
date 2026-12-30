//! Exact original Register locations are hints, never independent authority.
use super::*;
use crate::ArtifactEvent;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;

#[test]
fn owner_v2_registration_index_still_requires_exact_register_identity() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    publish_node(
        &mut owner,
        "a",
        /*generation*/ 1,
        vec![],
        vec![digest("a")],
    );
    publish_node(
        &mut owner,
        "b",
        /*generation*/ 1,
        vec![],
        vec![digest("b")],
    );
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 2,
        vec![id("a"), id("b")],
        vec![digest("a"), digest("b")],
    );
    let current = owner
        .current_registry_view(/*now*/ 20)
        .fixture("real CURRENT");
    let indexes = current
        .registry()
        .records()
        .iter()
        .enumerate()
        .filter_map(|(index, record)| match &record.event {
            ArtifactEvent::Register { manifest, .. } => Some((manifest.artifact_id.clone(), index)),
            ArtifactEvent::Quarantine(_) | ArtifactEvent::Revoke(_) => None,
        })
        .collect::<BTreeMap<_, _>>();
    let target_id = id("target");
    let correct = *indexes
        .get(&target_id)
        .fixture("actual registration location");
    assert_eq!(
        owner
            .host
            .read_current_manifest_record(&current, &target_id, correct)
            .fixture("indexed exact body")
            .intent
            .admission,
        target.admission
    );
    for wrong in [indexes[&id("a")], indexes[&id("b")], usize::MAX] {
        assert!(matches!(
            owner
                .host
                .read_current_manifest_record(&current, &target_id, wrong),
            Err(ArtifactOwnerHostError::ManifestRecordMismatch)
        ));
    }
    let view = owner
        .current_artifact_view_v2(&target_id, /*now*/ 20)
        .fixture("actual DAG uses correct indexes");
    assert_eq!(view.manifest(), &target.admission.validated_manifest);
}

#[test]
fn owner_v2_indexed_graph_rechecks_parent_body_and_original_ack_each_time() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let a = publish_node(
        &mut owner,
        "a",
        /*generation*/ 1,
        vec![],
        vec![digest("a")],
    );
    let b = publish_node(
        &mut owner,
        "b",
        /*generation*/ 1,
        vec![],
        vec![digest("b")],
    );
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 2,
        vec![id("a"), id("b")],
        vec![digest("a"), digest("b")],
    );
    owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("original graph");
    let path = body_path(&directory, &b);
    let original = fs::read(&path).fixture("original B body");
    fs::write(
        &path,
        fs::read(body_path(&directory, &a)).fixture("valid A body"),
    )
    .fixture("replace B with different canonical parent body");
    assert!(matches!(
        owner.current_artifact_view_v2(&id("target"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestRecordMismatch
        ))
    ));
    fs::write(&path, original).fixture("restore exact B body");
    owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("restored graph");

    let ack_path = |request: &LearningArtifactPublishRequestV1| {
        let operation = Digest32::of_bytes(request.operation_id.as_str().as_bytes());
        directory
            .path()
            .join("transactions")
            .join(format!("{operation}-4.checkpoint"))
    };
    let b_ack = ack_path(&b);
    let original_ack = fs::read(&b_ack).fixture("original B ACK");
    fs::write(&b_ack, fs::read(ack_path(&a)).fixture("valid A ACK"))
        .fixture("replace B with different original transaction ACK");
    assert!(matches!(
        owner.current_artifact_view_v2(&id("target"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CheckpointMismatch
        ))
    ));
    fs::write(&b_ack, original_ack).fixture("restore exact B ACK");
    let restored = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("fully rechecked graph");
    assert_eq!(restored.manifest(), &target.admission.validated_manifest);
    assert!(
        owner
            .acknowledged_publication_receipt(&target)
            .fixture("historical target ACK")
            .is_some()
    );
}
