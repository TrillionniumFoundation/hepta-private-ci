//! Fixed SQL1/4 complete fetch and SQL8/9 first-row collection.
//!
//! Resource admission is performed by the existing C/HIA bridge. This is an
//! effect transport/row collector, not a writer or a transaction policy.
//! All rows are retained before SQL1/4 callers may decode or inspect capacity.

use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::Expected;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Row;
use codex_utils_hia_native::sqlite_error_capture::Session;
use codex_utils_hia_native::sqlite_error_capture::Statement;

use crate::local_sqlite_error_bridge::ColumnFailure;
use crate::local_sqlite_error_bridge::ConsumerIssue;
use crate::local_sqlite_error_bridge::captured_failure;
use crate::local_sqlite_error_capture::FailurePoint;
use crate::local_sqlite_error_capture::UnlockNotify;
use crate::local_sqlite_fixed_rows;

/// Adapters retain the same session/namespace and use the original
/// snapshot-to-Expected helper. Calls never retry, reopen, change owner, or
/// resolve UNKNOWN. A durable adapter also retains its own extra profile and
/// observation evidence; this trait does not replace that evidence.
pub(crate) trait QueryTransport {
    fn snapshot(&self) -> Result<ResultSnapshot, BoundaryError>;
    fn expected(&self, snapshot: &ResultSnapshot) -> Expected;
    fn prepare(
        &mut self,
        statement: Statement,
        binds: &[Bind<'_>],
        expected: &Expected,
    ) -> Result<Effect, BoundaryError>;
    fn step(&mut self, expected: &Expected) -> Result<Effect, BoundaryError>;
    fn finalize(&mut self, expected: &Expected) -> Result<Effect, BoundaryError>;
}

impl QueryTransport for Session {
    fn snapshot(&self) -> Result<ResultSnapshot, BoundaryError> {
        Session::snapshot(self)
    }
    fn expected(&self, snapshot: &ResultSnapshot) -> Expected {
        Session::expected(self, snapshot)
    }
    fn prepare(
        &mut self,
        statement: Statement,
        binds: &[Bind<'_>],
        expected: &Expected,
    ) -> Result<Effect, BoundaryError> {
        Session::prepare(self, statement, binds, expected)
    }
    fn step(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        Session::step(self, expected)
    }
    fn finalize(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        Session::call(self, Call::Finalize, expected)
    }
}

#[derive(Debug)]
pub(crate) enum FetchFailure {
    Boundary(BoundaryError),
    Consumer(ConsumerIssue),
    Sqlx(sqlx::Error),
    InvalidReply(&'static str),
}
impl From<BoundaryError> for FetchFailure {
    fn from(error: BoundaryError) -> Self {
        Self::Boundary(error)
    }
}
impl From<ColumnFailure> for FetchFailure {
    fn from(error: ColumnFailure) -> Self {
        match error {
            ColumnFailure::Boundary(error) => Self::Boundary(error),
            ColumnFailure::Sqlx(error) => Self::Sqlx(error),
        }
    }
}

#[derive(Default)]
pub(crate) struct FetchTrace {
    pub prepare: Option<Effect>,
    pub steps: Vec<Effect>,
    pub rows: Vec<Row>,
    pub cleanup: Option<Result<Effect, BoundaryError>>,
}

/// Value is only the query/decode result. The owning continuation inspects the
/// separate resource/cleanup facts before another effect. A successful value
/// never authorizes commit or resolves UNKNOWN. Finalize here is an explicit
/// fresh-bridge operation, not SQLx cached-statement reset.
#[must_use = "retain the query result and inspect all resource/cleanup evidence"]
pub(crate) struct CapturedFetch<T> {
    pub value: Result<T, FetchFailure>,
    pub trace: FetchTrace,
}

impl CapturedFetch<()> {
    fn decode<T>(
        self,
        decode: impl FnOnce(&[Row]) -> Result<T, ColumnFailure>,
    ) -> CapturedFetch<T> {
        let value = self
            .value
            .and_then(|()| decode(&self.trace.rows).map_err(FetchFailure::from));
        CapturedFetch {
            value,
            trace: self.trace,
        }
    }
}

#[derive(Clone, Copy)]
enum Extent {
    All,
    First,
}

fn result(effect: &Effect, request: u64) -> Result<&ResultSnapshot, FetchFailure> {
    let result = effect
        .result
        .as_ref()
        .ok_or(FetchFailure::InvalidReply("missing result frame"))?;
    if effect.returned != 0
        || result.bridge_status != 0
        || result.semantic_code != 0
        || result.request_event != request
        || effect.errors.is_err()
    {
        return Err(FetchFailure::InvalidReply(
            "transport, resource, or error-capture reply rejected",
        ));
    }
    Ok(result)
}

fn query_error(effect: &Effect, point: FailurePoint, unlock: UnlockNotify) -> FetchFailure {
    match captured_failure(effect, point, unlock) {
        Ok(failure) => FetchFailure::Sqlx(failure.error),
        Err(error) => FetchFailure::Consumer(error),
    }
}

fn collect(
    transport: &mut impl QueryTransport,
    statement: Statement,
    binds: &[Bind<'_>],
    extent: Extent,
    unlock: UnlockNotify,
    trace: &mut FetchTrace,
) -> Result<(), FetchFailure> {
    let expected = transport.expected(&transport.snapshot()?);
    trace.prepare = Some(transport.prepare(statement, binds, &expected)?);
    let prepare = trace
        .prepare
        .as_ref()
        .ok_or(FetchFailure::InvalidReply("missing prepare"))?;
    let prepared = result(prepare, /*request*/ 7)?;
    if prepared.sqlite_rc != 0 {
        return Err(query_error(prepare, FailurePoint::Prepare, unlock));
    }
    if prepared.bind_sqlite_rc != 0 || prepared.data_status == 3 {
        return Err(query_error(prepare, FailurePoint::Bind, unlock));
    }
    if prepared.acknowledgement_event != 8
        || prepared.data_status != 0
        || prepared.physical_slots_known != 1
        || prepared.statement_slot_live != 1
        || prepare.row.is_some()
    {
        return Err(FetchFailure::InvalidReply(
            "prepare did not establish the expected statement",
        ));
    }
    loop {
        let expected = transport.expected(&transport.snapshot()?);
        let mut effect = transport.step(&expected)?;
        let observation = result(&effect, /*request*/ 10).copied();
        let mut finished = false;
        let step_result = match observation {
            Err(error) => Err(error),
            Ok(value)
                if value.sqlite_rc == 100
                    && value.acknowledgement_event == 11
                    && value.data_status == 0
                    && value.physical_slots_known == 1
                    && value.statement_slot_live == 1 =>
            {
                match effect.row.take() {
                    Some(row) if row.statement_id() == statement as u32 => {
                        trace.rows.push(row);
                        finished = matches!(extent, Extent::First);
                        Ok(())
                    }
                    Some(row) => {
                        trace.rows.push(row);
                        Err(FetchFailure::InvalidReply(
                            "row belongs to another fixed statement",
                        ))
                    }
                    None => Err(FetchFailure::InvalidReply(
                        "ROW acknowledged without a detached row",
                    )),
                }
            }
            Ok(value)
                if value.sqlite_rc == 101
                    && value.acknowledgement_event == 12
                    && value.data_status == 0
                    && value.physical_slots_known == 1
                    && value.statement_slot_live == 1
                    && effect.row.is_none() =>
            {
                finished = true;
                Ok(())
            }
            Ok(value) if !matches!(value.sqlite_rc, 0 | 100 | 101) => {
                Err(query_error(&effect, FailurePoint::Step, unlock))
            }
            Ok(_) => Err(FetchFailure::InvalidReply("unaccepted STEP result layers")),
        };
        trace.steps.push(effect);
        step_result?;
        if finished {
            return Ok(());
        }
    }
}

fn fetch(
    transport: &mut impl QueryTransport,
    statement: Statement,
    binds: &[Bind<'_>],
    extent: Extent,
    unlock: UnlockNotify,
) -> CapturedFetch<()> {
    let mut trace = FetchTrace::default();
    let value = collect(transport, statement, binds, extent, unlock, &mut trace);
    // Attempt only the original FINALIZE event after an established query
    // result. Transport/capture/invalid-reply failures and ACK25 are excluded:
    // none establishes that a later effect is safe, and no recovery is run.
    let last = trace.steps.last().or(trace.prepare.as_ref());
    let known_statement = matches!(&value, Ok(()) | Err(FetchFailure::Sqlx(_)))
        && last.is_some_and(|effect| {
            effect.returned == 0
                && effect.result.as_ref().is_some_and(|result| {
                    result.bridge_status == 0
                        && result.semantic_code == 0
                        && result.physical_slots_known == 1
                        && result.statement_slot_live == 1
                        && matches!(result.acknowledgement_event, 8 | 11 | 12 | 13)
                })
        });
    if known_statement {
        trace.cleanup = Some(transport.snapshot().and_then(|snapshot| {
            let expected = transport.expected(&snapshot);
            transport.finalize(&expected)
        }));
    }
    CapturedFetch { value, trace }
}

pub(crate) fn lease_chain(
    transport: &mut impl QueryTransport,
    lease: &str,
    unlock: UnlockNotify,
) -> CapturedFetch<()> {
    fetch(
        transport,
        Statement::LoadLeaseChain,
        &[Bind::Text(lease), Bind::Integer(4097)],
        Extent::All,
        unlock,
    )
}

pub(crate) fn current_outcome(
    transport: &mut impl QueryTransport,
    lease: &str,
    occurrence: &str,
    unlock: UnlockNotify,
) -> CapturedFetch<()> {
    fetch(
        transport,
        Statement::CurrentOutcome,
        &[Bind::Text(lease), Bind::Text(occurrence)],
        Extent::All,
        unlock,
    )
}

pub(crate) fn next_event_sequence_value(
    transport: &mut impl QueryTransport,
    lease: &str,
    unlock: UnlockNotify,
) -> CapturedFetch<Option<i64>> {
    fetch(
        transport,
        Statement::NextEventSequence,
        &[Bind::Text(lease)],
        Extent::First,
        unlock,
    )
    .decode(local_sqlite_fixed_rows::sequence_scalar)
}

pub(crate) fn event_head_value(
    transport: &mut impl QueryTransport,
    lease: &str,
    unlock: UnlockNotify,
) -> CapturedFetch<Option<String>> {
    fetch(
        transport,
        Statement::EventHead,
        &[Bind::Text(lease)],
        Extent::First,
        unlock,
    )
    .decode(local_sqlite_fixed_rows::head_scalar)
}

#[cfg(test)]
#[path = "local_sqlite_fixed_fetch_tests.rs"]
mod tests;

#[path = "local_sqlite_fixed_fetch_reconcile.rs"]
pub(crate) mod reconcile;
