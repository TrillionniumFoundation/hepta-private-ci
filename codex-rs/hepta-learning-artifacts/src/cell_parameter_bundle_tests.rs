use super::*;
use crate::CellParameterBundleOwnerV1;

use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid stable id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("non-zero generation")
}

fn artifact(label: &str) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: id(&format!("artifact:{label}")),
        content_digest: digest(&format!("content:{label}")),
        manifest_digest: digest(&format!("manifest:{label}")),
        compatibility_digest: digest(&format!("compatibility:{label}")),
        encoded_size_bytes: 32,
    }
}

fn component(
    label: &str,
    mode: CellComponentModeV1,
    source: Option<Digest32>,
) -> CellComponentRefV1 {
    let artifact = artifact(label);
    CellComponentRefV1 {
        component_id: id(&format!("component:{label}")),
        mode,
        artifact,
        source_artifact_digest: source,
        compatibility_digest: digest(&format!("component-compatibility:{label}")),
    }
}

fn manifest(
    base: &CasArtifactRefV1,
    adapter: &CellComponentRefV1,
    head: &CellComponentRefV1,
) -> CellArtifactManifestV1 {
    CellArtifactManifestV1::from_entries(
        id("manifest:cell"),
        vec![
            base.clone(),
            adapter.artifact.clone(),
            head.artifact.clone(),
        ],
    )
    .expect("manifest")
}

fn genesis() -> CellParameterBundleV1 {
    let base = artifact("base");
    let adapter = component("adapter-v1", CellComponentModeV1::Reinitialized, None);
    let head = component("head-v1", CellComponentModeV1::Reinitialized, None);
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id("bundle:cell:1"),
        identity: CellIdentityV1 {
            cell_id: id("cell:decision"),
            child_id: id("child:decision:1"),
            generation: generation(1),
            scope_digest: digest("scope:decision"),
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: None,
        shared_base: base.clone(),
        adapter: adapter.clone(),
        head: head.clone(),
        state_schema_digest: digest("state-schema:v1"),
        optimizer_lineage_digest: digest("optimizer:v1"),
        artifact_manifest: manifest(&base, &adapter, &head),
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    bundle.seal().expect("sealed genesis");
    bundle
}

fn successor(parent: &CellParameterBundleV1) -> CellParameterBundleV1 {
    let base = parent.shared_base.clone();
    let adapter = component(
        "adapter-v1",
        CellComponentModeV1::Cloned,
        Some(parent.adapter.artifact.content_digest),
    );
    let head = component("head-v2", CellComponentModeV1::Reinitialized, None);
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id("bundle:cell:2"),
        identity: CellIdentityV1 {
            cell_id: parent.identity.cell_id.clone(),
            child_id: id("child:decision:2"),
            generation: generation(2),
            scope_digest: parent.identity.scope_digest,
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: Some(CellBundlePredecessorV1 {
            bundle_id: parent.bundle_id.clone(),
            bundle_digest: parent.bundle_digest,
            generation: parent.identity.generation,
            lineage_digest: parent.identity.lineage_digest,
        }),
        shared_base: base.clone(),
        adapter: adapter.clone(),
        head: head.clone(),
        state_schema_digest: parent.state_schema_digest,
        optimizer_lineage_digest: digest("optimizer:v2"),
        artifact_manifest: manifest(&base, &adapter, &head),
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    bundle.seal().expect("sealed successor");
    bundle
}

#[test]
fn schema_and_owner_are_static_and_authority_free() {
    assert_eq!(
        CELL_PARAMETER_BUNDLE_SCHEMA_V1,
        "hepta.learning-artifacts.cell-parameter-bundle.v1"
    );
    assert_eq!(CELL_PARAMETER_BUNDLE_OWNER_V1, "learning.artifacts");
    let owner = CellParameterBundleOwnerV1::new(digest("scope:decision")).expect("owner");
    assert_eq!(owner.head_digest(), Digest32::ZERO);
}

#[test]
fn sealed_bundle_round_trip_binds_lineage_manifest_and_bundle_digest() {
    let bundle = genesis();
    bundle.validate().expect("valid bundle");
    assert!(!bundle.identity.lineage_digest.is_zero());
    assert!(!bundle.artifact_manifest.cas_root_digest.is_zero());
    assert!(!bundle.artifact_manifest.manifest_digest.is_zero());
    assert!(!bundle.bundle_digest.is_zero());
}

#[test]
fn manifest_references_must_match_the_entire_artifact() {
    let mut bundle = genesis();
    bundle.artifact_manifest.entries[0].encoded_size_bytes += 1;
    bundle
        .artifact_manifest
        .seal()
        .expect("valid standalone manifest");
    bundle.bundle_digest = digest_bundle(&bundle).expect("canonical bundle encoding");

    let mut owner = CellParameterBundleOwnerV1::new(bundle.identity.scope_digest).expect("owner");
    assert!(matches!(
        owner.append(Digest32::ZERO, bundle.clone()),
        Err(CellParameterBundleErrorV1::InvalidManifest(_))
    ));
    assert_eq!(owner.head_digest(), Digest32::ZERO);
    assert!(owner.records().is_empty());
    assert!(matches!(
        bundle.seal(),
        Err(CellParameterBundleErrorV1::InvalidManifest(_))
    ));
}

#[test]
fn malformed_inheritance_fails_closed() {
    let parent = genesis();
    let mut child = successor(&parent);
    child.adapter.source_artifact_digest = Some(digest("wrong-source"));
    assert!(matches!(
        child.seal(),
        Err(CellParameterBundleErrorV1::MalformedInheritance(_))
    ));

    let mut owner = CellParameterBundleOwnerV1::new(parent.identity.scope_digest).expect("owner");
    owner
        .append(Digest32::ZERO, parent)
        .expect("genesis append");
    let mut base_replacement = successor(owner.current().expect("current"));
    base_replacement.shared_base = artifact("replacement-base");
    base_replacement.artifact_manifest = manifest(
        &base_replacement.shared_base,
        &base_replacement.adapter,
        &base_replacement.head,
    );
    base_replacement
        .seal()
        .expect("sealed replacement candidate");
    assert!(matches!(
        owner.append(owner.head_digest(), base_replacement),
        Err(CellParameterBundleErrorV1::MalformedInheritance(_))
    ));
}

#[test]
fn digest_mismatch_and_missing_predecessor_fail_closed() {
    let mut bundle = genesis();
    bundle.artifact_manifest.entries[0].content_digest = digest("tampered");
    assert!(matches!(
        bundle.validate(),
        Err(CellParameterBundleErrorV1::DigestMismatch("CAS root"))
    ));

    let mut missing = genesis();
    missing.identity.generation = generation(2);
    missing.identity.lineage_digest = Digest32::ZERO;
    assert!(matches!(
        missing.seal(),
        Err(CellParameterBundleErrorV1::MissingPredecessor)
    ));
}

#[test]
fn owner_cas_append_receipt_replay_and_predecessor_check() {
    let mut owner = CellParameterBundleOwnerV1::new(digest("scope:decision")).expect("owner");
    let first = genesis();
    let receipt = owner
        .append(Digest32::ZERO, first.clone())
        .expect("genesis append");
    assert_eq!(
        receipt.disposition,
        CellParameterBundleAppendDispositionV1::Appended
    );
    let replay = owner
        .append(Digest32::ZERO, first.clone())
        .expect("idempotent replay");
    assert_eq!(
        replay.disposition,
        CellParameterBundleAppendDispositionV1::IdempotentReplay
    );
    assert!(matches!(
        owner.publish(CellParameterBundlePublishRequestV1 {
            operation_id: id("operation:duplicate-bundle"),
            expected_head_digest: owner.head_digest(),
            bundle: first,
        }),
        Err(CellParameterBundleErrorV1::IdentityConflict(_))
    ));
    assert_eq!(
        owner
            .replay_receipt(&receipt)
            .expect("receipt replay")
            .head_digest,
        receipt.head_digest
    );
    let mut forged_receipt = receipt;
    forged_receipt.sequence += 1;
    assert!(matches!(
        owner.replay_receipt(&forged_receipt),
        Err(CellParameterBundleErrorV1::ReceiptMismatch)
    ));

    let child = successor(owner.current().expect("current"));
    let missing_parent = CellParameterBundleV1 {
        parent_predecessor: Some(CellBundlePredecessorV1 {
            bundle_id: id("bundle:missing"),
            bundle_digest: digest("missing-bundle"),
            generation: generation(1),
            lineage_digest: digest("missing-lineage"),
        }),
        ..child.clone()
    };
    let mut missing_parent = missing_parent;
    missing_parent.identity.lineage_digest = Digest32::ZERO;
    missing_parent.bundle_digest = Digest32::ZERO;
    missing_parent
        .seal()
        .expect("sealed missing-parent candidate");
    assert!(matches!(
        owner.append(owner.head_digest(), missing_parent),
        Err(CellParameterBundleErrorV1::PredecessorNotFound(_))
    ));
    owner
        .append(owner.head_digest(), child)
        .expect("successor append");
}

#[test]
fn rollback_is_a_new_generation_and_conflicts_fail_closed() {
    let mut owner = CellParameterBundleOwnerV1::new(digest("scope:decision")).expect("owner");
    let first = genesis();
    let first_receipt = owner.append(Digest32::ZERO, first).expect("first");
    let second = successor(owner.current().expect("first current"));
    owner.append(owner.head_digest(), second).expect("second");

    assert!(matches!(
        owner.rollback_to_old_bundle(Digest32::ZERO, &id("bundle:cell:1"), id("op:stale")),
        Err(CellParameterBundleErrorV1::CasConflict)
    ));
    let current_id = owner.current().expect("current").bundle_id.clone();
    assert!(matches!(
        owner.rollback_to_old_bundle(owner.head_digest(), &current_id, id("op:current")),
        Err(CellParameterBundleErrorV1::RollbackConflict)
    ));

    let receipt = owner
        .rollback_to_old_bundle(
            owner.head_digest(),
            &id("bundle:cell:1"),
            id("bundle:cell:rollback:3"),
        )
        .expect("rollback");
    assert_eq!(receipt.sequence, 3);
    assert_eq!(
        owner
            .current()
            .expect("rollback current")
            .identity
            .generation,
        generation(3)
    );
    assert_eq!(
        owner
            .replay_receipt(&receipt)
            .expect("rollback receipt replay")
            .bundle_id,
        receipt.bundle_id
    );
    assert_eq!(first_receipt.sequence, 1);
}

#[test]
fn rollback_request_replay_survives_lost_acknowledgement_and_later_successor() {
    let first = genesis();
    let second = successor(&first);
    let mut owner = CellParameterBundleOwnerV1::new(first.identity.scope_digest).expect("owner");
    owner.append(Digest32::ZERO, first.clone()).expect("first");
    owner
        .append(owner.head_digest(), second.clone())
        .expect("second");
    let expected_head = owner.head_digest();
    let operation = id("operation:rollback:first");
    let receipt = owner
        .rollback_to_old_bundle(expected_head, &first.bundle_id, operation.clone())
        .expect("rollback");
    let expected_replay = CellParameterBundleReceiptV1 {
        disposition: CellParameterBundleAppendDispositionV1::IdempotentReplay,
        ..receipt
    };
    assert_eq!(
        owner.rollback_to_old_bundle(expected_head, &first.bundle_id, operation.clone()),
        Ok(expected_replay.clone())
    );
    assert_eq!(
        owner.replay_receipt(&expected_replay),
        Ok(expected_replay.clone())
    );
    owner
        .rollback_to_old_bundle(
            owner.head_digest(),
            &second.bundle_id,
            id("operation:rollback:second"),
        )
        .expect("later rollback");
    let head_before = owner.head_digest();
    let records_before = owner.records().to_vec();
    assert_eq!(
        owner.rollback_to_old_bundle(expected_head, &first.bundle_id, operation.clone()),
        Ok(expected_replay)
    );
    assert!(matches!(
        owner.rollback_to_old_bundle(expected_head, &second.bundle_id, operation.clone()),
        Err(CellParameterBundleErrorV1::IdentityConflict(_))
    ));
    assert!(matches!(
        owner.rollback_to_old_bundle(head_before, &first.bundle_id, operation),
        Err(CellParameterBundleErrorV1::IdentityConflict(_))
    ));
    assert_eq!(
        (owner.head_digest(), owner.records()),
        (head_before, records_before.as_slice())
    );
}

#[test]
fn rollback_cannot_claim_restoration_while_replacing_components_or_state() {
    let first = genesis();
    let second = successor(&first);
    let mut owner = CellParameterBundleOwnerV1::new(first.identity.scope_digest).expect("owner");
    owner.append(Digest32::ZERO, first.clone()).expect("first");
    owner.append(owner.head_digest(), second).expect("second");
    let mut reference = owner.clone();
    reference
        .rollback_to_old_bundle(
            owner.head_digest(),
            &first.bundle_id,
            id("operation:rollback"),
        )
        .expect("reference rollback");
    let restored = reference.current().expect("restored bundle");
    let mutations: [fn(&mut CellParameterBundleV1); 6] = [
        |bundle| {
            bundle.head = component("unqualified-head", CellComponentModeV1::Reinitialized, None)
        },
        |bundle| bundle.head.artifact.compatibility_digest = digest("different-compatibility"),
        |bundle| bundle.adapter.component_id = id("different-adapter"),
        |bundle| bundle.state_schema_digest = digest("different-state-schema"),
        |bundle| bundle.optimizer_lineage_digest = digest("different-optimizer"),
        |bundle| bundle.artifact_manifest.manifest_id = id("different-manifest"),
    ];
    for (change, mutate) in mutations.into_iter().enumerate() {
        let mut forged = restored.clone();
        mutate(&mut forged);
        forged.artifact_manifest.entries = vec![
            forged.shared_base.clone(),
            forged.adapter.artifact.clone(),
            forged.head.artifact.clone(),
        ];
        forged
            .seal()
            .expect("internally consistent forged rollback");
        let mut attempt = owner.clone();
        assert_eq!(
            attempt.append(owner.head_digest(), forged),
            Err(CellParameterBundleErrorV1::RollbackConflict),
            "changed rollback field {change} must be rejected"
        );
        assert_eq!(
            (attempt.head_digest(), attempt.records()),
            (owner.head_digest(), owner.records())
        );
    }
}

fn recompute_raw_manifest_identity(manifest: &mut CellArtifactManifestV1) {
    // Deliberately bypass seal: preserve received order and test semantics
    // without masking a defect behind an unrelated stale digest.
    manifest.cas_root_digest =
        digest_cas_entries(&manifest.entries).expect("valid individual CAS references");
    manifest.manifest_digest = digest_manifest(manifest).expect("raw manifest identity");
}

fn recompute_raw_bundle_identity(bundle: &mut CellParameterBundleV1) {
    recompute_raw_manifest_identity(&mut bundle.artifact_manifest);
    bundle.bundle_digest = digest_bundle(bundle).expect("raw bundle identity");
}

#[test]
fn raw_manifest_rejects_duplicate_ids_in_every_position_after_redigest() {
    let first = artifact("raw-a");
    let middle = artifact("raw-b");
    let mut same_identity = artifact("raw-a-other-content");
    same_identity.artifact_id = first.artifact_id.clone();
    for entries in [
        vec![first.clone(), same_identity.clone(), middle.clone()],
        vec![first.clone(), middle.clone(), same_identity.clone()],
        vec![middle.clone(), first.clone(), same_identity.clone()],
    ] {
        let mut received = CellArtifactManifestV1 {
            manifest_id: id("manifest:raw-duplicate"),
            cas_root_digest: Digest32::ZERO,
            entries,
            manifest_digest: Digest32::ZERO,
        };
        recompute_raw_manifest_identity(&mut received);
        let before = received.clone();
        assert_eq!(
            received.validate(),
            Err(CellParameterBundleErrorV1::InvalidManifest(
                "manifest contains duplicate artifact identities",
            ))
        );
        assert_eq!(
            received, before,
            "validation must not normalize received bytes"
        );
    }
}

#[test]
fn raw_unique_unsorted_manifest_retains_its_order_and_digest() {
    let mut received = CellArtifactManifestV1::from_entries(
        id("manifest:raw-unique"),
        vec![
            artifact("unique-a"),
            artifact("unique-b"),
            artifact("unique-c"),
        ],
    )
    .expect("sealed unique manifest");
    received.entries.reverse();
    assert!(received.entries[0].artifact_id > received.entries[1].artifact_id);
    recompute_raw_manifest_identity(&mut received);
    let before = received.clone();
    received.validate().expect("unique unsorted raw manifest");
    assert_eq!(received, before);
}

#[test]
fn oversized_manifest_is_rejected_before_sorting_or_resealing() {
    let mut entries: Vec<_> = (0..=MAX_MANIFEST_ENTRIES)
        .map(|index| artifact(&format!("entry-{index:02}")))
        .collect();
    entries.reverse();
    let mut manifest = CellArtifactManifestV1 {
        manifest_id: id("manifest:oversized"),
        cas_root_digest: digest("unchanged-cas-root"),
        entries,
        manifest_digest: digest("unchanged-manifest"),
    };
    let before = manifest.clone();
    assert_eq!(
        manifest.seal(),
        Err(CellParameterBundleErrorV1::InvalidManifest(
            "manifest entry count is outside the bounded limit",
        ))
    );
    assert_eq!(manifest, before, "failed admission must not sort or reseal");
    assert_eq!(
        CellArtifactManifestV1::from_entries(id("manifest:oversized-constructor"), before.entries),
        Err(CellParameterBundleErrorV1::InvalidManifest(
            "manifest entry count is outside the bounded limit",
        ))
    );
}

#[test]
fn manifest_count_boundary_still_accepts_sixteen_unique_entries() {
    assert_eq!(
        CellArtifactManifestV1::from_entries(id("manifest:empty"), Vec::new()),
        Err(CellParameterBundleErrorV1::InvalidManifest(
            "manifest entry count is outside the bounded limit",
        ))
    );
    let entries = (0..MAX_MANIFEST_ENTRIES)
        .rev()
        .map(|index| artifact(&format!("boundary-{index:02}")))
        .collect();
    let manifest =
        CellArtifactManifestV1::from_entries(id("manifest:boundary"), entries).expect("bounded");
    assert_eq!(manifest.entries.len(), MAX_MANIFEST_ENTRIES);
    manifest.validate().expect("valid count boundary");
}

#[test]
fn owner_rejects_redigested_nonadjacent_duplicate_without_any_state_change() {
    let parent = genesis();
    let mut owner = CellParameterBundleOwnerV1::new(parent.identity.scope_digest).expect("owner");
    let parent_receipt = owner
        .append(Digest32::ZERO, parent.clone())
        .expect("parent");
    let mut child = successor(&parent);
    child.head.artifact.artifact_id = child.shared_base.artifact_id.clone();
    child.artifact_manifest.entries = vec![
        child.shared_base.clone(),
        child.adapter.artifact.clone(),
        child.head.artifact.clone(),
    ];
    recompute_raw_bundle_identity(&mut child);
    let head_before = owner.head_digest();
    let records_before = owner.records().to_vec();
    // Derived Debug also covers the owner's private receipt/index maps.
    let full_state_before = format!("{owner:?}");
    assert_eq!(
        owner.append(head_before, child),
        Err(CellParameterBundleErrorV1::InvalidManifest(
            "manifest contains duplicate artifact identities",
        ))
    );
    assert_eq!(owner.head_digest(), head_before);
    assert_eq!(owner.records(), records_before.as_slice());
    assert_eq!(format!("{owner:?}"), full_state_before);
    assert_eq!(
        owner.replay_receipt(&parent_receipt).expect("old receipt"),
        CellParameterBundleReceiptV1 {
            disposition: CellParameterBundleAppendDispositionV1::IdempotentReplay,
            ..parent_receipt
        }
    );
}

#[test]
fn owner_preserves_a_unique_unsorted_redigested_successor() {
    let parent = genesis();
    let mut owner = CellParameterBundleOwnerV1::new(parent.identity.scope_digest).expect("owner");
    owner
        .append(Digest32::ZERO, parent.clone())
        .expect("parent");
    let mut child = successor(&parent);
    child.artifact_manifest.entries.reverse();
    recompute_raw_bundle_identity(&mut child);
    child.validate().expect("otherwise valid raw successor");
    let expected = child.clone();
    owner
        .append(owner.head_digest(), child)
        .expect("unique unsorted successor");
    assert_eq!(owner.current(), Some(&expected));
}
