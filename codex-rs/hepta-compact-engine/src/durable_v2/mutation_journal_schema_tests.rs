//! Ordinary SQLite constraints and exact private-attempt comparisons. Direct
//! metadata setup here never claims to authorize a business-table mutation.

use tempfile::TempDir;

use super::*;
use crate::durable_v2::MemoryCheckpointCoordinatorV2;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;

const NOW: u64 = 1_800_000_000;

struct Fixture {
    _directory: TempDir,
    url: String,
    owner: MemoryCheckpointCoordinatorV2,
    trust: ProductTrustFixture,
    publication: crate::durable_v2::VerifiedCompactionPublicationV1,
    pool: sqlx::SqlitePool,
}

impl Fixture {
    async fn new() -> Self {
        let directory = TempDir::new().expect("private schema fixture");
        let url = format!("sqlite://{}", directory.path().join("schema.db").display());
        let owner_id =
            codex_hepta_types::StableId::new("agent:journal-schema:owner").expect("owner id");
        let trust = ProductTrustFixture::new(&owner_id);
        let owner = MemoryCheckpointCoordinatorV2::open(
            &url,
            owner_id.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:journal-schema",
            /*lease_epoch*/ 1,
            NOW + 60,
            NOW,
        )
        .await
        .expect("actual root-authenticated owner");
        let publication = sealed_publication(
            &trust,
            &["memory:journal-schema:first"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            /*predecessor*/ None,
            "journal-schema",
        );
        let pool = codex_state::SqliteConfig::open_durable_evidence_url(&url)
            .await
            .expect("independent FULL connection");
        Self {
            _directory: directory,
            url,
            owner,
            trust,
            publication,
            pool,
        }
    }

    fn fence(&self) -> PublicationFenceV2 {
        PublicationFenceV2 {
            root_key_digest: self.publication.root_key_digest(),
            manifest_digest: self.publication.registry_digest(),
            lease_token_digest: Digest32::of_bytes(b"lease:journal-schema"),
            lease_epoch: 1,
            minimum_expiry_unix_seconds: NOW + 60,
            now_unix_seconds: NOW,
        }
    }

    async fn insert_case(
        &self,
        connection: &mut SqliteConnection,
        key: &str,
        state: &str,
        committed_at: Option<i64>,
    ) -> Result<(), sqlx::Error> {
        let target = self
            .publication
            .candidate()
            .checkpoint()
            .checkpoint_digest
            .to_string();
        let request = self.publication.request_digest().to_string();
        sqlx::query(
            "INSERT INTO compaction_mutation_keys_v4
             (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
              origin_version, management, journal_owner_id, journal_operation_id)
             VALUES (?, ?, 'publish-checkpoint', ?, ?, 4, 'managed', ?, ?)",
        )
        .bind(self.owner.owner_id())
        .bind(key)
        .bind(&target)
        .bind(&request)
        .bind(self.owner.owner_id())
        .bind(key)
        .execute(&mut *connection)
        .await?;
        let fence = self.fence();
        sqlx::query(
            "INSERT INTO compaction_mutation_fences_v4
             (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
              root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
              execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
             VALUES (?, ?, 'publish-checkpoint', ?, ?, ?, ?, ?, 1, ?, 1, ?, ?)",
        )
        .bind(self.owner.owner_id())
        .bind(key)
        .bind(target)
        .bind(request)
        .bind(fence.root_key_digest.to_string())
        .bind(fence.manifest_digest.to_string())
        .bind(fence.lease_token_digest.to_string())
        .bind(NOW as i64)
        .bind(state)
        .bind(committed_at)
        .execute(&mut *connection)
        .await?;
        Ok(())
    }

    async fn reopen(
        &self,
    ) -> Result<MemoryCheckpointCoordinatorV2, crate::durable_v2::CompactionCoordinatorErrorV2>
    {
        MemoryCheckpointCoordinatorV2::open(
            &self.url,
            self.owner.owner_id(),
            self.trust.root.verifying_key().to_bytes(),
            &self.trust.manifest_bytes,
            "lease:journal-schema",
            /*lease_epoch*/ 1,
            NOW + 60,
            NOW + 1,
        )
        .await
    }
}

async fn journal_rows(connection: &mut SqliteConnection) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_array(owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
                execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
         FROM compaction_mutation_fences_v4 ORDER BY owner_id, operation_id",
    )
    .fetch_all(connection)
    .await
    .expect("all thirteen fields")
}

#[tokio::test]
async fn first_insert_checks_state_and_success_time_together() {
    let fixture = Fixture::new().await;
    for (state, committed_at, valid) in [
        ("prepared", None, true),
        ("quarantined", None, true),
        ("committed", Some(NOW as i64), true),
        ("prepared", Some(NOW as i64), false),
        ("quarantined", Some(NOW as i64), false),
        ("committed", None, false),
        ("committed", Some(-1), false),
    ] {
        let mut transaction = fixture
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("independent insert transaction");
        let result = fixture
            .insert_case(&mut transaction, "operation:initial", state, committed_at)
            .await;
        assert_eq!(result.is_ok(), valid, "{state}/{committed_at:?}");
        assert_eq!(
            State::from_columns(state, committed_at).is_ok(),
            valid,
            "typed reader must reject the same malformed pair"
        );
        if !valid {
            let sqlx::Error::Database(error) = result.expect_err("invalid initial pair") else {
                panic!("expected a SQLite CHECK failure");
            };
            assert_eq!(error.code().as_deref(), Some("275"));
        }
        transaction
            .rollback()
            .await
            .expect("no metadata fixture leaks");
    }
}

#[tokio::test]
async fn prepared_transitions_share_the_check_and_terminal_rows_are_wholly_immutable() {
    let fixture = Fixture::new().await;
    for (state, committed_at, valid) in [
        ("committed", Some(NOW as i64), true),
        ("quarantined", None, true),
        ("prepared", Some(NOW as i64), false),
        ("committed", None, false),
        ("quarantined", Some(NOW as i64), false),
    ] {
        let mut transaction = fixture
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("transition transaction");
        fixture
            .insert_case(
                &mut transaction,
                "operation:transition",
                "prepared",
                /*committed_at*/ None,
            )
            .await
            .expect("valid original prepared row");
        let before = journal_rows(&mut transaction).await;
        let changed = sqlx::query(
            "UPDATE compaction_mutation_fences_v4 SET state = ?, committed_at_unix_seconds = ?, guard_revision = 2
             WHERE owner_id = ? AND operation_id = 'operation:transition' AND state = 'prepared' AND guard_revision = 1",
        ).bind(state).bind(committed_at).bind(fixture.owner.owner_id()).execute(&mut *transaction).await;
        assert_eq!(
            changed.is_ok(),
            valid,
            "transition {state}/{committed_at:?}"
        );
        if valid {
            assert_eq!(changed.expect("valid transition").rows_affected(), 1);
            let terminal = journal_rows(&mut transaction).await;
            assert_ne!(terminal, before);
            assert!(sqlx::query(
                "UPDATE compaction_mutation_fences_v4 SET execution_now_unix_seconds = execution_now_unix_seconds + 1,
                        guard_revision = guard_revision + 1 WHERE owner_id = ?",
            ).bind(fixture.owner.owner_id()).execute(&mut *transaction).await.is_err());
            assert!(
                sqlx::query("DELETE FROM compaction_mutation_fences_v4 WHERE owner_id = ?")
                    .bind(fixture.owner.owner_id())
                    .execute(&mut *transaction)
                    .await
                    .is_err()
            );
            assert_eq!(journal_rows(&mut transaction).await, terminal);
        } else {
            assert_eq!(journal_rows(&mut transaction).await, before);
        }
        transaction
            .rollback()
            .await
            .expect("rollback metadata-only transition fixture");
    }
}

#[tokio::test]
async fn prepared_attempt_rejects_drift_in_every_typed_identity_and_revision_field() {
    let fixture = Fixture::new().await;
    let identity =
        PublicationIdentityV4::from_verified("operation:full-cas", &fixture.publication, NOW + 5)
            .expect("sealed identity");
    let mut transaction = fixture
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("actual writer");
    let original = identity
        .prepare(&mut transaction, &fixture.fence(), EffectStateV4::Absent)
        .await
        .expect("real private preparation");
    let before = journal_rows(&mut transaction).await;
    verify(&mut transaction, &original, &fixture.fence())
        .await
        .expect("exact positive attempt");
    for field in [
        "owner",
        "operation",
        "kind",
        "target",
        "auxiliary",
        "root",
        "manifest",
        "token",
        "epoch",
        "time",
        "revision",
        "state-and-time",
    ] {
        let mut changed = original.clone();
        let row = changed.attempt.as_mut().expect("prepared journal");
        match field {
            "owner" => row.identity.owner = "agent:another-owner".to_owned(),
            "operation" => row.identity.operation = "operation:another".to_owned(),
            "kind" => row.identity.kind = Kind::Revoke,
            "target" => row.identity.target = Digest32::of_bytes(b"another target"),
            "auxiliary" => row.identity.auxiliary = Digest32::of_bytes(b"another auxiliary"),
            "root" => row.root = Digest32::of_bytes(b"another root"),
            "manifest" => row.manifest = Digest32::of_bytes(b"another manifest"),
            "token" => row.token = Digest32::of_bytes(b"another token"),
            "epoch" => row.epoch += 1,
            "time" => row.execution_now += 1,
            "revision" => row.revision += 1,
            "state-and-time" => row.state = State::Committed(NOW),
            _ => unreachable!(),
        }
        assert!(
            matches!(
                verify(&mut transaction, &changed, &fixture.fence()).await,
                Err(DurableCompactionError::Conflict(_))
            ),
            "{field}"
        );
        assert_eq!(
            journal_rows(&mut transaction).await,
            before,
            "rejected {field} is read-only"
        );
    }
    transaction
        .rollback()
        .await
        .expect("private attempt metadata rollback");
}

#[tokio::test]
async fn managed_key_without_publication_metadata_is_never_reclassified_as_legacy() {
    let fixture = Fixture::new().await;
    let identity = PublicationIdentityV4::from_verified(
        "operation:missing-metadata",
        &fixture.publication,
        NOW + 5,
    )
    .expect("actual sealed identity");
    let mut transaction = fixture
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("partial restore fixture");
    // This deliberately incomplete metadata image has the persistent managed
    // key and journal but no publication row. It is not an authorized effect.
    prepare(
        &mut transaction,
        &identity.operation().expect("operation"),
        &fixture.fence(),
        fixture.publication.registry_digest(),
        EffectStateV4::Absent,
    )
    .await
    .expect("managed metadata columns");
    let before = journal_rows(&mut transaction).await;
    assert!(matches!(
        identity.verify_observed(&mut transaction).await,
        Err(DurableCompactionError::Corrupt(_))
    ));
    assert_eq!(
        read_registry(&mut transaction, &identity.operation().expect("operation"))
            .await
            .expect("still managed"),
        Some(Management::Managed)
    );
    assert_eq!(journal_rows(&mut transaction).await, before);
    transaction
        .rollback()
        .await
        .expect("bad partial image never commits an effect");
}

#[tokio::test]
async fn an_unrelatedly_named_trigger_on_the_journal_is_unknown_schema() {
    let fixture = Fixture::new().await;
    sqlx::raw_sql(
        "CREATE TRIGGER unrelated_journal_observer AFTER INSERT ON compaction_mutation_fences_v4
         BEGIN SELECT 1; END;",
    )
    .execute(&fixture.pool)
    .await
    .expect("unknown extension in the private schema");
    let before: Vec<(String, String)> = sqlx::query_as(
        "SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("complete installed schema");
    assert!(matches!(
        fixture.reopen().await,
        Err(crate::durable_v2::CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        ))
    ));
    let after: Vec<(String, String)> = sqlx::query_as(
        "SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("unchanged rejected schema");
    assert_eq!(after, before);
}

#[tokio::test]
async fn a_partial_journal_schema_is_not_silently_recreated() {
    let fixture = Fixture::new().await;
    sqlx::query("DROP TRIGGER compaction_mutation_fence_no_delete_v4")
        .execute(&fixture.pool)
        .await
        .expect("simulate partial persisted schema");
    let before: Vec<(String, String)> = sqlx::query_as(
        "SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("partial image");
    assert!(matches!(
        fixture.reopen().await,
        Err(crate::durable_v2::CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        ))
    ));
    let after: Vec<(String, String)> = sqlx::query_as(
        "SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("still exactly the original rejected image");
    assert_eq!(after, before);
}

#[tokio::test]
async fn existing_claim_guards_are_fully_checked_before_reopen_can_repair_them() {
    for drift in ["missing-one", "missing-all", "different-definition"] {
        let fixture = Fixture::new().await;
        match drift {
            "missing-one" => {
                sqlx::query("DROP TRIGGER compaction_outbox_new_claim_guard_v3")
                    .execute(&fixture.pool)
                    .await
                    .expect("persist a partial claim group");
            }
            "missing-all" => {
                sqlx::raw_sql(
                    "DROP TRIGGER compaction_outbox_claim_protocol_guard_v3;
                     DROP TRIGGER compaction_outbox_active_claim_guard_v3;
                     DROP TRIGGER compaction_outbox_new_claim_guard_v3;",
                )
                .execute(&fixture.pool)
                .await
                .expect("an enforced database cannot become a pre-claim legacy image");
            }
            "different-definition" => {
                sqlx::raw_sql(
                    "DROP TRIGGER compaction_outbox_claim_protocol_guard_v3;
                     CREATE TRIGGER compaction_outbox_claim_protocol_guard_v3
                     BEFORE UPDATE OF claim_protocol_version ON compaction_outbox
                     BEGIN SELECT 1; END;",
                )
                .execute(&fixture.pool)
                .await
                .expect("the same name with a different complete definition");
            }
            _ => unreachable!(),
        }
        let before_schema: Vec<(String, String, String)> = sqlx::query_as(
            "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
        )
        .fetch_all(&fixture.pool)
        .await
        .expect("complete rejected schema");
        let before_owner: Vec<String> = sqlx::query_scalar(
            "SELECT json_array(owner_id, root_key_digest, lease_token_digest, lease_epoch,
                    lease_expires_at_unix_seconds, updated_at_unix_seconds)
             FROM compaction_owner_fence_v2 ORDER BY owner_id",
        )
        .fetch_all(&fixture.pool)
        .await
        .expect("every original owner column");
        assert!(
            matches!(
                fixture.reopen().await,
                Err(crate::durable_v2::CompactionCoordinatorErrorV2::Durable(
                    DurableCompactionError::Corrupt(_)
                ))
            ),
            "{drift}"
        );
        let after_schema: Vec<(String, String, String)> = sqlx::query_as(
            "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
        )
        .fetch_all(&fixture.pool)
        .await
        .expect("schema was not silently repaired");
        let after_owner: Vec<String> = sqlx::query_scalar(
            "SELECT json_array(owner_id, root_key_digest, lease_token_digest, lease_epoch,
                    lease_expires_at_unix_seconds, updated_at_unix_seconds)
             FROM compaction_owner_fence_v2 ORDER BY owner_id",
        )
        .fetch_all(&fixture.pool)
        .await
        .expect("rejected open did not advance owner authority");
        assert_eq!(after_schema, before_schema, "{drift}");
        assert_eq!(after_owner, before_owner, "{drift}");
    }
}
