//! Synthetic authority fixtures exercise real owner files and signing operations.

use super::*;
use crate::ArtifactState;
use crate::test_support::FixtureValue;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

#[path = "owner_revocation_test_support.rs"]
mod support;
use support::Case;
use support::files;
use support::test_digest as digest;
use support::test_id as id;

#[test]
fn revoke_publishes_real_current_propagates_ancestry_and_late_retry_never_rewinds() {
    let (mut case, mut owner) = Case::new("owner-authority");
    case.publish(&owner, "parent", /*parent*/ None);
    case.publish(&owner, "child", Some("parent"));
    case.publish(&owner, "unrelated", /*parent*/ None);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        &case.root.0,
        case.trust.clone(),
        case.head.clone().fixture("floor"),
        20,
    )
    .fixture("real reader");
    let old = reader.current_registry_view(20).fixture("old current");
    let payloads: BTreeMap<_, _> = files(&case.root.0)
        .into_iter()
        .filter(|(path, _)| path.starts_with("payloads"))
        .collect();
    let request = case.request("revoke-parent", "parent");
    let receipt = owner
        .publish_revocation(request.clone(), 30)
        .fixture("revoke publication");
    let current = reader
        .current_registry_view(30)
        .fixture("discover real revoked current");
    assert_eq!(current.receipt(), receipt.registry_receipt);
    assert_eq!(
        current.registry().state(&id("parent")),
        Some(ArtifactState::Revoked)
    );
    assert!(!current.registry().is_eligible(&id("parent")));
    assert!(!current.registry().is_eligible(&id("child")));
    assert!(current.registry().is_eligible(&id("unrelated")));
    assert!(old.registry().is_eligible(&id("child")));
    assert_eq!(
        payloads,
        files(&case.root.0)
            .into_iter()
            .filter(|(path, _)| path.starts_with("payloads"))
            .collect()
    );
    assert_eq!(owner.pending_revocation().fixture("no pending"), None);
    case.refresh(&owner);
    case.publish(&owner, "after-revoke", /*parent*/ None);
    let after = owner
        .current_registry_view(30)
        .fixture("normal Register after Revoke");
    let before_retry = files(&case.root.0);
    assert_eq!(
        owner
            .publish_revocation(request.clone(), 31)
            .fixture("late exact terminal retry"),
        receipt
    );
    assert_eq!(files(&case.root.0), before_retry);
    assert_eq!(
        owner
            .current_registry_view(31)
            .fixture("no rewind")
            .registry()
            .snapshot(),
        after.registry().snapshot()
    );
    drop(owner);
    let mut owner = case.reopen(32);
    assert_eq!(
        owner
            .publish_revocation(request, 32)
            .fixture("reopened terminal retry"),
        receipt
    );
    assert_eq!(
        owner
            .current_registry_view(32)
            .fixture("reopened current")
            .registry()
            .snapshot(),
        after.registry().snapshot()
    );
}

#[test]
fn revoke_real_stage_interruptions_and_existing_effect_files_resume_exactly() {
    // The same private phase/effect routines are called by publish_revocation.
    // Each stop closes the real owner, then reopens against a retained floor.
    // This is a stage-interruption test, not a claimed mid-write process kill.
    for stage in [
        "prepared",
        "snapshot-effect",
        "registry",
        "head-effect",
        "head",
        "ack",
    ] {
        let (mut case, owner) = Case::new("owner-authority");
        case.publish(&owner, "target", /*parent*/ None);
        let request = case.request("revoke-target", "target");
        let (mut checkpoint, staged) = owner
            .prepare_revocation(&request, 20)
            .fixture("genuine preflight");
        checkpoint.persist(&owner.root).fixture("genuine Prepared");
        if stage == "snapshot-effect" {
            store::ensure_snapshot(&owner.root, &staged, checkpoint.registry_receipt)
                .fixture("real snapshot before phase acknowledgement");
        }
        if matches!(stage, "registry" | "head-effect" | "head" | "ack") {
            owner
                .persist_revocation_registry(&mut checkpoint, &staged)
                .fixture("registry phase");
        }
        if stage == "head-effect" {
            store::ensure_head_files(&owner, &checkpoint, 20)
                .fixture("real signed head before phase acknowledgement");
            assert!(
                !owner
                    .current_registry_view(20)
                    .fixture("head effect visible safely")
                    .registry()
                    .is_eligible(&id("target"))
            );
        }
        if matches!(stage, "head" | "ack") {
            owner
                .persist_revocation_head(&mut checkpoint, 20)
                .fixture("head phase");
        }
        if stage == "ack" {
            owner
                .acknowledge_revocation(&mut checkpoint, 20)
                .fixture("genuine ack");
        }
        drop(owner);
        let mut owner = case.reopen(30);
        let receipt = owner
            .publish_revocation(request.clone(), 30)
            .fixture("exact resumed operation");
        let current = owner.current_registry_view(30).fixture("recovered current");
        assert_eq!(current.registry().records(), staged.records());
        assert_eq!(current.receipt(), receipt.registry_receipt);
        assert_eq!(owner.pending_revocation().fixture("reconciled"), None);
        let before = files(&case.root.0);
        assert_eq!(
            owner
                .publish_revocation(request, 31)
                .fixture("exact terminal reconciliation"),
            receipt
        );
        assert_eq!(files(&case.root.0), before);
    }
}
