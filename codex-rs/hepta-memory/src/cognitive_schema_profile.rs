//! Compiled historical schema profiles; no caller-supplied oracle or SQL.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use sha2::Digest;
use sha2::Sha256;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::migrate::Migration;

use super::super::CognitiveRecoveryAnchor;
use super::super::CognitiveRecoveryError;
use super::super::PROFILE;
use super::super::capture_profile;
use crate::cognitive_store::MIGRATOR;
use crate::cognitive_store::REQUIRED_SCHEMA_OBJECTS;
use crate::cognitive_store::REQUIRED_SCHEMA_ORACLE_SHA256;
use crate::framing::frame_part;

const ORACLE_15: &str = "046f23bab5d4c779735c762159c79e61cfe3a6a8a35e18ff8ec4f40e5c4e2be2";
const ORACLE_16: &str = "58b210d8065a05856a1e18ad37342a7b65b0f542909b85b1a7683c78e72db1e5";
// Immutable snapshot of the schema object registry at 935aaaff, migration 0015.
const OBJECTS_15: &[(&str, &str)] = &[
    ("shared_experience_use_events", "table"),
    ("shared_experience_use_no_update", "trigger"),
    ("shared_experience_use_no_delete", "trigger"),
    ("shared_experience_use_consumer_lookup", "index"),
    ("cognitive_meta", "table"),
    ("cognitive_meta_no_update", "trigger"),
    ("cognitive_meta_no_delete", "trigger"),
    ("source_ledger", "table"),
    ("source_ledger_no_update", "trigger"),
    ("source_ledger_no_delete", "trigger"),
    ("memory_revisions", "table"),
    ("memory_revisions_no_update", "trigger"),
    ("memory_revisions_no_delete", "trigger"),
    ("memory_citations", "table"),
    ("memory_citations_no_update", "trigger"),
    ("memory_citations_no_delete", "trigger"),
    ("memory_heads", "table"),
    ("memory_fts", "table"),
    ("kg_projection", "table"),
    ("kg_nodes", "table"),
    ("kg_edges", "table"),
    ("kg_entity_fts", "table"),
    ("memory_federation_events", "table"),
    ("memory_federation_events_no_update", "trigger"),
    ("memory_federation_events_no_delete", "trigger"),
    ("memory_federation_heads", "table"),
    ("memory_federation_consumer_heads", "index"),
    ("kg_revision_fact_sets", "table"),
    ("kg_revision_fact_sets_no_update", "trigger"),
    ("kg_revision_fact_sets_no_delete", "trigger"),
    ("kg_revision_entities", "table"),
    ("kg_revision_entities_declared_count", "trigger"),
    ("kg_revision_entities_no_update", "trigger"),
    ("kg_revision_entities_no_delete", "trigger"),
    ("kg_revision_entities_canonical_lookup", "index"),
    ("kg_revision_entities_citation_lookup", "index"),
    ("kg_revision_relations", "table"),
    ("kg_revision_relations_declared_count", "trigger"),
    ("kg_revision_relations_no_update", "trigger"),
    ("kg_revision_relations_no_delete", "trigger"),
    ("kg_revision_relations_from_entity_lookup", "index"),
    ("kg_revision_relations_to_entity_lookup", "index"),
    ("kg_revision_relations_canonical_lookup", "index"),
    ("kg_revision_relations_citation_lookup", "index"),
    ("kg_projection_generation_receipts", "table"),
    ("kg_projection_generation_receipts_scope_match", "trigger"),
    (
        "kg_projection_generation_receipts_fact_counts_match",
        "trigger",
    ),
    ("kg_projection_generation_receipts_no_update", "trigger"),
    ("kg_projection_generation_receipts_no_delete", "trigger"),
    ("kg_projection_generation_receipts_trigger_lookup", "index"),
    (
        "kg_projection_generation_receipts_scope_memory_generation",
        "index",
    ),
    ("kg_projection_generation_semantics", "table"),
    ("kg_projection_generation_semantics_no_update", "trigger"),
    ("kg_projection_generation_semantics_no_delete", "trigger"),
    ("kg_projection_generation_semantics_digest_lookup", "index"),
    ("kg_projection_current_semantics_on_update", "trigger"),
    ("kg_projection_generation_storage", "table"),
    ("kg_projection_generation_storage_no_update", "trigger"),
    ("kg_projection_generation_storage_no_delete", "trigger"),
    ("kg_projection_generation_storage_counts_match", "trigger"),
    ("kg_revision_entity_fts", "table"),
    ("kg_projection_node_entities", "table"),
    ("kg_projection_node_entities_no_update", "trigger"),
    ("kg_projection_node_entities_no_delete", "trigger"),
    ("kg_projection_node_entities_canonical_lookup", "index"),
    ("kg_nodes_no_update", "trigger"),
    ("kg_nodes_no_delete", "trigger"),
    ("kg_edges_no_update", "trigger"),
    ("kg_edges_no_delete", "trigger"),
    ("kg_projection_no_delete", "trigger"),
    ("kg_projection_scope_no_update", "trigger"),
    ("kg_projection_generation_monotonic", "trigger"),
    ("kg_projection_current_receipt_on_insert", "trigger"),
    ("kg_projection_current_receipt_on_update", "trigger"),
    ("cognitive_compact_events", "table"),
    ("cognitive_compact_events_no_update", "trigger"),
    ("cognitive_compact_events_no_delete", "trigger"),
    ("cognitive_compact_events_owner_lookup", "index"),
    ("cognitive_compact_events_lease_binding", "index"),
    ("cognitive_local_leases", "table"),
    ("cognitive_local_leases_no_update", "trigger"),
    ("cognitive_local_leases_no_delete", "trigger"),
    ("cognitive_local_leases_one_active", "index"),
    ("cognitive_local_leases_owner_lookup", "index"),
    ("cognitive_local_events", "table"),
    ("cognitive_local_events_no_update", "trigger"),
    ("cognitive_local_events_no_delete", "trigger"),
    ("cognitive_local_events_admission_occurrence", "index"),
    ("cognitive_local_events_transition_kind", "index"),
    ("cognitive_local_events_owner_lookup", "index"),
    ("cognitive_local_outbox", "table"),
    ("cognitive_local_outbox_no_update", "trigger"),
    ("cognitive_local_outbox_no_delete", "trigger"),
    ("cognitive_local_outbox_owner_lookup", "index"),
    ("cognitive_local_outbox_occurrence_lookup", "index"),
    ("cognitive_h7_trajectory_events", "table"),
    ("cognitive_h7_trajectory_events_no_update", "trigger"),
    ("cognitive_h7_trajectory_events_no_delete", "trigger"),
    (
        "cognitive_h7_trajectory_events_observation_guard",
        "trigger",
    ),
    ("cognitive_h7_trajectory_events_trajectory_lookup", "index"),
    ("cognitive_h7_trajectory_events_turn_lookup", "index"),
    ("cognitive_h7_trajectory_events_lease_binding", "index"),
    ("cognitive_h7_trajectory_events_causal_lookup", "index"),
    ("cognitive_h7_trajectory_events_occurrence_lookup", "index"),
    ("cognitive_h7_trajectory_events_receipt_lookup", "index"),
    ("cognitive_h7_trajectory_events_kind_lookup", "index"),
    ("cognitive_logical_turns", "table"),
    ("cognitive_logical_turns_no_update", "trigger"),
    ("cognitive_logical_turns_no_delete", "trigger"),
    ("cognitive_logical_turn_attempts", "table"),
    ("cognitive_logical_turn_attempts_no_update", "trigger"),
    ("cognitive_logical_turn_attempts_no_delete", "trigger"),
    ("cognitive_logical_turn_attempts_record_digest", "index"),
    ("cognitive_logical_turn_attempts_lookup", "index"),
    ("cognitive_logical_turn_attempts_attempt_lookup", "index"),
    ("cognitive_logical_turn_attempts_lease_lookup", "index"),
    ("cognitive_logical_turn_attempts_journal_lookup", "index"),
    ("cognitive_logical_turn_attempts_trajectory_lookup", "index"),
    ("cognitive_operation_ledger", "table"),
    ("cognitive_operation_ledger_no_update", "trigger"),
    ("cognitive_operation_ledger_no_delete", "trigger"),
    ("cognitive_operation_ledger_destination_lookup", "index"),
    ("cognitive_operation_ledger_lease_lookup", "index"),
    ("cognitive_operation_dispatch_claims", "table"),
    ("cognitive_operation_dispatch_claims_no_update", "trigger"),
    ("cognitive_operation_dispatch_claims_no_delete", "trigger"),
    ("cognitive_operation_dispatch_claims_active_lookup", "index"),
    ("cognitive_operation_dispatch_claims_expiry_lookup", "index"),
];
const OBJECTS_16_ADDITIONS: &[(&str, &str)] = &[
    ("cognitive_memory_cell_checkpoints", "table"),
    ("cognitive_memory_cell_checkpoints_no_update", "trigger"),
    ("cognitive_memory_cell_checkpoints_no_delete", "trigger"),
    ("cognitive_memory_cell_heads", "table"),
    ("cognitive_memory_cell_heads_no_delete", "trigger"),
    ("cognitive_memory_cell_heads_monotonic", "trigger"),
];

const ORACLE_17: &str = "9d1d514b78f8066e2738c698877980cc7bc8cd76c019b4db79e22520d2456453";
const ORACLE_21: &str = "9aba39d2c5eebd144332806cd0307fc64bf357003056cd3a955a88884abd9f44";
// Immutable current release registry through migration 0021. Its exact DDL
// oracle is independently verified; later schemas need a new explicit plan.
const OBJECTS_21: &[(&str, &str)] = &[
    ("cognitive_objective_sender_requests", "table"),
    ("cognitive_objective_sender_requests_no_update", "trigger"),
    ("cognitive_objective_sender_requests_no_delete", "trigger"),
    ("cognitive_objective_sender_events", "table"),
    ("cognitive_objective_sender_events_no_update", "trigger"),
    ("cognitive_objective_sender_events_no_delete", "trigger"),
    ("cognitive_objective_sender_events_append", "trigger"),
    ("cognitive_atomic_semantic_commits", "table"),
    ("cognitive_atomic_semantic_commits_no_update", "trigger"),
    ("cognitive_atomic_semantic_commits_no_delete", "trigger"),
    ("shared_experience_use_events", "table"),
    ("shared_experience_use_no_update", "trigger"),
    ("shared_experience_use_no_delete", "trigger"),
    ("shared_experience_use_consumer_lookup", "index"),
    ("cognitive_meta", "table"),
    ("cognitive_meta_no_update", "trigger"),
    ("cognitive_meta_no_delete", "trigger"),
    ("source_ledger", "table"),
    ("source_ledger_no_update", "trigger"),
    ("source_ledger_no_delete", "trigger"),
    ("memory_revisions", "table"),
    ("memory_revisions_no_update", "trigger"),
    ("memory_revisions_no_delete", "trigger"),
    ("memory_citations", "table"),
    ("memory_citations_no_update", "trigger"),
    ("memory_citations_no_delete", "trigger"),
    ("memory_heads", "table"),
    ("memory_fts", "table"),
    ("kg_projection", "table"),
    ("kg_nodes", "table"),
    ("kg_edges", "table"),
    ("kg_entity_fts", "table"),
    ("memory_federation_events", "table"),
    ("memory_federation_events_no_update", "trigger"),
    ("memory_federation_events_no_delete", "trigger"),
    ("memory_federation_heads", "table"),
    ("memory_federation_consumer_heads", "index"),
    ("kg_revision_fact_sets", "table"),
    ("kg_revision_fact_sets_no_update", "trigger"),
    ("kg_revision_fact_sets_no_delete", "trigger"),
    ("kg_revision_entities", "table"),
    ("kg_revision_entities_declared_count", "trigger"),
    ("kg_revision_entities_no_update", "trigger"),
    ("kg_revision_entities_no_delete", "trigger"),
    ("kg_revision_entities_canonical_lookup", "index"),
    ("kg_revision_entities_citation_lookup", "index"),
    ("kg_revision_relations", "table"),
    ("kg_revision_relations_declared_count", "trigger"),
    ("kg_revision_relations_no_update", "trigger"),
    ("kg_revision_relations_no_delete", "trigger"),
    ("kg_revision_relations_from_entity_lookup", "index"),
    ("kg_revision_relations_to_entity_lookup", "index"),
    ("kg_revision_relations_canonical_lookup", "index"),
    ("kg_revision_relations_citation_lookup", "index"),
    ("kg_projection_generation_receipts", "table"),
    ("kg_projection_generation_receipts_scope_match", "trigger"),
    (
        "kg_projection_generation_receipts_fact_counts_match",
        "trigger",
    ),
    ("kg_projection_generation_receipts_no_update", "trigger"),
    ("kg_projection_generation_receipts_no_delete", "trigger"),
    ("kg_projection_generation_receipts_trigger_lookup", "index"),
    (
        "kg_projection_generation_receipts_scope_memory_generation",
        "index",
    ),
    ("kg_projection_generation_semantics", "table"),
    ("kg_projection_generation_semantics_no_update", "trigger"),
    ("kg_projection_generation_semantics_no_delete", "trigger"),
    ("kg_projection_generation_semantics_digest_lookup", "index"),
    ("kg_projection_current_semantics_on_update", "trigger"),
    ("kg_projection_generation_storage", "table"),
    ("kg_projection_generation_storage_no_update", "trigger"),
    ("kg_projection_generation_storage_no_delete", "trigger"),
    ("kg_projection_generation_storage_counts_match", "trigger"),
    ("kg_revision_entity_fts", "table"),
    ("kg_projection_node_entities", "table"),
    ("kg_projection_node_entities_no_update", "trigger"),
    ("kg_projection_node_entities_no_delete", "trigger"),
    ("kg_projection_node_entities_canonical_lookup", "index"),
    ("kg_nodes_no_update", "trigger"),
    ("kg_nodes_no_delete", "trigger"),
    ("kg_edges_no_update", "trigger"),
    ("kg_edges_no_delete", "trigger"),
    ("kg_projection_no_delete", "trigger"),
    ("kg_projection_scope_no_update", "trigger"),
    ("kg_projection_generation_monotonic", "trigger"),
    ("kg_projection_current_receipt_on_insert", "trigger"),
    ("kg_projection_current_receipt_on_update", "trigger"),
    ("cognitive_compact_events", "table"),
    ("cognitive_compact_events_no_update", "trigger"),
    ("cognitive_compact_events_no_delete", "trigger"),
    ("cognitive_compact_events_owner_lookup", "index"),
    ("cognitive_compact_events_lease_binding", "index"),
    ("cognitive_local_leases", "table"),
    ("cognitive_local_leases_no_update", "trigger"),
    ("cognitive_local_leases_no_delete", "trigger"),
    ("cognitive_local_leases_one_active", "index"),
    ("cognitive_local_leases_owner_lookup", "index"),
    ("cognitive_local_events", "table"),
    ("cognitive_local_events_no_update", "trigger"),
    ("cognitive_local_events_no_delete", "trigger"),
    ("cognitive_local_events_admission_occurrence", "index"),
    ("cognitive_local_events_transition_kind", "index"),
    ("cognitive_local_events_owner_lookup", "index"),
    ("cognitive_local_outbox", "table"),
    ("cognitive_local_outbox_no_update", "trigger"),
    ("cognitive_local_outbox_no_delete", "trigger"),
    ("cognitive_local_outbox_owner_lookup", "index"),
    ("cognitive_local_outbox_occurrence_lookup", "index"),
    ("cognitive_h7_trajectory_events", "table"),
    ("cognitive_h7_trajectory_events_no_update", "trigger"),
    ("cognitive_h7_trajectory_events_no_delete", "trigger"),
    (
        "cognitive_h7_trajectory_events_observation_guard",
        "trigger",
    ),
    ("cognitive_h7_trajectory_events_trajectory_lookup", "index"),
    ("cognitive_h7_trajectory_events_turn_lookup", "index"),
    ("cognitive_h7_trajectory_events_lease_binding", "index"),
    ("cognitive_h7_trajectory_events_causal_lookup", "index"),
    ("cognitive_h7_trajectory_events_occurrence_lookup", "index"),
    ("cognitive_h7_trajectory_events_receipt_lookup", "index"),
    ("cognitive_h7_trajectory_events_kind_lookup", "index"),
    ("cognitive_logical_turns", "table"),
    ("cognitive_logical_turns_no_update", "trigger"),
    ("cognitive_logical_turns_no_delete", "trigger"),
    ("cognitive_logical_turn_attempts", "table"),
    ("cognitive_logical_turn_attempts_no_update", "trigger"),
    ("cognitive_logical_turn_attempts_no_delete", "trigger"),
    ("cognitive_logical_turn_attempts_record_digest", "index"),
    ("cognitive_logical_turn_attempts_lookup", "index"),
    ("cognitive_logical_turn_attempts_attempt_lookup", "index"),
    ("cognitive_logical_turn_attempts_lease_lookup", "index"),
    ("cognitive_logical_turn_attempts_journal_lookup", "index"),
    ("cognitive_logical_turn_attempts_trajectory_lookup", "index"),
    ("cognitive_operation_ledger", "table"),
    ("cognitive_operation_ledger_no_update", "trigger"),
    ("cognitive_operation_ledger_no_delete", "trigger"),
    ("cognitive_operation_ledger_destination_lookup", "index"),
    ("cognitive_operation_ledger_lease_lookup", "index"),
    ("cognitive_operation_dispatch_claims", "table"),
    ("cognitive_operation_dispatch_claims_no_update", "trigger"),
    ("cognitive_operation_dispatch_claims_no_delete", "trigger"),
    ("cognitive_operation_dispatch_claims_active_lookup", "index"),
    ("cognitive_operation_dispatch_claims_expiry_lookup", "index"),
    ("cognitive_operation_destination_terminal", "table"),
    (
        "cognitive_operation_destination_terminal_no_update",
        "trigger",
    ),
    (
        "cognitive_operation_destination_terminal_no_delete",
        "trigger",
    ),
    (
        "cognitive_operation_destination_terminal_disposition_lookup",
        "index",
    ),
    ("cognitive_operation_pre_boundary_rejections", "table"),
    (
        "cognitive_operation_pre_boundary_rejections_no_update",
        "trigger",
    ),
    (
        "cognitive_operation_pre_boundary_rejections_no_delete",
        "trigger",
    ),
    ("cognitive_local_outbox_hos2_delivery", "index"),
];

pub(super) struct SchemaProfile {
    pub(super) version: i64,
    pub(super) oracle: &'static str,
    pub(super) objects: Vec<(&'static str, &'static str)>,
    // The reviewed historical fork assigned checkpoint/type migrations 16/17.
    // Current release history already owns 16..21; it must never be replaced.
    legacy_fork: bool,
}

pub(super) fn historical(
    anchor: &CognitiveRecoveryAnchor,
) -> Result<SchemaProfile, CognitiveRecoveryError> {
    if anchor.profile != PROFILE {
        return Err(CognitiveRecoveryError::Invalid(
            "unsupported historical recovery profile".into(),
        ));
    }
    let mut objects = OBJECTS_15.to_vec();
    let (version, oracle, legacy_fork) = match anchor.schema_digest.as_str() {
        ORACLE_15 => (15, ORACLE_15, false),
        ORACLE_16 => {
            objects.extend_from_slice(OBJECTS_16_ADDITIONS);
            (16, ORACLE_16, true)
        }
        ORACLE_17 => {
            objects.extend_from_slice(OBJECTS_16_ADDITIONS);
            objects.push(("memory_revisions_kind_predecessor", "trigger"));
            (17, ORACLE_17, true)
        }
        ORACLE_21 => {
            objects = OBJECTS_21.to_vec();
            (21, ORACLE_21, false)
        }
        _ => {
            return Err(CognitiveRecoveryError::Invalid(
                "schema is not an approved upgrade predecessor".into(),
            ));
        }
    };
    Ok(SchemaProfile {
        version,
        oracle,
        objects,
        legacy_fork,
    })
}

pub(super) fn current() -> Result<SchemaProfile, CognitiveRecoveryError> {
    // Future migrations require an explicit upgrade-policy review.
    if MIGRATOR.iter().last().map(|migration| migration.version) != Some(24) {
        return Err(CognitiveRecoveryError::Invalid(
            "compiled upgrade target is not approved".into(),
        ));
    }
    Ok(SchemaProfile {
        version: 24,
        oracle: REQUIRED_SCHEMA_ORACLE_SHA256,
        objects: REQUIRED_SCHEMA_OBJECTS.to_vec(),
        legacy_fork: false,
    })
}

fn ledger_entries(profile: &SchemaProfile) -> Result<Vec<Migration>, CognitiveRecoveryError> {
    let prefix = if profile.legacy_fork {
        15
    } else {
        profile.version
    };
    let mut entries: Vec<Migration> = MIGRATOR
        .iter()
        .filter(|migration| migration.version <= prefix)
        .cloned()
        .collect();
    if profile.legacy_fork {
        for (historical, current) in [(16, 22), (17, 23)] {
            if historical <= profile.version {
                let mut migration = MIGRATOR
                    .iter()
                    .find(|migration| migration.version == current)
                    .cloned()
                    .ok_or_else(|| {
                        CognitiveRecoveryError::Invalid(
                            "compiled historical migration bytes are absent".into(),
                        )
                    })?;
                migration.version = historical;
                entries.push(migration);
            }
        }
    }
    if entries.len() != profile.version as usize
        || entries
            .iter()
            .enumerate()
            .any(|(index, migration)| migration.version != index as i64 + 1)
    {
        return Err(CognitiveRecoveryError::Invalid(
            "compiled upgrade lineage is not exact".into(),
        ));
    }
    Ok(entries)
}

pub(super) fn plan_digest(
    old: &SchemaProfile,
    new: &SchemaProfile,
) -> Result<Sha256Digest, CognitiveRecoveryError> {
    if old.version >= new.version {
        return Err(CognitiveRecoveryError::Invalid(
            "upgrade must advance an approved schema version".into(),
        ));
    }
    let mut hash = Sha256::new();
    frame_part(&mut hash, b"hepta:cognitive:schema-upgrade-plan:v1");
    for profile in [old, new] {
        frame_part(&mut hash, &profile.version.to_be_bytes());
        frame_part(&mut hash, profile.oracle.as_bytes());
    }
    // Bind both exact ledgers and the explicitly approved historical relocation.
    // An old transition cannot silently authorize this new upgrade ceremony.
    frame_part(&mut hash, b"exact-historical-and-current-lineages:v2");
    for profile in [old, new] {
        let entries = ledger_entries(profile)?;
        frame_part(&mut hash, &(entries.len() as u64).to_be_bytes());
        for migration in entries {
            frame_part(&mut hash, &migration.version.to_be_bytes());
            frame_part(&mut hash, migration.description.as_bytes());
            frame_part(&mut hash, &migration.checksum);
        }
    }
    if old.legacy_fork {
        for (historical, current) in [(16_i64, 22_i64), (17, 23)] {
            if historical <= old.version {
                frame_part(&mut hash, &historical.to_be_bytes());
                frame_part(&mut hash, &current.to_be_bytes());
            }
        }
    }
    Ok(Sha256Digest::from_sha256_output(hash.finalize()))
}

async fn verify_ledger(
    connection: &mut SqliteConnection,
    profile: &SchemaProfile,
) -> Result<(), CognitiveRecoveryError> {
    // Read one row beyond the explicitly approved 24-migration target so an
    // unapproved suffix cannot be hidden by the bounded query.
    let rows = sqlx::query("SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version LIMIT 25")
        .fetch_all(&mut *connection).await.map_err(indeterminate)?;
    let compiled = ledger_entries(profile)?;
    if rows.len() != compiled.len() {
        return Err(CognitiveRecoveryError::Indeterminate(
            "historical migration ledger is not the exact compiled lineage".into(),
        ));
    }
    for (row, migration) in rows.iter().zip(compiled) {
        if row.try_get::<i64, _>("version").map_err(indeterminate)? != migration.version
            || row
                .try_get::<String, _>("description")
                .map_err(indeterminate)?
                != migration.description.as_ref()
            || !row.try_get::<bool, _>("success").map_err(indeterminate)?
            || row
                .try_get::<Vec<u8>, _>("checksum")
                .map_err(indeterminate)?
                .as_slice()
                != migration.checksum.as_ref()
        {
            return Err(CognitiveRecoveryError::Indeterminate(
                "historical migration ledger checksum or identity differs".into(),
            ));
        }
    }
    Ok(())
}

async fn integrity(connection: &mut SqliteConnection) -> Result<(), CognitiveRecoveryError> {
    let integrity: Vec<String> = sqlx::query_scalar("PRAGMA integrity_check(1)")
        .fetch_all(&mut *connection)
        .await
        .map_err(indeterminate)?;
    if integrity != ["ok"] {
        return Err(CognitiveRecoveryError::Indeterminate(
            "schema upgrade image failed SQLite integrity_check".into(),
        ));
    }
    Ok(())
}

pub(super) async fn capture_verified(
    pool: &SqlitePool,
    owner: &AgentId,
    profile: &SchemaProfile,
) -> Result<CognitiveRecoveryAnchor, CognitiveRecoveryError> {
    let mut tx = pool.begin().await.map_err(indeterminate)?;
    // The unchanged bounded capture binds every table, all six ledger columns,
    // complete logical schema, current tombstones, quick_check and foreign keys.
    let anchor = capture_profile(&mut tx, owner, &profile.objects, profile.oracle)
        .await
        .map_err(indeterminate)?;
    verify_ledger(&mut tx, profile).await?;
    integrity(&mut tx).await?;
    tx.rollback().await.map_err(indeterminate)?;
    Ok(anchor)
}

pub(super) async fn migrate_verified(
    pool: &SqlitePool,
    owner: &AgentId,
    old: &SchemaProfile,
    new: &SchemaProfile,
    expected: &CognitiveRecoveryAnchor,
) -> Result<CognitiveRecoveryAnchor, CognitiveRecoveryError> {
    let mut tx = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(indeterminate)?;
    verify_ledger(&mut tx, old).await?;
    let observed = capture_profile(&mut tx, owner, &old.objects, old.oracle)
        .await
        .map_err(indeterminate)?;
    if observed != *expected {
        return Err(CognitiveRecoveryError::AccessDenied(
            "historical owner changed before the explicit upgrade".into(),
        ));
    }
    if old.legacy_fork {
        // Only this verified PRIVATE image is changed. Preserve description,
        // installed_on, success, checksum and execution_time byte-for-byte.
        for (historical, current) in [(16, 22), (17, 23)] {
            if historical <= old.version {
                let migration = MIGRATOR
                    .iter()
                    .find(|migration| migration.version == current)
                    .ok_or_else(|| {
                        CognitiveRecoveryError::Invalid(
                            "compiled historical migration bytes are absent".into(),
                        )
                    })?;
                let result = sqlx::query(
                    "UPDATE _sqlx_migrations SET version = ? WHERE version = ? AND description = ? AND success = 1 AND checksum = ?"
                ).bind(current).bind(historical).bind(migration.description.as_ref())
                    .bind(migration.checksum.as_ref())
                    .execute(&mut *tx).await.map_err(indeterminate)?;
                if result.rows_affected() != 1 {
                    return Err(CognitiveRecoveryError::Indeterminate(
                        "historical migration relocation did not match exactly one row".into(),
                    ));
                }
            }
        }
    }
    // SQLx validates every known applied checksum and applies each missing
    // version, including 16..21 below the relocated 22/23. No skip/ignore flag.
    MIGRATOR
        .run_direct(/*target*/ None, &mut *tx, /*skip*/ false)
        .await
        .map_err(indeterminate)?;
    verify_ledger(&mut tx, new).await?;
    let anchor = capture_profile(&mut tx, owner, &new.objects, new.oracle)
        .await
        .map_err(indeterminate)?;
    integrity(&mut tx).await?;
    tx.commit().await.map_err(indeterminate)?;
    Ok(anchor)
}

pub(super) fn indeterminate(error: impl std::fmt::Display) -> CognitiveRecoveryError {
    CognitiveRecoveryError::Indeterminate(error.to_string())
}

#[cfg(test)]
#[path = "cognitive_schema_profile_tests.rs"]
mod tests;
