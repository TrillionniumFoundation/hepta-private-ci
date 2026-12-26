#![cfg(test)]

//! Authored test authority around the real production writer and SQLite owner.
//! This fixture is not an installed issuer or evidence of a production grant.

use super::super::*;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityToken;
use crate::ProductionAuthorityVerifier;
use crate::ProductionDurableWriter;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use codex_hepta_cognitive_types::InventoryCellReadoutV1;
use codex_hepta_cognitive_types::MemoryPredictionKindV1;
use codex_hepta_cognitive_types::MemoryReadStatusV1;
use codex_hepta_cognitive_types::MemoryReadoutV1;
use codex_hepta_contracts::Sha256Digest;
use serde_json::json;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use tempfile::TempDir;

pub(super) fn id(name: &str) -> ContractIdV1 {
    ContractIdV1::new(name).unwrap()
}

pub(super) fn digest(name: &[u8]) -> ContractDigestV1 {
    ContractDigestV1::from_digest(Digest32::of_bytes(name)).unwrap()
}

pub(super) fn record(
    key: &str,
    kind: InventoryCellKindV1,
    effective_at: u64,
    value: Value,
) -> InventoryCellRecordV1 {
    InventoryCellRecordV1 {
        schema: "hepta.memory.inventory-cell-record.v1".to_string(),
        key: id(key),
        kind,
        effective_at,
        value,
        training_origin: None,
    }
}

pub(super) struct Fixture {
    pub(super) temp: TempDir,
    pub(super) owner: InventoryCellOwnerV1,
    pub(super) access: CognitiveAccess,
    pub(super) authority: ProductionAuthorityLease,
    pub(super) revoked: Arc<AtomicBool>,
}

pub(super) fn verifier(
    expected: &ProductionAuthorityLease,
    revoked: Arc<AtomicBool>,
) -> Arc<dyn ProductionAuthorityVerifier> {
    let expected = expected.clone();
    Arc::new(move |actual: &ProductionAuthorityLease, owner: &AgentId| {
        if actual != &expected || owner != &expected.agent_id {
            Err("inventory fixture grant identity differs".to_owned())
        } else if revoked.load(Ordering::SeqCst) {
            Err("inventory fixture grant revoked".to_owned())
        } else {
            Ok(())
        }
    })
}

pub(super) async fn open_owner(
    temp: &TempDir,
    authority: ProductionAuthorityLease,
    revoked: Arc<AtomicBool>,
    lease: &str,
    generation: u64,
) -> InventoryCellOwnerV1 {
    let store = CognitiveStore::open(&layout(temp, &authority.agent_id))
        .await
        .unwrap();
    let verifier = verifier(&authority, revoked);
    InventoryCellOwnerV1::new(Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store, authority, verifier, lease, generation,
        )
        .await
        .unwrap(),
    ))
    .unwrap()
}

pub(super) async fn fixture() -> Fixture {
    let temp = TempDir::new().unwrap();
    let agent = agent_id(/*suffix*/ 78);
    let authority = ProductionAuthorityLease::from_verified_parts(
        agent.clone(),
        Sha256Digest::for_bytes(b"authored inventory fixture grant"),
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_secs()
            .checked_add(/*rhs*/ 3_600)
            .unwrap(),
        ProductionAuthorityToken::from_verified_bytes(b"authored inventory fixture token".to_vec())
            .unwrap(),
    )
    .unwrap();
    let revoked = Arc::new(AtomicBool::new(/*v*/ false));
    let owner = open_owner(
        &temp,
        authority.clone(),
        Arc::clone(&revoked),
        "inventory-fixture",
        /*generation*/ 1,
    )
    .await;
    let access = CognitiveAccess::agent_private(agent);
    for row in [
        record(
            "entity:a",
            InventoryCellKindV1::Event,
            /*effective_at*/ 10,
            json!(4),
        ),
        record(
            "entity:a",
            InventoryCellKindV1::Event,
            /*effective_at*/ 20,
            json!(9),
        ),
        record(
            "entity:a",
            InventoryCellKindV1::Semantic,
            /*effective_at*/ 10,
            json!({"reserve": 3, "pack": 2, "limit": 7}),
        ),
        record(
            "entity:a",
            InventoryCellKindV1::Semantic,
            /*effective_at*/ 20,
            json!({"reserve": 5, "pack": 3, "limit": 14}),
        ),
        record(
            "workflow:b",
            InventoryCellKindV1::Skill,
            /*effective_at*/ 20,
            json!({"program": [1, 2, 3, 6]}),
        ),
    ] {
        let receipt = owner
            .write_inventory_cell(
                &access,
                &CognitiveScope::AgentPrivate,
                &row,
                InventoryCellWriteModeV1::Create,
            )
            .await
            .unwrap();
        receipt.validate().unwrap();
    }
    Fixture {
        temp,
        owner,
        access,
        authority,
        revoked,
    }
}

pub(super) fn request(snapshot: &InventoryCellOwnerSnapshotV1) -> InventoryCellRequestV1 {
    InventoryCellRequestV1 {
        schema: "hepta.memory.inventory-request.v1".to_string(),
        query_id: id("query:inventory"),
        scope: snapshot.scope().clone(),
        text: "Apply workflow:b to entity:a".to_string(),
        at: 15,
        since: 10,
        max_cells: 3,
        max_hops: 3,
        max_steps: 4,
    }
}

pub(super) fn apply_route() -> InventoryCellRouteV1 {
    InventoryCellRouteV1 {
        operation: MemoryOperationV1::Apply,
        entity: Some(id("entity:a")),
        workflow: Some(id("workflow:b")),
    }
}

pub(super) fn read_binding(now_unix_seconds: i64) -> InventoryCellReadBindingV1 {
    InventoryCellReadBindingV1 {
        generation: ContractGenerationV1::new(/*value*/ 1).unwrap(),
        bundle_digest: digest(b"bundle"),
        now_unix_seconds,
    }
}

pub(super) fn claim(
    snapshot: &InventoryCellOwnerSnapshotV1,
    request: &InventoryCellRequestV1,
) -> InventoryCellReadoutV1 {
    let route = apply_route();
    InventoryCellReadoutV1 {
        schema: "hepta.memory.inventory-readout.v1".to_string(),
        result: MemoryReadoutV1 {
            schema: "hepta.memory.readout.v1".to_string(),
            query_id: request.query_id.clone(),
            operation: Some(route.operation),
            status: MemoryReadStatusV1::Ok,
            value: json!(0),
            source_ids: snapshot
                .required_sources(request, &route)
                .unwrap()
                .into_iter()
                .collect(),
            generation: ContractGenerationV1::new(/*value*/ 1).unwrap(),
            snapshot_digest: digest(b"bundle"),
            prediction_kind: MemoryPredictionKindV1::Mixed,
            cell_digests: vec![digest(b"policy"), digest(b"program")],
            hops: 3,
            elapsed_seconds: 0.0,
            reason: None,
        },
        route: Some(route),
    }
}
