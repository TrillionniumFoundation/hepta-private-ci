//! Artifact state propagation through the existing signed read-only verifier.
//! This does NOT implement the missing product lifecycle-to-CURRENT writer.
use super::*;
use crate::ArtifactEvent;
use crate::ArtifactOwnerVerifierV1;
use crate::StateChange;
use crate::owner_service::dependency_view::read_graph;
use crate::write_registry_snapshot_beneath;
use pretty_assertions::assert_eq;

#[test]
fn verified_proxy_artifact_revoke_and_quarantine_propagate_through_all_v2_parent_edges() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("original owner");
    publish_node(
        &mut owner,
        "anchor",
        /*generation*/ 7,
        vec![],
        vec![digest("anchor")],
    );
    publish_node(
        &mut owner,
        "branch-a",
        /*generation*/ 8,
        vec![id("anchor")],
        vec![digest("a")],
    );
    publish_node(
        &mut owner,
        "branch-b",
        /*generation*/ 8,
        vec![id("anchor")],
        vec![digest("b")],
    );
    publish_node(
        &mut owner,
        "both",
        /*generation*/ 9,
        vec![id("branch-a"), id("branch-b")],
        vec![digest("a"), digest("b")],
    );
    let restored = publish_node(
        &mut owner,
        "restored-anchor",
        /*generation*/ 10,
        vec![id("both")],
        vec![digest("anchor")],
    );
    withdraw_dataset(&mut owner, digest("b"));
    owner
        .current_artifact_view_v2(&id("restored-anchor"), /*now*/ 21)
        .fixture("actual retained anchor data are live");
    let verifier = ArtifactOwnerVerifierV1::new(config.trust).fixture("original owner trust");
    for (index, (ancestor, quarantine)) in [
        ("branch-b", false),
        ("branch-b", true),
        ("both", false),
        ("both", true),
    ]
    .into_iter()
    .enumerate()
    {
        let mut registry = owner.registry().clone();
        let change = StateChange {
            event_id: id(&format!("fixture-state:{index}")),
            artifact_id: id(ancestor),
            evaluator_id: id("fixture-evaluator"),
            reason_digest: digest("fixture-state-reason"),
        };
        registry
            .append(if quarantine {
                ArtifactEvent::Quarantine(change)
            } else {
                ArtifactEvent::Revoke(change)
            })
            .fixture("original registry transition");
        let relative = format!("proxy-state-{index}.snapshot");
        let receipt = write_registry_snapshot_beneath(
            directory.path(),
            &relative,
            &registry,
            config.storage_binding,
        )
        .fixture("real immutable proxy snapshot");
        let mut signed = restored.signed_current_head.clone();
        signed.witness.generation = Generation::new(/*value*/ 6).fixture("proxy generation");
        signed.witness.predecessor_head_digest = restored.signed_current_head.witness.head_digest;
        signed.witness.head_digest = receipt.head_digest;
        signed.witness.issued_at = 21;
        signed.signature = key().sign(&signed.signing_bytes()).to_bytes();
        let requirement = RegistryHeadRequirementV1 {
            registry_id: signed.witness.registry_id.clone(),
            minimum_generation: signed.witness.generation,
            expected_predecessor_head_digest: signed.witness.predecessor_head_digest,
            minimum_authority_epoch: 1,
            now: 21,
        };
        let current = verifier
            .verify_current_registry_view(
                fs::File::open(directory.path().join(relative)).fixture("actual proxy file"),
                receipt,
                &signed,
                &requirement,
            )
            .fixture("original opaque signature-verified CURRENT interface");
        if ancestor == "branch-b" {
            assert!(
                current.registry().is_eligible(&id("restored-anchor")),
                "V1 projection alone drops the second artifact edge"
            );
        }
        assert!(
            matches!(read_graph(&owner.host, &current, &id("restored-anchor")),
            Err(LearningArtifactOwnerServiceError::Dependency(DependencyError::IneligibleArtifact(actual)))
                if actual == id(ancestor))
        );
        assert!(
            owner
                .revalidate_current_registry_view(&current, /*now*/ 21)
                .is_err(),
            "the proxy fixture must not impersonate product CURRENT publication"
        );
    }
    let actual = owner
        .current_artifact_view_v2(&id("restored-anchor"), /*now*/ 21)
        .fixture("product CURRENT was not mutated by a proxy test");
    assert_eq!(actual.manifest(), &restored.admission.validated_manifest);
}
