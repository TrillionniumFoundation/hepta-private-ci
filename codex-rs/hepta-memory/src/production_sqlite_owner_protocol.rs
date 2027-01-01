//! Owned messages for one native SQLite owner thread.
//!
//! This is a new O9 successor. The unavailable O8 source is not reconstructed
//! or qualified by this file. A message carries observations, never authority.

use std::sync::Arc;

use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::ErrorFacts;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableOpenFacts;
use codex_utils_hia_native::sqlite_error_capture::durable::InsertObservationFacts;

/// Bind arguments own their complete original Rust values across the queue.
#[derive(Debug)]
pub(super) enum OwnedBind {
    Text(String),
    Integer(i64),
}

/// The fixed ten statements expose TEXT, INTEGER and NULL projections.
/// Other classes are retained for the original type-mismatch decision; this
/// is deliberately not a general REAL/BLOB value serializer.
#[derive(Debug, Eq, PartialEq)]
pub(super) enum OwnedCell {
    Null,
    Integer(i64),
    Text(Vec<u8>),
    OtherStorageClass(i32),
}

/// Copy errors remain at their original column positions. Fetch-all callers
/// must finish fetching before performing any business row validation.
#[derive(Debug)]
pub(super) struct OwnedRow {
    pub statement: u32,
    pub columns: Vec<Result<OwnedCell, BoundaryError>>,
}

/// Complete detached error layers and state; no native pointer crosses a thread.
#[derive(Debug)]
pub(super) struct OwnedEffect {
    pub returned: i32,
    pub result: Option<ResultSnapshot>,
    pub errors: Result<[ErrorFacts; 5], BoundaryError>,
    pub row: Option<OwnedRow>,
}

impl OwnedEffect {
    /// Called only on the thread holding the actual loader and Session.
    pub(super) fn copy_from(effect: Effect) -> Self {
        let Effect {
            returned,
            result,
            errors,
            row,
        } = effect;
        let row = row.map(|row| {
            let statement = row.statement_id();
            let columns = (0..row.column_count())
                .map(|column| match row.storage_type(column)? {
                    1 => row.integer(column).map(OwnedCell::Integer),
                    3 => row
                        .text_bytes(column)
                        .map(|bytes| OwnedCell::Text(bytes.to_vec())),
                    5 => Ok(OwnedCell::Null),
                    storage => Ok(OwnedCell::OtherStorageClass(storage)),
                })
                .collect();
            // The native Row is released here, before delivery or acknowledgement.
            OwnedRow { statement, columns }
        });
        Self {
            returned,
            result,
            errors,
            row,
        }
    }

    /// Resource acknowledgement is separate from a SQL/domain success decision.
    pub(super) fn acknowledged(&self, request: u64, acknowledgement: u64) -> bool {
        self.returned == 0
            && self.errors.is_ok()
            && self.result.as_ref().is_some_and(|result| {
                result.bridge_status == 0
                    && result.semantic_code == 0
                    && result.request_event == request
                    && result.acknowledgement_event == acknowledgement
                    && result.physical_slots_known == 1
                    && result.state[0] == 1
                    && result.state[14] == 0
            })
    }

    pub(super) fn successful(&self, request: u64, acknowledgement: u64) -> bool {
        self.acknowledged(request, acknowledgement)
            && self
                .result
                .as_ref()
                .is_some_and(|result| result.sqlite_rc == 0)
    }
}

/// A lost boundary remains bounded and owned until its delivery is acknowledged.
/// Receiving this object does not resolve a durable UNKNOWN transaction.
#[derive(Debug)]
pub(super) struct LostBoundary {
    pub kind: BoundaryKind,
    pub original: Arc<Reply>,
    pub cleanup: [Option<Arc<Reply>>; 3],
    pub suppressed_drop_rollback: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum BoundaryKind {
    Startup,
    Begin,
    Commit,
    Rollback,
    Prepare,
    Step,
    Finalize,
    Cancel,
    Snapshot,
    Dispose,
}

#[derive(Debug)]
pub(super) enum Reply {
    Open {
        effect: OwnedEffect,
        profile: DurableOpenFacts,
    },
    Effect(OwnedEffect),
    Step {
        effect: OwnedEffect,
        observation: InsertObservationFacts,
    },
    Commit {
        effect: OwnedEffect,
        before: ResultSnapshot,
        observation: Option<InsertObservationFacts>,
        disposition: CommitDisposition,
    },
    Cancel {
        returned: i32,
        result: ResultSnapshot,
    },
    Snapshot(ResultSnapshot),
    Lost(Option<Arc<LostBoundary>>),
    Boundary(BoundaryError),
}

impl Reply {
    pub(super) fn opened(&self) -> bool {
        matches!(self, Self::Open { effect, profile }
            if effect.successful(/*request*/ 1, /*acknowledgement*/ 2)
                && profile.version == 1 && profile.status == 1
                && profile.configuration_calls_succeeded == 1
                && profile.first_failure_stage == 0)
    }

    pub(super) fn effect(&self) -> Option<&OwnedEffect> {
        match self {
            Self::Open { effect, .. }
            | Self::Effect(effect)
            | Self::Step { effect, .. }
            | Self::Commit { effect, .. } => Some(effect),
            _ => None,
        }
    }

    pub(super) fn began(&self) -> bool {
        self.effect()
            .is_some_and(|effect| effect.successful(/*request*/ 4, /*acknowledgement*/ 5))
    }

    pub(super) fn rolled_back(&self) -> bool {
        self.effect().is_some_and(|effect| {
            effect.successful(/*request*/ 21, /*acknowledgement*/ 22)
        })
    }

    pub(super) fn committed(&self) -> bool {
        matches!(
            self,
            Self::Commit {
                disposition: CommitDisposition::Committed,
                ..
            }
        )
    }
}

/// No command can import a Session, a Row, a borrowed string or a loader Rc.
#[derive(Debug)]
pub(super) enum Action {
    Begin,
    Commit,
    Rollback,
    Prepare {
        statement: Statement,
        bindings: Vec<OwnedBind>,
    },
    Step,
    Finalize,
    Cancel,
    Snapshot,
    Dispose,
    TakeLost,
    DropRollback,
    #[cfg(test)]
    PanicAfterOpen {
        payload: &'static str,
    },
}
