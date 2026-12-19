use std::future::Future;
use std::task::Poll;

use pretty_assertions::assert_eq;
use sqlx::Connection;

use super::AdmissionStep;
use super::diagnostic_line;
use super::numeric_sqlite_code;
use super::observe;
use super::scope;
use super::set_step;

fn line() -> String {
    diagnostic_line(&sqlx::Error::PoolClosed).expect("admission scope")
}

#[tokio::test]
async fn admission_diagnostic_scope_tracks_awaits_and_restores_nested_scope() {
    assert!(diagnostic_line(&sqlx::Error::PoolClosed).is_none());
    scope(async {
        set_step(AdmissionStep::ReadDispatch);
        tokio::task::yield_now().await;
        assert!(line().contains("step=read_dispatch "));
        scope(async {
            set_step(AdmissionStep::IdempotentCommit);
            tokio::task::yield_now().await;
            assert!(line().contains("step=idempotent_commit "));
        })
        .await;
        assert!(line().contains("step=read_dispatch "));
        set_step(AdmissionStep::CurrentBinding);
        assert!(line().contains("step=current_binding "));
        set_step(AdmissionStep::ThreadBinding);
        assert!(line().contains("step=thread_binding "));
        set_step(AdmissionStep::AppendChange);
        assert!(line().contains("step=append_change "));
        set_step(AdmissionStep::Commit);
        assert!(line().contains("step=commit "));
        for (step, name) in [
            (AdmissionStep::RoomTombstone, "room_tombstone"),
            (AdmissionStep::ThreadConflict, "thread_conflict"),
            (AdmissionStep::ThreadUpdate, "thread_update"),
            (AdmissionStep::PruneChange, "prune_change"),
        ] {
            set_step(step);
            assert!(line().contains(&format!("step={name} ")));
        }
    })
    .await;
    assert!(diagnostic_line(&sqlx::Error::PoolClosed).is_none());
}

#[tokio::test]
async fn admission_diagnostic_scope_does_not_leak_to_children_or_cancelled_futures() {
    scope(async {
        set_step(AdmissionStep::ReadDispatch);
        let child = tokio::spawn(async { diagnostic_line(&sqlx::Error::PoolClosed) });
        assert!(child.await.expect("child task").is_none());
        assert!(line().contains("step=read_dispatch "));
    })
    .await;

    let mut pending = Box::pin(scope(async {
        set_step(AdmissionStep::UpdateAdmitted);
        assert!(line().contains("step=update_admitted "));
        std::future::pending::<()>().await;
    }));
    std::future::poll_fn(|context| {
        assert!(pending.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    assert!(diagnostic_line(&sqlx::Error::PoolClosed).is_none());
    drop(pending);
    assert!(diagnostic_line(&sqlx::Error::PoolClosed).is_none());
    // The actual observation entry point is also silent outside the scope.
    observe(&sqlx::Error::PoolClosed);
}

#[tokio::test]
async fn admission_diagnostic_error_classes_never_format_error_messages() {
    struct PrivateError;
    impl std::fmt::Display for PrivateError {
        fn fmt(&self, _: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            panic!("private error Display must never be evaluated")
        }
    }

    scope(async {
        let prefix = format!(
            "matrix_store_admission pid={} step=begin ",
            std::process::id()
        );
        assert_eq!(
            diagnostic_line(&sqlx::Error::PoolClosed).expect("pool closed"),
            format!("{prefix}category=pool_closed sqlite_code=None io_code=None\n"),
        );
        assert_eq!(
            diagnostic_line(&sqlx::Error::PoolTimedOut).expect("pool timeout"),
            format!("{prefix}category=pool_timed_out sqlite_code=None io_code=None\n"),
        );
        let other = diagnostic_line(&PrivateError).expect("private error");
        assert_eq!(
            other,
            format!("{prefix}category=other sqlite_code=None io_code=None\n"),
        );
        assert!(other.len() <= 192);
        assert_eq!(numeric_sqlite_code("517"), Some(517));
        assert_eq!(numeric_sqlite_code("4294967295"), Some(u32::MAX));
        for invalid in ["", "+5", "-1", "5 secret", "4294967296", "12345678901"] {
            assert_eq!(numeric_sqlite_code(invalid), None);
        }
    })
    .await;
}

#[tokio::test]
async fn admission_diagnostic_records_real_sqlite_code_without_sql_or_payload() {
    let pool = codex_state::SqliteConfig::open_durable_evidence_url("sqlite::memory:")
        .await
        .expect("open SQLite");
    let mut connection = pool.acquire().await.expect("acquire SQLite").detach();
    pool.close().await;
    sqlx::query("CREATE TABLE private_payload_marker (value TEXT UNIQUE)")
        .execute(&mut connection)
        .await
        .expect("create table");
    sqlx::query("INSERT INTO private_payload_marker VALUES ('private-value')")
        .execute(&mut connection)
        .await
        .expect("first insert");
    let error = sqlx::query("INSERT INTO private_payload_marker VALUES ('private-value')")
        .execute(&mut connection)
        .await
        .expect_err("unique violation");
    scope(async {
        set_step(AdmissionStep::UpdateAdmitted);
        let observed = diagnostic_line(&error).expect("database error");
        assert!(observed.contains("step=update_admitted category=database "));
        assert!(observed.contains("sqlite_code=Some(2067)"));
        assert!(!observed.contains("private_payload_marker"));
        assert!(!observed.contains("private-value"));
        assert!(!observed.contains("INSERT"));
        assert!(observed.len() <= 192);
    })
    .await;
    connection.close().await.expect("close SQLite");
}
