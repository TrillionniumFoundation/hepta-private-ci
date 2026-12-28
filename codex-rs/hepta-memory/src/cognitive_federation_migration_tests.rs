//! Normal lifecycle and migration regression coverage for the reserved terminal slot.
use pretty_assertions::assert_eq;

use super::*;
use crate::FederatedMemoryReader;
use crate::FederationCapabilityState;
use crate::FederationConsumerAccess;
use crate::FederationGrantRequest;
use crate::FederationGrantScope;
use crate::MAX_FEDERATION_CAPABILITY_REVISIONS;
use crate::RetrievalRequest;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::workspace;

const TERMINAL_MIGRATION: &str =
    include_str!("../migrations/0027_federation_terminal_revision.sql");
static ORIGINAL_TERMINAL_HISTORY: sqlx::migrate::Migrator =
    sqlx::migrate!("./historical_migrations/federation");

type EventRow = (
    String,
    i64,
    i64,
    String,
    String,
    String,
    Option<String>,
    String,
    String,
    i64,
    i64,
    i64,
);

#[derive(Debug, PartialEq)]
struct FederationImage {
    events: Vec<EventRow>,
    heads: Vec<(String, i64)>,
}

async fn federation_image(pool: &SqlitePool) -> FederationImage {
    let events = sqlx::query_as(
        "SELECT capability_id, revision, generation, owner_agent_id, consumer_agent_id,
                scope_kind, owner_workspace_sha256, consumer_workspace_sha256, action,
                effective_at_unix_seconds, expires_at_unix_seconds, recorded_at_unix_seconds
         FROM memory_federation_events ORDER BY capability_id, revision",
    )
    .fetch_all(pool)
    .await
    .expect("all immutable federation fields");
    let heads = sqlx::query_as(
        "SELECT capability_id, revision FROM memory_federation_heads ORDER BY capability_id",
    )
    .fetch_all(pool)
    .await
    .expect("all federation heads");
    FederationImage { events, heads }
}

async fn schema_image(pool: &SqlitePool) -> Vec<(String, String, String, Option<String>)> {
    sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name, tbl_name",
    )
    .fetch_all(pool)
    .await
    .expect("complete logical schema")
}

async fn ledger_image(pool: &SqlitePool) -> Vec<(i64, String, String, bool, Vec<u8>, i64)> {
    sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .expect("complete migration ledger")
}

async fn legacy_owner(
    temp: &tempfile::TempDir,
    owner: &AgentId,
    last_legacy_migration: i64,
) -> (CognitiveStore, HeptaAgentLayout) {
    let owner_layout = layout(temp, owner);
    let pool = open_v2_test_pool(&owner_layout)
        .await
        .expect("original migration-2 fixture");
    MIGRATOR
        .run_to(last_legacy_migration, &pool)
        .await
        .expect("unchanged requested legacy migration lineage");
    // This is a private fixture before the latest migration, not a public
    // read-only handle or a bypass in ordinary store opening.
    let store = CognitiveStore {
        pool,
        observation_pool: None,
        checkpoint_barrier: None,
        bound_publication: None,
        owner_agent_id: owner.clone(),
        path: owner_layout.cognitive_root().join(COGNITIVE_DB_FILENAME),
        commit_gate: CognitiveCommitGate::default(),
        _open_guard: None,
        local_lease_clock: crate::cognitive_store::lease_clock::LocalLeaseClock::default(),
    };
    (store, owner_layout)
}

fn request(consumer: &AgentId, revision: u64) -> FederationGrantRequest {
    let effective = i64::try_from(revision).expect("bounded revision") * 10;
    FederationGrantRequest {
        consumer_agent_id: consumer.clone(),
        scope: FederationGrantScope::new(
            CognitiveScope::WorkspacePrivate {
                workspace_sha256: workspace("terminal.owner"),
            },
            workspace("terminal.consumer"),
        ),
        effective_at_unix_seconds: effective,
        expires_at_unix_seconds: effective + 10,
    }
}

#[tokio::test]
async fn federation_last_active_revision_survives_migration_and_can_terminate() {
    let temp = tempfile::tempdir().expect("fixture");
    let owner_id = agent_id(/*suffix*/ 71);
    let consumer_id = agent_id(/*suffix*/ 72);
    let (legacy, owner_layout) = legacy_owner(&temp, &owner_id, /*last_legacy_migration*/ 16).await;
    let access = CognitiveAccess::workspace_private(owner_id.clone(), workspace("terminal.owner"));
    let first = legacy
        .grant_federated_recall(&access, &request(&consumer_id, /*revision*/ 1))
        .await
        .expect("initial owner grant");
    let mut last = first.clone();
    // Exercise real authorized renewals. Adjacent validity windows never overlap.
    for revision in 2..=MAX_FEDERATION_CAPABILITY_REVISIONS {
        last = legacy
            .grant_federated_recall(&access, &request(&consumer_id, revision))
            .await
            .expect("bounded ordinary renewal");
        assert_eq!(last.revision(), revision);
        assert_eq!(last.generation(), revision);
    }
    let next = request(&consumer_id, MAX_FEDERATION_CAPABILITY_REVISIONS + 1);
    assert!(matches!(
        legacy.grant_federated_recall(&access, &next).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    sqlx::query("CREATE INDEX federation_unrelated_index ON memory_heads(revision)")
        .execute(&legacy.pool)
        .await
        .expect("unrelated legal schema extension");
    let before = federation_image(&legacy.pool).await;
    let old_ledger = ledger_image(&legacy.pool).await;
    assert_eq!(
        before.events.len(),
        MAX_FEDERATION_CAPABILITY_REVISIONS as usize
    );
    legacy.close().await;

    let store = CognitiveStore::open(&owner_layout)
        .await
        .expect("ordinary open applies forward migration and exact schema oracle");
    assert_eq!(federation_image(&store.pool).await, before);
    let ledger = ledger_image(&store.pool).await;
    assert_eq!(&ledger[..old_ledger.len()], old_ledger.as_slice());
    assert_eq!(ledger.last().expect("migration-27 ledger").0, 27);
    let extension: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'federation_unrelated_index'",
    )
    .fetch_one(&store.pool)
    .await
    .expect("unrelated index retained");
    assert_eq!(extension, 1);
    assert!(matches!(
        store.grant_federated_recall(&access, &next).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let now = i64::try_from(MAX_FEDERATION_CAPABILITY_REVISIONS).expect("bounded") * 10 + 1;
    let reader = FederatedMemoryReader::discover(&owner_layout, &consumer_id, now)
        .await
        .expect("last active grant decodes")
        .pop()
        .expect("one current reader");
    let consumer =
        FederationConsumerAccess::new(consumer_id.clone(), workspace("terminal.consumer"));
    reader
        .retrieve(&consumer, &RetrievalRequest::new("capacity", now))
        .await
        .expect("active reader remains usable");
    assert!(matches!(
        store
            .revoke_federated_recall(
                &CognitiveAccess::workspace_private(owner_id.clone(), workspace("other.owner")),
                &last,
                now,
            )
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    assert!(matches!(
        store
            .revoke_federated_recall(
                &CognitiveAccess::agent_private(consumer_id.clone()),
                &last,
                now,
            )
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    assert!(matches!(
        store.revoke_federated_recall(&access, &first, now).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    // SQLite independently reserves the extra slot for a terminal event.
    let mut transaction = store.pool.begin().await.expect("constraint transaction");
    let ordinary_overflow = sqlx::query(
        "INSERT INTO memory_federation_events
         SELECT capability_id, revision + 1, generation + 1, owner_agent_id, consumer_agent_id,
                scope_kind, owner_workspace_sha256, consumer_workspace_sha256, action,
                effective_at_unix_seconds, expires_at_unix_seconds, recorded_at_unix_seconds
         FROM memory_federation_events WHERE capability_id = ? AND revision = ?",
    )
    .bind(last.id().as_str())
    .bind(i64::try_from(last.revision()).expect("bounded"))
    .execute(&mut *transaction)
    .await;
    assert!(ordinary_overflow.is_err());
    transaction.rollback().await.expect("constraint rollback");
    assert_eq!(federation_image(&store.pool).await, before);

    let terminal = store
        .revoke_federated_recall_by_id(&access, last.id(), now)
        .await
        .expect("last grant has a reserved terminal successor");
    assert_eq!(terminal.capability_id, *last.id());
    assert_eq!(terminal.generation, last.generation());
    assert_eq!(terminal.revision, MAX_FEDERATION_CAPABILITY_REVISIONS + 1);
    let status = store
        .federation_capability_status(last.id())
        .await
        .expect("terminal decode")
        .expect("terminal head");
    assert_eq!(status.state, FederationCapabilityState::Revoked);
    assert_eq!(status.capability.revision(), terminal.revision);
    assert_eq!(status.capability.generation(), last.generation());
    assert!(matches!(
        reader
            .retrieve(&consumer, &RetrievalRequest::new("capacity", now))
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    assert!(
        FederatedMemoryReader::discover(&owner_layout, &consumer_id, now)
            .await
            .expect("revoked discover")
            .is_empty()
    );
    assert!(matches!(
        store.revoke_federated_recall(&access, &last, now).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    assert!(matches!(
        store
            .revoke_federated_recall_by_id(&access, last.id(), now)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    assert!(matches!(
        store.grant_federated_recall(&access, &next).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let after = federation_image(&store.pool).await;
    assert_eq!(
        &after.events[..before.events.len()],
        before.events.as_slice()
    );
    assert_eq!(after.events.len(), before.events.len() + 1);
    assert_eq!(after.events.last().expect("terminal row").8, "revoke");
    assert_eq!(after.heads, vec![(last.id().as_str().to_string(), 1025)]);
    drop(reader);
    store.close().await;

    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("terminal survives ordinary reopen");
    assert_eq!(federation_image(&reopened.pool).await, after);
    assert_eq!(
        reopened
            .federation_capability_status(last.id())
            .await
            .expect("reopened status")
            .expect("retained identity")
            .state,
        FederationCapabilityState::Revoked
    );
    assert!(matches!(
        reopened.grant_federated_recall(&access, &next).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let anchor = reopened
        .recovery_anchor()
        .await
        .expect("new current schema witness");
    assert_eq!(anchor.schema_digest.as_str(), REQUIRED_SCHEMA_ORACLE_SHA256);
    reopened.close().await;
}

#[tokio::test]
async fn federation_forward_rebuild_rolls_back_without_changing_history_or_ledger() {
    let temp = tempfile::tempdir().expect("fixture");
    let owner = agent_id(/*suffix*/ 73);
    let consumer = agent_id(/*suffix*/ 74);
    let (store, _) = legacy_owner(&temp, &owner, /*last_legacy_migration*/ 26).await;
    let access = CognitiveAccess::workspace_private(owner, workspace("terminal.owner"));
    let initial = store
        .grant_federated_recall(&access, &request(&consumer, /*revision*/ 1))
        .await
        .expect("initial grant");
    store
        .revoke_federated_recall(&access, &initial, /*revoked_at_unix_seconds*/ 11)
        .await
        .expect("ordinary revoke");
    let renewed = store
        .grant_federated_recall(&access, &request(&consumer, /*revision*/ 3))
        .await
        .expect("ordinary post-revoke grant remains eligible");
    assert_eq!((renewed.revision(), renewed.generation()), (3, 2));
    let before = federation_image(&store.pool).await;
    let schema = schema_image(&store.pool).await;
    let ledger = ledger_image(&store.pool).await;
    let mut tx = store.pool.begin().await.expect("migration transaction");
    sqlx::raw_sql(TERMINAL_MIGRATION)
        .execute(&mut *tx)
        .await
        .expect("normal forward SQL");
    tx.rollback().await.expect("explicit migration rollback");
    assert_eq!(federation_image(&store.pool).await, before);
    assert_eq!(schema_image(&store.pool).await, schema);
    assert_eq!(ledger_image(&store.pool).await, ledger);
    store.close().await;
}

#[tokio::test]
async fn federation_extension_guard_preserves_custom_objects_and_prior_migration_state() {
    let temp = tempfile::tempdir().expect("fixture");
    let owner = agent_id(/*suffix*/ 75);
    let (store, _) = legacy_owner(&temp, &owner, /*last_legacy_migration*/ 26).await;
    sqlx::raw_sql(
        "CREATE INDEX federation_local_extension ON memory_federation_events(generation);
         CREATE TRIGGER federation_local_observation AFTER INSERT ON memory_federation_heads
         BEGIN SELECT 1; END;",
    )
    .execute(&store.pool)
    .await
    .expect("legal local extensions");
    let schema = schema_image(&store.pool).await;
    let ledger = ledger_image(&store.pool).await;
    let before = federation_image(&store.pool).await;
    assert!(MIGRATOR.run(&store.pool).await.is_err());
    assert_eq!(schema_image(&store.pool).await, schema);
    assert_eq!(ledger_image(&store.pool).await, ledger);
    assert_eq!(federation_image(&store.pool).await, before);
    store.close().await;
}

#[tokio::test]
async fn federation_current_migration_26_upgrades_without_rewriting_history_or_other_schema() {
    let temp = tempfile::tempdir().expect("fixture");
    let owner_id = agent_id(/*suffix*/ 76);
    let consumer_id = agent_id(/*suffix*/ 77);
    let (legacy, owner_layout) = legacy_owner(&temp, &owner_id, /*last_legacy_migration*/ 26).await;
    let access = CognitiveAccess::workspace_private(owner_id.clone(), workspace("terminal.owner"));
    let initial = legacy
        .grant_federated_recall(&access, &request(&consumer_id, /*revision*/ 1))
        .await
        .expect("current-lineage grant");
    legacy
        .revoke_federated_recall(&access, &initial, /*revoked_at_unix_seconds*/ 11)
        .await
        .expect("current-lineage revoke");
    let renewed = legacy
        .grant_federated_recall(&access, &request(&consumer_id, /*revision*/ 3))
        .await
        .expect("current-lineage renewed grant");
    assert_eq!((renewed.revision(), renewed.generation()), (3, 2));
    let before = federation_image(&legacy.pool).await;
    let before_ledger = ledger_image(&legacy.pool).await;
    let before_schema = unrelated_schema_image(&legacy.pool).await;
    assert_eq!(
        before_ledger.last().expect("current migration-26 ledger").0,
        26
    );
    legacy.close().await;

    let store = CognitiveStore::open(&owner_layout)
        .await
        .expect("current migration-26 store upgrades normally");
    assert_eq!(federation_image(&store.pool).await, before);
    assert_eq!(unrelated_schema_image(&store.pool).await, before_schema);
    let after_ledger = ledger_image(&store.pool).await;
    assert_eq!(after_ledger.len(), before_ledger.len() + 1);
    assert_eq!(
        &after_ledger[..before_ledger.len()],
        before_ledger.as_slice()
    );
    assert_eq!(after_ledger.last().expect("new migration-27 ledger").0, 27);
    let terminal = store
        .revoke_federated_recall_by_id(&access, renewed.id(), /*revoked_at_unix_seconds*/ 31)
        .await
        .expect("current grant keeps its exact owner and terminal path");
    assert_eq!(terminal.capability_id, *renewed.id());
    assert_eq!((terminal.revision, terminal.generation), (4, 2));
    let after = federation_image(&store.pool).await;
    assert_eq!(
        &after.events[..before.events.len()],
        before.events.as_slice()
    );
    assert_eq!(after.events.len(), before.events.len() + 1);
    assert_eq!(after.heads, vec![(renewed.id().as_str().to_string(), 4)]);
    assert_eq!(after.events.last().expect("appended revoke").8, "revoke");
    let anchor = store
        .recovery_anchor()
        .await
        .expect("current exact schema witness");
    assert_eq!(anchor.schema_digest.as_str(), REQUIRED_SCHEMA_ORACLE_SHA256);
    store.close().await;

    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("current-lineage migrated store reopens");
    assert_eq!(federation_image(&reopened.pool).await, after);
    assert_eq!(ledger_image(&reopened.pool).await, after_ledger);
    assert_eq!(unrelated_schema_image(&reopened.pool).await, before_schema);
    assert_eq!(
        reopened
            .federation_capability_status(renewed.id())
            .await
            .expect("reopened current status")
            .expect("same retained capability")
            .state,
        FederationCapabilityState::Revoked
    );
    reopened.close().await;
}

async fn unrelated_schema_image(
    pool: &SqlitePool,
) -> Vec<(String, String, String, Option<String>)> {
    schema_image(pool)
        .await
        .into_iter()
        .filter(|(kind, name, _, _)| {
            !(kind == "table"
                && matches!(
                    name.as_str(),
                    "memory_federation_events" | "memory_federation_heads"
                ))
        })
        .collect()
}

#[tokio::test]
async fn federation_inbound_foreign_keys_preserve_extension_rows_and_migration_state() {
    for (owner_suffix, consumer_suffix, create_extension) in [
        (
            78,
            79,
            "CREATE TABLE federation_external_reference (
                 row_id TEXT PRIMARY KEY,
                 capability_id TEXT NOT NULL,
                 revision INTEGER NOT NULL,
                 payload TEXT NOT NULL,
                 FOREIGN KEY (capability_id, revision)
                     REFERENCES MEMORY_FEDERATION_EVENTS(capability_id, revision)
                     ON DELETE CASCADE
             ) STRICT",
        ),
        (
            80,
            81,
            "CREATE TABLE federation_external_reference (
                 row_id TEXT PRIMARY KEY,
                 capability_id TEXT NOT NULL,
                 revision INTEGER NOT NULL,
                 payload TEXT NOT NULL,
                 FOREIGN KEY (capability_id)
                     REFERENCES Memory_Federation_Heads(capability_id)
                     ON DELETE CASCADE
             ) STRICT",
        ),
    ] {
        let temp = tempfile::tempdir().expect("extension fixture");
        let owner = agent_id(owner_suffix);
        let consumer = agent_id(consumer_suffix);
        let (store, _) = legacy_owner(&temp, &owner, /*last_legacy_migration*/ 26).await;
        let access = CognitiveAccess::workspace_private(owner, workspace("terminal.owner"));
        let grant = store
            .grant_federated_recall(&access, &request(&consumer, /*revision*/ 1))
            .await
            .expect("real owner grant for the external reference");
        let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
            .fetch_one(&store.pool)
            .await
            .expect("actual foreign-key enforcement");
        assert_eq!(foreign_keys, 1);
        sqlx::raw_sql(create_extension)
            .execute(&store.pool)
            .await
            .expect("valid user extension with an incoming cascade");
        sqlx::query(
            "INSERT INTO federation_external_reference
                 (row_id, capability_id, revision, payload)
             VALUES ('extension-row', ?, ?, 'user-data-must-survive')",
        )
        .bind(grant.id().as_str())
        .bind(i64::try_from(grant.revision()).expect("bounded revision"))
        .execute(&store.pool)
        .await
        .expect("actual user data references the owner grant");
        let external_before: Vec<(String, String, i64, String)> = sqlx::query_as(
            "SELECT row_id, capability_id, revision, payload
             FROM federation_external_reference ORDER BY row_id",
        )
        .fetch_all(&store.pool)
        .await
        .expect("complete user extension records");
        assert_eq!(
            external_before,
            vec![(
                "extension-row".to_string(),
                grant.id().as_str().to_string(),
                1,
                "user-data-must-survive".to_string(),
            )]
        );
        assert!(
            sqlx::query("PRAGMA foreign_key_check")
                .fetch_all(&store.pool)
                .await
                .expect("valid external dependency")
                .is_empty()
        );
        let before = federation_image(&store.pool).await;
        let schema = schema_image(&store.pool).await;
        let ledger = ledger_image(&store.pool).await;

        let error = MIGRATOR
            .run(&store.pool)
            .await
            .expect_err("refuse the unowned incoming dependency before rebuilding");
        assert!(matches!(
            error,
            sqlx::migrate::MigrateError::ExecuteMigration(_, 27)
        ));
        let external_after: Vec<(String, String, i64, String)> = sqlx::query_as(
            "SELECT row_id, capability_id, revision, payload
             FROM federation_external_reference ORDER BY row_id",
        )
        .fetch_all(&store.pool)
        .await
        .expect("user extension data remains readable");
        assert_eq!(external_after, external_before);
        assert_eq!(federation_image(&store.pool).await, before);
        assert_eq!(schema_image(&store.pool).await, schema);
        assert_eq!(ledger_image(&store.pool).await, ledger);
        assert!(
            sqlx::query("PRAGMA foreign_key_check")
                .fetch_all(&store.pool)
                .await
                .expect("external dependency remains valid")
                .is_empty()
        );
        store.close().await;
    }
}

#[tokio::test]
async fn original_donor_0017_is_rejected_without_relabelling_or_changing_owner_data() {
    let temp = tempfile::tempdir().expect("original donor fixture");
    let owner = agent_id(/*suffix*/ 82);
    let consumer = agent_id(/*suffix*/ 83);
    let (store, owner_layout) = legacy_owner(&temp, &owner, /*last_legacy_migration*/ 16).await;
    let mut original = MIGRATOR
        .iter()
        .filter(|migration| migration.version <= 16)
        .cloned()
        .collect::<Vec<_>>();
    original.extend(ORIGINAL_TERMINAL_HISTORY.iter().cloned());
    sqlx::migrate::Migrator::with_migrations(original)
        .run(&store.pool)
        .await
        .expect("the unchanged donor SQL and checksum actually ran as migration 17");
    store
        .grant_federated_recall(
            &CognitiveAccess::workspace_private(owner, workspace("terminal.owner")),
            &request(&consumer, /*revision*/ 1),
        )
        .await
        .expect("actual owner data on the original donor lineage");
    let before = federation_image(&store.pool).await;
    let schema = schema_image(&store.pool).await;
    let ledger = ledger_image(&store.pool).await;
    let error = MIGRATOR
        .run(&store.pool)
        .await
        .expect_err("version 17 belongs to different immutable SQL on this branch");
    assert!(matches!(
        error,
        sqlx::migrate::MigrateError::VersionMismatch(17)
    ));
    let error = match CognitiveStore::open(&owner_layout).await {
        Ok(opened) => {
            opened.close().await;
            panic!("ordinary open must not relabel an original donor migration");
        }
        Err(error) => error,
    };
    assert!(matches!(error, CognitiveStoreError::Corrupt(_)));
    assert_eq!(federation_image(&store.pool).await, before);
    assert_eq!(schema_image(&store.pool).await, schema);
    assert_eq!(ledger_image(&store.pool).await, ledger);
    store.close().await;
}

#[tokio::test]
async fn completed_replay_0026_appends_terminal_migration_with_every_original_ledger_column() {
    let temp = tempfile::tempdir().expect("previous complete replay fixture");
    let owner = agent_id(/*suffix*/ 84);
    let consumer = agent_id(/*suffix*/ 85);
    let (legacy, owner_layout) = legacy_owner(&temp, &owner, /*last_legacy_migration*/ 16).await;
    crate::cognitive_store::migration_lineage::replay_migrator()
        .expect("exact approved replay target")
        .run_to(/*target*/ 26, &legacy.pool)
        .await
        .expect("the actual previously approved complete replay lineage");
    legacy
        .grant_federated_recall(
            &CognitiveAccess::workspace_private(owner, workspace("terminal.owner")),
            &request(&consumer, /*revision*/ 1),
        )
        .await
        .expect("retained replay owner grant");
    let before = federation_image(&legacy.pool).await;
    let schema = unrelated_schema_image(&legacy.pool).await;
    let ledger = ledger_image(&legacy.pool).await;
    legacy.close().await;

    let store = CognitiveStore::open(&owner_layout)
        .await
        .expect("ordinary open recognizes the entire previous replay lineage");
    assert_eq!(federation_image(&store.pool).await, before);
    assert_eq!(unrelated_schema_image(&store.pool).await, schema);
    let migrated_ledger = ledger_image(&store.pool).await;
    assert_eq!(migrated_ledger.len(), ledger.len() + 1);
    assert_eq!(&migrated_ledger[..ledger.len()], ledger.as_slice());
    assert_eq!(
        migrated_ledger.last().expect("new terminal migration").0,
        27
    );
    let error = MIGRATOR
        .run(&store.pool)
        .await
        .expect_err("replay checksums were retained instead of relabelled as current SQL");
    assert!(matches!(
        error,
        sqlx::migrate::MigrateError::VersionMismatch(20)
    ));
    let anchor = store
        .recovery_anchor()
        .await
        .expect("verified new replay cut");
    store.close().await;
    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("the new complete replay lineage reopens");
    assert_eq!(ledger_image(&reopened.pool).await, migrated_ledger);
    assert_eq!(federation_image(&reopened.pool).await, before);
    assert_eq!(reopened.recovery_anchor().await.expect("same cut"), anchor);
    reopened.close().await;
}

#[tokio::test]
async fn previous_replay_0026_cannot_hide_mixed_checksums_or_extra_history() {
    for extra_row in [false, true] {
        let temp = tempfile::tempdir().expect("modified previous replay fixture");
        let owner = agent_id(/*suffix*/ 86);
        let (store, owner_layout) = legacy_owner(&temp, &owner, /*last_legacy_migration*/ 16).await;
        crate::cognitive_store::migration_lineage::replay_migrator()
            .expect("exact approved replay target")
            .run_to(/*target*/ 26, &store.pool)
            .await
            .expect("real previous complete replay lineage");
        if extra_row {
            sqlx::query(
                "INSERT INTO _sqlx_migrations
                     (version, description, installed_on, success, checksum, execution_time)
                 SELECT 28, description, installed_on, success, checksum, execution_time
                 FROM _sqlx_migrations WHERE version = 26",
            )
            .execute(&store.pool)
            .await
            .expect("an unknown suffix beyond the previous approved release");
        } else {
            let current = MIGRATOR
                .iter()
                .find(|migration| migration.version == 20)
                .expect("current migration with distinct original checksum");
            sqlx::query("UPDATE _sqlx_migrations SET checksum = ? WHERE version = 20")
                .bind(current.checksum.as_ref())
                .execute(&store.pool)
                .await
                .expect("an unapproved mixture of both lineages");
        }
        let before = federation_image(&store.pool).await;
        let schema = schema_image(&store.pool).await;
        let ledger = ledger_image(&store.pool).await;
        assert!(CognitiveStore::open(&owner_layout).await.is_err());
        assert_eq!(federation_image(&store.pool).await, before);
        assert_eq!(schema_image(&store.pool).await, schema);
        assert_eq!(ledger_image(&store.pool).await, ledger);
        store.close().await;
    }
}
