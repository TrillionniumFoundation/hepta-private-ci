use pretty_assertions::assert_eq;
use sqlx::Connection;
use sqlx::Executor;
use sqlx::Row;
use sqlx::SqliteConnection;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[tokio::test]
async fn sqlite_fetch_all_retains_owned_typed_rows_from_the_transaction() {
    let mut connection = SqliteConnection::connect("sqlite::memory:")
        .await
        .expect("SQLite connection");
    connection
        .execute(
            "CREATE TABLE rows (id INTEGER PRIMARY KEY, payload BLOB NOT NULL, label TEXT) STRICT",
        )
        .await
        .expect("typed table");
    connection
        .execute("INSERT INTO rows VALUES (1, X'0102', NULL), (2, X'0304', 'second')")
        .await
        .expect("original rows");
    let mut transaction = connection.begin().await.expect("transaction");
    sqlx::query("INSERT INTO rows VALUES (3, X'0506', 'third')")
        .execute(&mut *transaction)
        .await
        .expect("transaction row");
    let rows = sqlx::query("SELECT id, payload, label FROM rows ORDER BY id DESC")
        .fetch_all(&mut *transaction)
        .await
        .expect("complete transaction rows");
    transaction.rollback().await.expect("rollback acknowledged");
    connection
        .execute("UPDATE rows SET label = 'changed after fetch'")
        .await
        .expect("reuse connection");

    let decoded = rows
        .iter()
        .map(|row| {
            Ok((
                row.try_get::<i64, _>("id")?,
                row.try_get::<Vec<u8>, _>("payload")?,
                row.try_get::<Option<String>, _>("label")?,
            ))
        })
        .collect::<Result<Vec<_>, sqlx::Error>>()
        .expect("original SQLx type decoding");
    assert_eq!(
        decoded,
        vec![
            (3, vec![5, 6], Some("third".to_string())),
            (2, vec![3, 4], Some("second".to_string())),
            (1, vec![1, 2], None),
        ]
    );
    assert!(matches!(
        rows[0].try_get::<i64, _>("label"),
        Err(sqlx::Error::ColumnDecode { .. })
    ));
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM rows")
        .fetch_one(&mut connection)
        .await
        .expect("rolled back row absent");
    assert_eq!(count, 2);
    connection.close().await.expect("connection closed");
}

#[tokio::test]
async fn sqlite_fetch_all_preserves_statement_order_and_stops_on_the_first_error() {
    let mut connection = SqliteConnection::connect("sqlite::memory:")
        .await
        .expect("SQLite connection");
    connection
        .execute("CREATE TABLE later (value INTEGER NOT NULL) STRICT")
        .await
        .expect("later statement table");
    let error = (&mut connection)
        .fetch_all(
            "SELECT 1 AS value; SELECT value FROM absent_table; INSERT INTO later VALUES (1)",
        )
        .await
        .expect_err("the second statement must reject the whole result");
    assert!(matches!(error, sqlx::Error::Database(_)));
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM later")
        .fetch_one(&mut connection)
        .await
        .expect("connection remains usable");
    assert_eq!(count, 0);

    let rows = (&mut connection)
        .fetch_all("SELECT 2 AS value; SELECT 3 AS value")
        .await
        .expect("all statements after the failed query");
    let values = rows
        .iter()
        .map(|row| row.try_get::<i64, _>("value"))
        .collect::<Result<Vec<_>, _>>()
        .expect("typed values");
    assert_eq!(values, vec![2, 3]);
    connection.close().await.expect("connection closed");
}

#[tokio::test]
async fn sqlite_fetch_all_cancellation_releases_the_iterator_before_rollback_ack() {
    let mut connection = SqliteConnection::connect("sqlite::memory:")
        .await
        .expect("SQLite connection");
    connection
        .execute("CREATE TABLE rows (value INTEGER NOT NULL) STRICT")
        .await
        .expect("transaction table");
    let mut transaction = connection.begin().await.expect("transaction");
    sqlx::query("INSERT INTO rows VALUES (1), (2), (3)")
        .execute(&mut *transaction)
        .await
        .expect("uncommitted rows");
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (resume_tx, resume_rx) = std::sync::mpsc::channel();
    let mut entered_tx = Some(entered_tx);
    transaction
        .lock_handle()
        .await
        .expect("same retained SQLite handle")
        .set_progress_handler(/*num_ops*/ 1, move || {
            if let Some(entered_tx) = entered_tx.take() {
                let _ = entered_tx.send(());
                resume_rx.recv().is_ok()
            } else {
                true
            }
        });

    let mut read =
        Box::pin(sqlx::query("SELECT value FROM rows ORDER BY value").fetch_all(&mut *transaction));
    tokio::select! {
        result = &mut read => panic!("SQLite progress barrier returned early: {result:?}"),
        result = entered_rx => result.expect("actual SQLite execution entered"),
    }
    drop(read);
    resume_tx.send(()).expect("release actual SQLite execution");
    transaction.rollback().await.expect("rollback acknowledged");
    connection
        .lock_handle()
        .await
        .expect("worker released the original iterator")
        .remove_progress_handler();
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM rows")
        .fetch_one(&mut connection)
        .await
        .expect("query after cancelled read and rollback");
    assert_eq!(count, 0);
    connection.close().await.expect("connection closed");
}

#[tokio::test]
async fn sqlite_fetch_all_does_not_bypass_the_actual_commit_interlock() {
    let mut connection = SqliteConnection::connect("sqlite::memory:")
        .await
        .expect("SQLite connection");
    connection
        .execute("CREATE TABLE rows (value INTEGER NOT NULL) STRICT")
        .await
        .expect("transaction table");
    let commits = Arc::new(AtomicUsize::new(/*v*/ 0));
    let observed = Arc::clone(&commits);
    connection
        .lock_handle()
        .await
        .expect("same retained SQLite handle")
        .set_commit_hook(move || {
            observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
            false
        });
    let mut transaction = connection.begin().await.expect("transaction");
    let rows = sqlx::query("INSERT INTO rows VALUES (7) RETURNING value")
        .fetch_all(&mut *transaction)
        .await
        .expect("uncommitted returned row");
    assert_eq!(
        rows.iter()
            .map(|row| row.try_get::<i64, _>("value"))
            .collect::<Result<Vec<_>, _>>()
            .expect("typed returned row"),
        vec![7]
    );
    assert!(transaction.commit().await.is_err());
    assert_eq!(commits.load(Ordering::SeqCst), 1);
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM rows")
        .fetch_one(&mut connection)
        .await
        .expect("actual rejected commit rolled back");
    assert_eq!(count, 0);
    connection.close().await.expect("connection closed");
}
