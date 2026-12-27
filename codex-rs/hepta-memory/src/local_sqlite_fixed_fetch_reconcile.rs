//! Additional fixed modes using the exact parent collector, with no new loop.
//! Parent fetch is unchanged: First stops at its first ROW; All reaches DONE.
use super::CapturedFetch;
use super::Extent;
use super::FetchFailure;
use super::FetchTrace;
use super::QueryTransport;
use super::fetch;
use crate::local_sqlite_error_capture::UnlockNotify;
use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::Statement;

pub(crate) fn optional_row(
    transport: &mut impl QueryTransport,
    statement: Statement,
    binds: &[Bind<'_>],
    unlock: UnlockNotify,
) -> CapturedFetch<()> {
    if !matches!(
        statement,
        Statement::FindAdmission
            | Statement::FindOutbox
            | Statement::LatestOccurrenceEvent
            | Statement::LeaseFenceIsTerminal
            | Statement::FindTransition
    ) {
        return CapturedFetch {
            value: Err(FetchFailure::InvalidReply(
                "statement is not an original optional-row query",
            )),
            trace: FetchTrace::default(),
        };
    }
    fetch(transport, statement, binds, Extent::First, unlock)
}

pub(crate) fn insert_event(
    transport: &mut impl QueryTransport,
    binds: &[Bind<'_>],
    unlock: UnlockNotify,
) -> CapturedFetch<()> {
    // The fixed original SQL10 has no RETURNING clause. It uses the parent's
    // full execution completion. Signed changes are observed by DurableSession;
    // this transport does not add any affected-row acceptance predicate.
    fetch(
        transport,
        Statement::InsertEvent,
        binds,
        Extent::All,
        unlock,
    )
}
