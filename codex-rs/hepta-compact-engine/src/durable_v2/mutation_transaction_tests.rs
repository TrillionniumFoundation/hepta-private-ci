//! Ordinary isolated SQLite transactions exercise the actual private barrier.
//! No test disables a guard to create a successful business mutation.

use super::*;
use sqlx::Connection;

async fn context_count(connection: &mut sqlx::SqliteConnection) -> i64 {
    sqlx::query_scalar("SELECT COUNT(*) FROM compaction_mutation_transaction_v4")
        .fetch_one(connection)
        .await
        .expect("current transaction context count")
}

async fn prepare_artifact_context(
    fixture: &Fixture,
    connection: &mut sqlx::SqliteConnection,
) -> mutation_transaction::TransactionAuthorizationV4 {
    let fence = fixture.raw().publication_fence(NOW);
    let identity = PublicationIdentityV4::from_verified(KEY, &fixture.publication, RETAIN_UNTIL)
        .expect("actual signed publication identity");
    let mutation = identity
        .prepare(connection, &fence, EffectStateV4::Pending)
        .await
        .expect("full expected pending attempt");
    mutation_transaction::issue(
        connection,
        &mutation,
        &fence,
        mutation_transaction::Phase::Artifact,
    )
    .await
    .expect("private transaction-local artifact authorization")
}

#[tokio::test]
async fn an_unfinished_context_rejects_commit_and_rolls_back_the_entire_attempt() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let before = journal_image(fixture.pool()).await;
    let admission = admission_image(fixture.pool()).await;
    let mut connection = fixture
        .pool()
        .acquire()
        .await
        .expect("one actual connection");
    let mut transaction = connection
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("write lock");
    let _authorization = prepare_artifact_context(&fixture, &mut transaction).await;
    assert_eq!(context_count(&mut transaction).await, 1);
    let error = transaction
        .commit()
        .await
        .expect_err("deferred barrier must reject physical COMMIT");
    let sqlx::Error::Database(database) = error else {
        panic!("expected the actual SQLite deferred FK rejection");
    };
    assert_eq!(database.code().as_deref(), Some("787"));
    // The same connection processes sqlx Transaction::drop's full ROLLBACK
    // before this next query. A statement-only abort would leave the row here.
    assert_eq!(context_count(&mut connection).await, 0);
    drop(connection);
    assert_eq!(journal_image(fixture.pool()).await, before);
    assert_eq!(admission_image(fixture.pool()).await, admission);
}

#[tokio::test]
async fn dropping_an_open_context_rolls_back_before_the_same_connection_is_reused() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let before = journal_image(fixture.pool()).await;
    let mut connection = fixture
        .pool()
        .acquire()
        .await
        .expect("one actual connection");
    let mut transaction = connection
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("write lock");
    let _authorization = prepare_artifact_context(&fixture, &mut transaction).await;
    assert_eq!(context_count(&mut transaction).await, 1);
    drop(transaction);
    assert_eq!(context_count(&mut connection).await, 0);
    drop(connection);
    assert_eq!(journal_image(fixture.pool()).await, before);
}

#[tokio::test]
async fn a_statement_abort_keeps_the_barrier_until_explicit_full_rollback() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let before = journal_image(fixture.pool()).await;
    let mut transaction = fixture
        .pool()
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("write lock");
    let _authorization = prepare_artifact_context(&fixture, &mut transaction).await;
    let error =
        sqlx::query("INSERT INTO compaction_mutation_commit_barrier_v4(barrier_id) VALUES (0)")
            .execute(&mut *transaction)
            .await
            .expect_err("the barrier parent must remain empty");
    assert!(matches!(error, sqlx::Error::Database(_)));
    assert_eq!(
        context_count(&mut transaction).await,
        1,
        "RAISE(ABORT) did not claim to roll back the transaction"
    );
    transaction
        .rollback()
        .await
        .expect("explicit full rollback");
    assert_eq!(journal_image(fixture.pool()).await, before);
}

#[tokio::test]
async fn an_expectation_without_its_real_effect_cannot_finish_a_context() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let before = journal_image(fixture.pool()).await;
    let mut transaction = fixture
        .pool()
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("write lock");
    let authorization = prepare_artifact_context(&fixture, &mut transaction).await;
    let publication = Digest32::of_bytes(b"unpublished expectation");
    authorization
        .expect_outbox(
            &mut transaction,
            mutation_transaction::OutboxExpectation {
                event_id: Digest32::of_bytes(b"unpublished event"),
                event_kind: "checkpoint-published",
                publication_digest: publication,
                effect_digest: publication,
                payload: b"an expectation is not a business effect",
                created_at: NOW,
            },
        )
        .await
        .expect("exact transaction-local expectation");
    let rejected = authorization
        .finish(&mut transaction, &fixture.raw().publication_fence(NOW))
        .await;
    assert!(
        matches!(rejected, Err(DurableCompactionError::Corrupt(ref reason))
        if reason == "transaction authorization cannot finish before its exact business effects")
    );
    assert_eq!(context_count(&mut transaction).await, 1);
    transaction
        .rollback()
        .await
        .expect("no incomplete effect commits");
    assert_eq!(journal_image(fixture.pool()).await, before);
}

#[tokio::test]
async fn a_terminal_journal_cannot_authorize_another_artifact_transaction() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    let before = journal_image(fixture.pool()).await;
    let mut transaction = fixture
        .pool()
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("write lock");
    let identity = PublicationIdentityV4::from_verified(KEY, &fixture.publication, RETAIN_UNTIL)
        .expect("same actual signed publication");
    let fence = fixture.raw().publication_fence(NOW);
    let terminal = identity
        .prepare(&mut transaction, &fence, EffectStateV4::Committed(NOW))
        .await
        .expect("exact terminal history is readable");
    let rejected = mutation_transaction::issue(
        &mut transaction,
        &terminal,
        &fence,
        mutation_transaction::Phase::Artifact,
    )
    .await;
    assert!(
        matches!(rejected, Err(DurableCompactionError::Conflict(ref reason))
        if reason == "operation state, kind or original manifest cannot authorize this phase")
    );
    assert_eq!(context_count(&mut transaction).await, 0);
    transaction.rollback().await.expect("no terminal mutation");
    assert_eq!(journal_image(fixture.pool()).await, before);
}

#[tokio::test]
async fn sqlite_rejects_every_changed_context_identity_and_exact_lease_expiry() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let before = journal_image(fixture.pool()).await;
    let row = sqlx::query(
        "SELECT owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                root_key_digest, manifest_digest, lease_token_digest, lease_epoch, guard_revision
         FROM compaction_mutation_fences_v4 WHERE owner_id = ? AND operation_id = ?",
    )
    .bind(fixture.owner.owner_id())
    .bind(KEY)
    .fetch_one(fixture.pool())
    .await
    .expect("actual prepared identity");
    let fields = vec![
        row.try_get::<String, _>("owner_id").expect("owner"),
        row.try_get::<String, _>("operation_id").expect("operation"),
        row.try_get::<String, _>("operation_kind").expect("kind"),
        row.try_get::<String, _>("target_digest").expect("target"),
        row.try_get::<String, _>("auxiliary_digest")
            .expect("auxiliary"),
        row.try_get::<String, _>("root_key_digest").expect("root"),
        row.try_get::<String, _>("manifest_digest")
            .expect("original manifest"),
        row.try_get::<String, _>("manifest_digest")
            .expect("current authority manifest"),
        row.try_get::<String, _>("lease_token_digest")
            .expect("token"),
        row.try_get::<i64, _>("lease_epoch")
            .expect("epoch")
            .to_string(),
        row.try_get::<i64, _>("guard_revision")
            .expect("revision")
            .to_string(),
        "artifact".to_owned(),
        NOW.to_string(),
    ];
    let wrong_digest = Digest32::of_bytes(b"another exact transaction identity").to_string();
    let changes = [
        "agent:other-owner".to_owned(),
        "operation:other".to_owned(),
        "revoke-checkpoint".to_owned(),
        wrong_digest.clone(),
        wrong_digest.clone(),
        wrong_digest.clone(),
        wrong_digest.clone(),
        wrong_digest.clone(),
        wrong_digest,
        (row.try_get::<i64, _>("lease_epoch").expect("epoch") + 1).to_string(),
        (row.try_get::<i64, _>("guard_revision").expect("revision") + 1).to_string(),
        "revoke".to_owned(),
        LEASE_EXPIRES.to_string(),
    ];
    assert_eq!(changes.len(), fields.len());
    for (index, replacement) in changes.into_iter().enumerate() {
        let mut transaction = fixture
            .pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("one write transaction per invalid field");
        let mut attempted = fields.clone();
        assert_ne!(attempted[index], replacement);
        attempted[index] = replacement;
        let mut query = sqlx::query(
            "INSERT INTO compaction_mutation_transaction_v4
             (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
              root_key_digest, operation_manifest_digest, authority_manifest_digest,
              lease_token_digest, lease_epoch, guard_revision, phase, sampled_at_unix_seconds, commit_barrier)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
        );
        for value in &attempted {
            query = query.bind(value);
        }
        assert!(
            matches!(
                query.execute(&mut *transaction).await,
                Err(sqlx::Error::Database(_))
            ),
            "changed context field {index}"
        );
        assert_eq!(context_count(&mut transaction).await, 0);
        transaction
            .rollback()
            .await
            .expect("invalid context never commits");
    }
    assert_eq!(journal_image(fixture.pool()).await, before);
}

#[tokio::test]
async fn authorization_refuses_a_connection_without_foreign_key_enforcement() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let before = journal_image(fixture.pool()).await;
    let mut connection = fixture
        .pool()
        .acquire()
        .await
        .expect("one owned fixture connection");
    sqlx::query("PRAGMA foreign_keys = OFF")
        .execute(&mut *connection)
        .await
        .expect("negative connection fixture only");
    let result = mutation_transaction::check_connection(&mut connection).await;
    // Restore the real pool connection before any assertion or business use.
    sqlx::query("PRAGMA foreign_keys = ON")
        .execute(&mut *connection)
        .await
        .expect("restore required FK enforcement");
    mutation_transaction::check_connection(&mut connection)
        .await
        .expect("normal private connection contract restored");
    assert!(
        matches!(result, Err(DurableCompactionError::Corrupt(ref reason))
        if reason == "mutation write requires FK, recursive triggers and FULL synchronization")
    );
    drop(connection);
    assert_eq!(journal_image(fixture.pool()).await, before);
}
