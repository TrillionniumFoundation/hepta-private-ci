//! Real signed publications and original owner files. Dataset notices here use
//! explicit fixture credentials; they do not prove external source consent.
use super::*;
use crate::ArtifactDependencyErrorV2 as DependencyError;
use crate::DatasetWithdrawalNoticeV1;
use crate::RevalidatingCandidate;
use crate::load_pinned_candidate_v2;
use pretty_assertions::assert_eq;

fn publish_node(
    owner: &mut LearningArtifactOwnerService,
    name: &str,
    generation: u64,
    parents: Vec<StableId>,
    datasets: Vec<Digest32>,
) -> LearningArtifactPublishRequestV1 {
    let request = node_request(owner, name, generation, parents, datasets);
    owner
        .publish(request.clone())
        .fixture("original owner publication");
    request
}

fn node_request(
    owner: &LearningArtifactOwnerService,
    name: &str,
    generation: u64,
    parents: Vec<StableId>,
    datasets: Vec<Digest32>,
) -> LearningArtifactPublishRequestV1 {
    let mut value = manifest();
    value.artifact_id = id(name);
    value.generation = Generation::new(generation).fixture("artifact generation");
    value.predecessor_ids = parents;
    value.source_dataset_digests = datasets;
    let next = owner.registry().records().len() as u64 + 1;
    publish_manifest_request(
        owner,
        value,
        id(&format!("publish:{name}")),
        Generation::new(next).fixture("registry generation"),
    )
}

fn withdraw_dataset(owner: &mut LearningArtifactOwnerService, dataset: Digest32) {
    let mut next = owner.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id(&format!("withdraw:{dataset}")),
        dataset_digest: dataset,
        source_tombstone_digest: digest("fixture-tombstone"),
        authority_id: id("fixture-source-owner"),
        credential_chain_digest: digest("fixture-source-credential"),
        signing_key_digest: digest("fixture-source-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("fixture withdrawal");
    owner
        .install_withdrawal_frontier(next)
        .fixture("actual owner frontier");
}

fn body_path(directory: &TempDir, request: &LearningArtifactPublishRequestV1) -> PathBuf {
    let digest = request.admission.validated_manifest.manifest_digest;
    directory
        .path()
        .join("manifests")
        .join(format!("{digest}.manifest-v2"))
}

#[test]
fn owner_v2_diamond_checks_retained_sources_without_unioning_historical_datasets() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    let a0 = digest("anchor-dataset");
    let a = digest("dataset-a");
    let b = digest("dataset-b");
    publish_node(
        &mut owner,
        "anchor",
        /*generation*/ 7,
        vec![],
        vec![a0],
    );
    publish_node(
        &mut owner,
        "branch-a",
        /*generation*/ 8,
        vec![id("anchor")],
        vec![a0, a],
    );
    publish_node(
        &mut owner,
        "branch-b",
        /*generation*/ 8,
        vec![id("anchor")],
        vec![a0, b],
    );
    let both = publish_node(
        &mut owner,
        "both",
        /*generation*/ 9,
        vec![id("branch-a"), id("branch-b")],
        vec![a0, a, b],
    );
    let current = owner
        .current_artifact_view_v2(&id("both"), /*now*/ 20)
        .fixture("complete diamond");
    assert_eq!(current.node_count(), 4);
    assert_eq!(current.manifest(), &both.admission.validated_manifest);
    assert!(!current.authority().grants_any());
    let restored = publish_node(
        &mut owner,
        "restored-anchor",
        /*generation*/ 10,
        vec![id("both")],
        vec![a0],
    );
    withdraw_dataset(&mut owner, b);
    assert!(
        owner
            .current_artifact_view_v2(&id("both"), /*now*/ 21)
            .is_err()
    );
    assert!(
        owner
            .revalidate_current_artifact_view_v2(&current, /*now*/ 21)
            .is_err()
    );
    let anchor = owner
        .current_artifact_view_v2(&id("restored-anchor"), /*now*/ 21)
        .fixture("reconstructed target keeps only real anchor dataset");
    assert_eq!(anchor.node_count(), 5);
    assert_eq!(anchor.manifest(), &restored.admission.validated_manifest);
    withdraw_dataset(&mut owner, a);
    owner
        .current_artifact_view_v2(&id("restored-anchor"), /*now*/ 21)
        .fixture("A and B removed");
    config.required_current_head = Some(restored.signed_current_head.clone());
    config.withdrawal_registry = owner.withdrawal_registry().clone();
    config.now = 21;
    drop(owner);
    let mut owner = LearningArtifactOwnerService::open(config).fixture("cold restart");
    owner
        .current_artifact_view_v2(&id("restored-anchor"), /*now*/ 21)
        .fixture("cold exact graph");
    withdraw_dataset(&mut owner, a0);
    assert!(
        owner
            .current_artifact_view_v2(&id("restored-anchor"), /*now*/ 21)
            .is_err()
    );
    assert!(
        owner
            .acknowledged_publication_receipt(&restored)
            .fixture("historical ACK")
            .is_some()
    );
}

#[test]
fn owner_v2_missing_or_corrupt_parent_body_never_becomes_a_genesis() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let a = publish_node(
        &mut owner,
        "parent-a",
        /*generation*/ 1,
        vec![],
        vec![digest("a")],
    );
    publish_node(
        &mut owner,
        "parent-b",
        /*generation*/ 1,
        vec![],
        vec![digest("b")],
    );
    publish_node(
        &mut owner,
        "child",
        /*generation*/ 2,
        vec![id("parent-a"), id("parent-b")],
        vec![digest("a"), digest("b")],
    );
    owner
        .current_artifact_view_v2(&id("child"), /*now*/ 20)
        .fixture("legal graph");
    let path = body_path(&directory, &a);
    let bytes = fs::read(&path).fixture("original full body");
    let mut changed = bytes.clone();
    *changed.last_mut().fixture("body byte") ^= 1;
    fs::write(&path, changed).fixture("corrupt existing private file");
    assert!(
        owner
            .current_artifact_view_v2(&id("child"), /*now*/ 20)
            .is_err()
    );
    fs::write(&path, bytes).fixture("restore original exact bytes");
    owner
        .current_artifact_view_v2(&id("child"), /*now*/ 20)
        .fixture("restored graph");
    fs::remove_file(&path).fixture("remove ancestor body");
    assert!(matches!(
        owner.current_artifact_view_v2(&id("child"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestRecordMissing
        ))
    ));
}

#[test]
fn owner_v2_checks_every_parent_generation_kind_objective_and_cycle() {
    for mismatch in ["generation", "kind", "objective"] {
        let directory = artifact_test_dir();
        let mut owner =
            LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
        publish_node(
            &mut owner,
            "parent-a",
            /*generation*/ 1,
            vec![],
            vec![digest("a")],
        );
        publish_node(
            &mut owner,
            "parent-b",
            /*generation*/ 1,
            vec![],
            vec![digest("b")],
        );
        let mut child = manifest();
        child.predecessor_ids = vec![id("parent-a"), id("parent-b")];
        child.generation = Generation::new(/*value*/ 2).fixture("generation");
        match mismatch {
            "generation" => child.generation = Generation::new(/*value*/ 1).fixture("generation"),
            "kind" => child.kind = ArtifactKind::Policy,
            "objective" => child.objective_class_digest = digest("different-objective"),
            _ => unreachable!(),
        }
        let request = publish_manifest_request(
            &owner,
            child,
            id("bad-edge"),
            Generation::new(/*value*/ 3).fixture("registry generation"),
        );
        owner
            .publish(request)
            .fixture("original V1 index can retain declaration");
        assert!(
            matches!(
                owner.current_artifact_view_v2(&id("candidate"), /*now*/ 20),
                Err(LearningArtifactOwnerServiceError::Dependency(
                    DependencyError::InvalidEdge { .. }
                ))
            ),
            "{mismatch}"
        );
    }
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    publish_node(
        &mut owner,
        "root",
        /*generation*/ 1,
        vec![],
        vec![digest("root")],
    );
    publish_node(
        &mut owner,
        "cycle-a",
        /*generation*/ 3,
        vec![id("cycle-b"), id("root")],
        vec![digest("a")],
    );
    publish_node(
        &mut owner,
        "cycle-b",
        /*generation*/ 2,
        vec![id("cycle-a"), id("root")],
        vec![digest("b")],
    );
    assert!(matches!(
        owner.current_artifact_view_v2(&id("cycle-a"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Dependency(
            DependencyError::Cycle(_)
        ))
    ));
}

#[test]
fn owner_v2_current_change_requires_refresh_and_cache_remains_target_scoped() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 1,
        vec![],
        vec![digest("target-data")],
    );
    let current = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("original view");
    let receipt = current.registry_receipt();
    let snapshot = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    let manifest = &target.admission.validated_manifest.manifest;
    let payload = directory.path().join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    let candidate = load_pinned_candidate_v2(
        fs::File::open(snapshot).fixture("actual snapshot"),
        fs::File::open(payload).fixture("actual payload"),
        &current,
    )
    .fixture("V2 pinned bytes");
    let mut cache = RevalidatingCandidate::new(candidate);
    publish_node(
        &mut owner,
        "another-target",
        /*generation*/ 1,
        vec![],
        vec![digest("other-data")],
    );
    assert!(
        owner
            .revalidate_current_artifact_view_v2(&current, /*now*/ 20)
            .is_err()
    );
    let refreshed = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("fresh view");
    assert_eq!(
        cache
            .with_current_v2(refreshed, <[u8]>::to_vec)
            .fixture("same target"),
        b"payload"
    );
    let wrong = owner
        .current_artifact_view_v2(&id("another-target"), /*now*/ 20)
        .fixture("other real view");
    assert_eq!(
        cache.with_current_v2(wrong, |_| ()),
        Err(crate::PinnedCandidateLoadError::PinMismatch)
    );
    let refreshed = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("fresh target");
    assert_eq!(
        cache.with_current_v2(refreshed, |_| ()),
        Err(crate::PinnedCandidateLoadError::Unavailable)
    );
}

#[test]
fn real_owner_dag_enforces_node_bound_at_256_without_recursive_stack_growth() {
    use std::time::Duration;
    use std::time::Instant;

    let started = Instant::now();
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let mut previous = None;
    let mut prepare_time = Duration::ZERO;
    let mut publish_time = Duration::ZERO;
    eprintln!("owner_node_bound phase=setup_begin");
    for index in 0..257 {
        let name = format!("bounded-node-{index:03}");
        let parents = previous.clone().into_iter().collect();
        let preparing = Instant::now();
        let request = node_request(
            &owner,
            &name,
            index as u64 + 1,
            parents,
            vec![digest("bounded-data")],
        );
        prepare_time += preparing.elapsed();
        let publishing = Instant::now();
        owner.publish(request).fixture("original owner publication");
        publish_time += publishing.elapsed();
        previous = Some(id(&name));
        let completed = index + 1;
        if completed % 64 == 0 || completed == 257 {
            eprintln!(
                "owner_node_bound phase=published completed={completed} prepare={prepare_time:?} publish={publish_time:?} elapsed={:?}",
                started.elapsed(),
            );
        }
        if index == 255 {
            eprintln!(
                "owner_node_bound phase=view_256_begin elapsed={:?}",
                started.elapsed()
            );
            let reading = Instant::now();
            let view = owner
                .current_artifact_view_v2(&id(&name), /*now*/ 20)
                .fixture("256 actual nodes");
            assert_eq!(view.node_count(), 256);
            eprintln!(
                "owner_node_bound phase=view_256_end read={:?} elapsed={:?}",
                reading.elapsed(),
                started.elapsed()
            );
        }
    }
    eprintln!(
        "owner_node_bound phase=view_257_begin elapsed={:?}",
        started.elapsed()
    );
    let reading = Instant::now();
    assert!(matches!(
        owner.current_artifact_view_v2(&previous.fixture("final target"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Dependency(
            DependencyError::Capacity
        ))
    ));
    eprintln!(
        "owner_node_bound phase=view_257_end read={:?} elapsed={:?}",
        reading.elapsed(),
        started.elapsed()
    );
}

#[test]
fn real_owner_dag_enforces_edge_bound_without_counting_shared_nodes_twice() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let mut ids = Vec::new();
    for index in 0..97 {
        let name = format!("dense-node-{index:03}");
        let parents = ids.iter().rev().take(64).cloned().collect();
        publish_node(
            &mut owner,
            &name,
            index as u64 + 1,
            parents,
            vec![digest("dense-data")],
        );
        ids.push(id(&name));
        if index == 95 {
            let view = owner
                .current_artifact_view_v2(&id(&name), /*now*/ 20)
                .fixture("4064 actual edges");
            assert_eq!(view.node_count(), 96);
        }
    }
    assert!(matches!(
        owner.current_artifact_view_v2(ids.last().fixture("final target"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Dependency(
            DependencyError::Capacity
        ))
    ));
}

#[test]
fn owner_v2_later_parent_cannot_retroactively_satisfy_a_committed_ancestry_claim() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    publish_node(
        &mut owner,
        "parent-a",
        /*generation*/ 1,
        vec![],
        vec![digest("a")],
    );
    publish_node(
        &mut owner,
        "child",
        /*generation*/ 2,
        vec![id("parent-a"), id("parent-b")],
        vec![digest("a"), digest("b")],
    );
    assert!(matches!(
        owner.current_artifact_view_v2(&id("child"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Dependency(
            DependencyError::MissingArtifact(_)
        ))
    ));
    publish_node(
        &mut owner,
        "parent-b",
        /*generation*/ 1,
        vec![],
        vec![digest("b")],
    );
    assert!(matches!(
        owner.current_artifact_view_v2(&id("child"), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Dependency(
            DependencyError::InvalidEdge { .. }
        ))
    ));
}

#[path = "owner_dependency_state_tests.rs"]
mod state;

#[path = "owner_snapshot_reuse_tests.rs"]
mod snapshot_reuse;

#[path = "owner_registration_index_tests.rs"]
mod registration_index;
