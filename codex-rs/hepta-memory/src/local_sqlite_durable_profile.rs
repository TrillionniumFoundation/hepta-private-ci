//! Exact original error objects for the opt-in durable initializer successor.
//!
//! This does not treat open_v2 == OK as configuration success. The owned
//! profile, resource ACK and cleanup remain beside the reconstructed error.
//! No connection, writer, retry, COMMIT decision or recovery authority is made.
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableOpenEffect;
use codex_utils_hia_native::sqlite_error_capture::durable::InitializerFailure;
use codex_utils_hia_native::sqlite_error_capture::durable::InitializerStage;
use sqlx::sqlite::SqliteError;

use crate::local_lease_outbox::LocalLeaseOutboxError;
use crate::local_sqlite_error_bridge::ConsumerIssue;
use crate::local_sqlite_error_capture::CaptureStatus;
use crate::local_sqlite_error_capture::ErrorSnapshot;
use crate::local_sqlite_error_capture::FailurePoint;
use crate::local_sqlite_error_capture::UnlockNotify;

pub(crate) struct CapturedInitializerError<'a> {
    pub effect: &'a ResultSnapshot,
    /// None denotes the original NULL-handle Io(OutOfMemory) path.
    pub stage: Option<InitializerStage>,
    pub error: sqlx::Error,
}

pub(crate) struct CapturedInitializerStoreError<'a> {
    pub effect: &'a ResultSnapshot,
    pub stage: Option<InitializerStage>,
    pub error: LocalLeaseOutboxError,
}

/// None means that no original initializer failure was observed. It does not
/// mean OPENED: an autocommit/ACK mismatch can still quarantine this session.
/// SQLx VirtualStatement/cache/reset, worker and unlock-notify execution are
/// not reproduced by sqlite3_exec and remain separate qualification blockers.
pub(crate) fn initializer_error(
    opened: &DurableOpenEffect,
    unlock_notify: UnlockNotify,
) -> Result<Option<CapturedInitializerError<'_>>, ConsumerIssue> {
    let Some(failure) = opened.original_primary_failure()? else {
        return Ok(None);
    };
    let effect = opened
        .effect
        .result
        .as_ref()
        .ok_or(ConsumerIssue::CaptureUnavailable)?;
    let (stage, error) = match failure {
        InitializerFailure::OpenReturnedNoHandle => {
            // ConnectionHandle::open performs the NULL test before examining
            // rc. Preserve the exact original Io kind and message even rc==0.
            let error = crate::local_sqlite_error_capture::sqlx_error(
                FailurePoint::Open,
                unlock_notify,
                ErrorSnapshot {
                    status: CaptureStatus::NoConnection,
                    returned: effect.sqlite_rc,
                    extended: 0,
                    message: &[],
                },
            )
            .map_err(ConsumerIssue::Reconstruction)?;
            (None, error)
        }
        InitializerFailure::Sqlite { stage, facts } => {
            let error = match stage {
                InitializerStage::BusyTimeout => {
                    // establish.rs directly constructs SqliteError at this
                    // failed call; it is not the worker's statement-step path.
                    // The typed extractor already requires CAPTURED/nonzero.
                    let error =
                        SqliteError::from_external_error_snapshot(facts.extended, &facts.message)
                            .ok_or(ConsumerIssue::MismatchedEffect)?;
                    sqlx::Error::Database(Box::new(error))
                }
                InitializerStage::Open => crate::local_sqlite_error_capture::sqlx_error(
                    FailurePoint::Open,
                    unlock_notify,
                    ErrorSnapshot {
                        status: CaptureStatus::Captured,
                        returned: facts.returned,
                        extended: facts.extended,
                        message: &facts.message,
                    },
                )
                .map_err(ConsumerIssue::Reconstruction)?,
                InitializerStage::Pragmas => {
                    // sqlite3_exec hides whether prepare or step produced the
                    // aggregate failure. Do not invent the original special
                    // worker panic/wait branch from this incomplete provenance.
                    if facts.returned == 21
                        || (unlock_notify == UnlockNotify::Enabled && facts.extended == 262)
                    {
                        return Err(BoundaryError::Rejected(
                            "PRAGMA exec did not capture original prepare/step provenance for MISUSE or unlock-notify behavior".into(),
                        ).into());
                    }
                    let error =
                        SqliteError::from_external_error_snapshot(facts.extended, &facts.message)
                            .ok_or(ConsumerIssue::MismatchedEffect)?;
                    sqlx::Error::Database(Box::new(error))
                }
            };
            (Some(stage), error)
        }
    };
    Ok(Some(CapturedInitializerError {
        effect,
        stage,
        error,
    }))
}

/// Use precisely the original unavailable -> LocalLeaseOutbox conversion.
/// The primary error wins over cleanup and the resource result is retained.
pub(crate) fn initializer_store_error(
    opened: &DurableOpenEffect,
    unlock_notify: UnlockNotify,
) -> Result<Option<CapturedInitializerStoreError<'_>>, ConsumerIssue> {
    Ok(
        initializer_error(opened, unlock_notify)?.map(|captured| CapturedInitializerStoreError {
            effect: captured.effect,
            stage: captured.stage,
            error: crate::cognitive_store::unavailable(captured.error).into(),
        }),
    )
}

#[cfg(test)]
#[path = "local_sqlite_durable_profile_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "local_sqlite_durable_native_tests.rs"]
pub(crate) mod native_tests;
