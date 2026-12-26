#![cfg(test)]

use super::*;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::KgFactSetDraft;
use crate::ProductionCognitiveMutation;
use crate::ProductionCognitiveMutationError;
use crate::ProductionWriterError;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::sync::Arc;
use std::sync::atomic::Ordering;

#[path = "inventory_cell_test_support.rs"]
mod support;
use support::*;

#[tokio::test]
async fn inventory_owner_preserves_dual_addresses_and_reopen_without_legacy_alias() {
    let Fixture {
        temp,
        owner: store,
        access,
        authority,
        revoked,
    } = fixture().await;
    let scope = CognitiveScope::AgentPrivate;
    let snapshot = store
        .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .unwrap();
    assert_eq!(snapshot.records().len(), 5);
    assert_eq!(snapshot.current_source_ids().len(), 3);
    assert_eq!(
        snapshot
            .at(&id("entity:a"), InventoryCellKindV1::Event, /*at*/ 15)
            .unwrap()
            .record
            .value,
        json!(4)
    );
    assert!(
        snapshot
            .current(&id("entity:a"), InventoryCellKindV1::Skill)
            .is_none()
    );
    assert!(
        snapshot
            .current(&id("workflow:b"), InventoryCellKindV1::Skill)
            .is_some()
    );
    // The retired raw memory-cell namespace is not a second owner. The actual
    // stable IDs must bind this namespace's complete typed address instead.
    assert!(snapshot.records().iter().all(|row| row.owner_memory_id
        == StableMemoryId::for_key(
            store.owner_agent_id(),
            &scope,
            &inventory_cell_stable_key(&row.record.address()).unwrap(),
        )));
    let request = request(&snapshot);
    let readout = claim(&snapshot, &request);
    store
        .revalidate_inventory_cell_readout(
            &access,
            &scope,
            &snapshot,
            &request,
            &readout,
            &read_binding(/*now_unix_seconds*/ 100),
        )
        .await
        .unwrap();
    drop(store);
    let reopened = open_owner(
        &temp,
        authority,
        revoked,
        "inventory-fixture",
        /*generation*/ 1,
    )
    .await;
    let after = reopened
        .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .unwrap();
    assert_eq!(after.owner_cut_digest(), snapshot.owner_cut_digest());
    assert_eq!(after.current_source_ids(), snapshot.current_source_ids());
}

#[tokio::test]
async fn inventory_owner_rejects_corrected_cut_swapped_workflow_and_hold() {
    let Fixture {
        temp: _temp,
        owner: store,
        access,
        ..
    } = fixture().await;
    let scope = CognitiveScope::AgentPrivate;
    let snapshot = store
        .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .unwrap();
    let request = request(&snapshot);
    let mut readout = claim(&snapshot, &request);
    readout.route.as_mut().unwrap().workflow = Some(id("entity:a"));
    assert!(
        store
            .revalidate_inventory_cell_readout(
                &access,
                &scope,
                &snapshot,
                &request,
                &readout,
                &read_binding(/*now_unix_seconds*/ 100)
            )
            .await
            .is_err()
    );
    let readout = claim(&snapshot, &request);
    let corrected = record(
        "entity:a",
        InventoryCellKindV1::Event,
        /*effective_at*/ 20,
        json!(11),
    );
    store
        .write_inventory_cell(
            &access,
            &scope,
            &corrected,
            InventoryCellWriteModeV1::Correct {
                expected_revision: 1,
            },
        )
        .await
        .unwrap();
    assert!(
        store
            .revalidate_inventory_cell_readout(
                &access,
                &scope,
                &snapshot,
                &request,
                &readout,
                &read_binding(/*now_unix_seconds*/ 100)
            )
            .await
            .is_err()
    );
    let hold = record(
        "entity:a",
        InventoryCellKindV1::Hold,
        /*effective_at*/ 21,
        json!({"reason": "manual owner hold"}),
    );
    store
        .write_inventory_cell(&access, &scope, &hold, InventoryCellWriteModeV1::Create)
        .await
        .unwrap();
    let held = store
        .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .unwrap();
    assert!(held.required_sources(&request, &apply_route()).is_err());
    store
        .forget_inventory_cell(
            &access,
            &scope,
            &hold.address(),
            /*expected_revision*/ 1,
            "owner explicitly cleared hold",
            /*now_unix_seconds*/ 101,
        )
        .await
        .unwrap();
    assert!(
        store
            .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 102)
            .await
            .unwrap()
            .required_sources(&request, &apply_route())
            .is_ok()
    );
}

#[tokio::test]
async fn inventory_tombstone_does_not_resurrect_older_policy_and_scope_is_authorized() {
    let Fixture {
        temp: _temp,
        owner: store,
        access,
        ..
    } = fixture().await;
    let scope = CognitiveScope::AgentPrivate;
    let row = record(
        "entity:a",
        InventoryCellKindV1::Semantic,
        /*effective_at*/ 20,
        json!({"reserve": 5, "pack": 3, "limit": 14}),
    );
    store
        .forget_inventory_cell(
            &access,
            &scope,
            &row.address(),
            /*expected_revision*/ 1,
            "withdraw policy",
            /*now_unix_seconds*/ 101,
        )
        .await
        .unwrap();
    let after = store
        .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 102)
        .await
        .unwrap();
    assert!(
        after
            .current(&id("entity:a"), InventoryCellKindV1::Semantic)
            .is_none()
    );
    assert!(
        after
            .at(
                &id("entity:a"),
                InventoryCellKindV1::Semantic,
                /*at*/ 15
            )
            .is_some()
    );
    let other = CognitiveAccess::agent_private(agent_id(/*suffix*/ 79));
    assert!(
        store
            .inventory_cell_snapshot(&other, &scope, /*now_unix_seconds*/ 102)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn canonical_looking_memory_under_another_address_is_not_an_inventory_cell() {
    let Fixture {
        temp: _temp,
        owner,
        access,
        ..
    } = fixture().await;
    let scope = CognitiveScope::AgentPrivate;
    let quote = record(
        "quoted:new",
        InventoryCellKindV1::Event,
        /*effective_at*/ 20,
        json!(42),
    );
    let (source, mut draft) =
        write::revision_inputs(&scope, &quote, InventoryCellWriteModeV1::Create).unwrap();
    draft.stable_key = "ordinary-memory-quoting-an-inventory-record".to_owned();
    owner
        .mutation
        .remember_with_kg(&access, &source, &draft, &KgFactSetDraft::default())
        .await
        .unwrap();
    let snapshot = owner
        .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .unwrap();
    assert_eq!(snapshot.records().len(), 5);
    assert_eq!(snapshot.current_source_ids().len(), 3);
    assert!(
        snapshot
            .current(&id("quoted:new"), InventoryCellKindV1::Event)
            .is_none()
    );
}

#[tokio::test]
async fn raw_store_revision_cannot_acquire_a_production_inventory_marker_on_read() {
    let Fixture {
        temp: _temp,
        owner,
        access,
        ..
    } = fixture().await;
    let scope = CognitiveScope::AgentPrivate;
    let raw = record(
        "unproven:new",
        InventoryCellKindV1::Event,
        /*effective_at*/ 20,
        json!(42),
    );
    let (source, draft) =
        write::revision_inputs(&scope, &raw, InventoryCellWriteModeV1::Create).unwrap();
    // This negative fixture deliberately invokes the existing legacy raw-store
    // path. Its real rows and projection lack the production atomic marker.
    owner
        .store()
        .remember_with_kg(&access, &source, &draft, &KgFactSetDraft::default())
        .await
        .unwrap();
    let before = owner.writer.recovery_anchor().await.unwrap();
    assert!(
        owner
            .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
            .await
            .is_err()
    );
    assert_eq!(owner.writer.recovery_anchor().await.unwrap(), before);
    assert!(
        owner
            .write_inventory_cell(
                &access,
                &scope,
                &raw,
                InventoryCellWriteModeV1::Correct {
                    expected_revision: 1
                }
            )
            .await
            .is_err()
    );
    assert_eq!(owner.writer.recovery_anchor().await.unwrap(), before);
    assert!(
        owner
            .forget_inventory_cell(
                &access,
                &scope,
                &raw.address(),
                /*expected_revision*/ 1,
                "reject unproven withdrawal",
                /*now_unix_seconds*/ 101
            )
            .await
            .is_err()
    );
    assert_eq!(owner.writer.recovery_anchor().await.unwrap(), before);
}

#[tokio::test]
async fn revoked_or_cross_lease_owner_cannot_reauthorize_inventory_history() {
    let Fixture {
        temp,
        owner,
        access,
        authority,
        revoked,
    } = fixture().await;
    let scope = CognitiveScope::AgentPrivate;
    let before = owner.writer.recovery_anchor().await.unwrap();
    revoked.store(/*val*/ true, Ordering::SeqCst);
    assert!(
        owner
            .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
            .await
            .is_err()
    );
    let value = record(
        "entity:a",
        InventoryCellKindV1::Event,
        /*effective_at*/ 20,
        json!(17),
    );
    assert!(matches!(
        owner
            .write_inventory_cell(
                &access,
                &scope,
                &value,
                InventoryCellWriteModeV1::Correct {
                    expected_revision: 1
                }
            )
            .await,
        Err(ProductionCognitiveMutationError::Store(
            CognitiveStoreError::Conflict(_)
        ))
    ));
    assert_eq!(owner.writer.recovery_anchor().await.unwrap(), before);
    revoked.store(/*val*/ false, Ordering::SeqCst);
    owner.writer.release().await.unwrap();
    drop(owner);
    let other = open_owner(
        &temp,
        authority,
        revoked,
        "another-inventory-lease",
        /*generation*/ 1,
    )
    .await;
    let before = other.writer.recovery_anchor().await.unwrap();
    assert!(
        other
            .inventory_cell_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
            .await
            .is_err()
    );
    assert_eq!(other.writer.recovery_anchor().await.unwrap(), before);
}

#[tokio::test]
async fn legacy_writer_without_live_verifier_cannot_construct_inventory_owner() {
    let Fixture {
        temp,
        owner,
        authority,
        revoked,
        ..
    } = fixture().await;
    drop(owner);
    let store = CognitiveStore::open(&layout(&temp, &authority.agent_id))
        .await
        .unwrap();
    let verifier = verifier(&authority, revoked);
    let writer = Arc::new(
        crate::ProductionDurableWriter::open(
            store,
            authority,
            verifier.as_ref(),
            "inventory-fixture",
            /*generation*/ 1,
        )
        .await
        .unwrap(),
    );
    assert!(matches!(
        InventoryCellOwnerV1::new(writer),
        Err(ProductionWriterError::LiveVerifierRequired)
    ));
}
