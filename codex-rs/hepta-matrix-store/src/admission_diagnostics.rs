use std::any::Any;
use std::cell::Cell;
use std::future::Future;
use std::io::Write;

#[derive(Clone, Copy)]
pub(super) enum AdmissionStep {
    Begin,
    ReadDispatch,
    IdempotentCommit,
    CurrentBinding,
    RoomTombstone,
    ThreadBinding,
    ThreadConflict,
    ThreadUpdate,
    UpdateAdmitted,
    AppendChange,
    PruneChange,
    Commit,
}

impl AdmissionStep {
    fn as_str(self) -> &'static str {
        match self {
            Self::Begin => "begin",
            Self::ReadDispatch => "read_dispatch",
            Self::IdempotentCommit => "idempotent_commit",
            Self::CurrentBinding => "current_binding",
            Self::RoomTombstone => "room_tombstone",
            Self::ThreadBinding => "thread_binding",
            Self::ThreadConflict => "thread_conflict",
            Self::ThreadUpdate => "thread_update",
            Self::UpdateAdmitted => "update_admitted",
            Self::AppendChange => "append_change",
            Self::PruneChange => "prune_change",
            Self::Commit => "commit",
        }
    }
}

tokio::task_local! {
    static ADMISSION_STEP: Cell<AdmissionStep>;
}

/// Limit observation to this admission future, including its awaited helpers.
/// Tokio restores the previous scope after each poll, completion, or cancellation.
pub(super) async fn scope<F: Future>(future: F) -> F::Output {
    ADMISSION_STEP
        .scope(Cell::new(AdmissionStep::Begin), future)
        .await
}

pub(super) fn set_step(step: AdmissionStep) {
    let _ = ADMISSION_STEP.try_with(|current| current.set(step));
}

/// Emit one bounded, payload-free line before the original error is discarded.
/// Neither Error::Display nor the database message is evaluated.
pub(super) fn observe(error: &dyn Any) {
    if let Some(line) = diagnostic_line(error) {
        // A failed diagnostic write must not replace the original store result.
        let _ = std::io::stderr().lock().write_all(line.as_bytes());
    }
}

fn diagnostic_line(error: &dyn Any) -> Option<String> {
    let step = ADMISSION_STEP.try_with(Cell::get).ok()?;
    let (category, sqlite_code, io_code) = classify(error);
    Some(format!(
        "matrix_store_admission pid={} step={} category={} sqlite_code={:?} io_code={:?}\n",
        std::process::id(),
        step.as_str(),
        category,
        sqlite_code,
        io_code,
    ))
}

fn classify(error: &dyn Any) -> (&'static str, Option<u32>, Option<i32>) {
    if let Some(error) = error.downcast_ref::<sqlx::Error>() {
        return match error {
            sqlx::Error::Database(error) => (
                "database",
                error
                    .code()
                    .and_then(|code| numeric_sqlite_code(code.as_ref())),
                None,
            ),
            sqlx::Error::PoolClosed => ("pool_closed", None, None),
            sqlx::Error::PoolTimedOut => ("pool_timed_out", None, None),
            sqlx::Error::Io(error) => ("sqlx_io", None, error.raw_os_error()),
            _ => ("sqlx_other", None, None),
        };
    }
    if let Some(error) = error.downcast_ref::<std::io::Error>() {
        return ("io", None, error.raw_os_error());
    }
    ("other", None, None)
}

fn numeric_sqlite_code(code: &str) -> Option<u32> {
    if !(1..=10).contains(&code.len()) || !code.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    code.parse().ok()
}

#[cfg(test)]
#[path = "admission_diagnostics_tests.rs"]
mod tests;
