use super::DurableInferenceControl;
use super::Error;
use super::RequestRecord;
use super::RequestState;
use super::production_tests::Fixture;
use super::production_tests::TestResult;
use super::production_tests::request;
use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::fs;
use std::sync::Arc;

std::thread_local! {
    static PANIC_NEXT_RECORD: Cell<bool> = const { Cell::new(/*value*/ false) };
}

// This test-only fault unwinds at the real post-sync observation boundary.
// Production continues to accept only the concrete Evidence writer.
pub(super) fn panic_if_armed() {
    PANIC_NEXT_RECORD.with(|armed| {
        assert!(
            !armed.replace(/*val*/ false),
            "injected metrics observation panic after durable append"
        );
    });
}

struct PanicNextRecord;

impl PanicNextRecord {
    fn arm() -> Self {
        PANIC_NEXT_RECORD.with(|armed| {
            assert!(!armed.replace(/*val*/ true), "metrics panic already armed");
        });
        Self
    }
}

impl Drop for PanicNextRecord {
    fn drop(&mut self) {
        PANIC_NEXT_RECORD.with(|armed| armed.set(/*val*/ false));
    }
}

#[test]
fn metrics_panic_fences_the_original_writer_until_cold_replay() -> TestResult {
    let fixture = Fixture::new("metrics-panic")?;
    let path = fixture.path("control.wal");
    let sink = Arc::new(DurablePhaseMetricSinkV1::open(
        fixture.path("metrics.wal"),
        /*capacity*/ 32,
        /*group_size*/ 16,
        /*flush_interval_ms*/ 60_000,
    )?);
    let mut owner =
        DurableInferenceControl::open(&path, /*capacity*/ 32)?.with_metrics_sink(Arc::clone(&sink));
    assert!(owner.production_metrics_ready());
    let request = request("metric-panic-request");
    let expected = RequestRecord {
        request: request.clone(),
        revision: 1,
        state: RequestState::Pending,
        reservation: None,
        assignment: None,
        terminal_observation_digest: None,
        consumed_tokens: 0,
        usage_units: 0,
    };

    let fault = PanicNextRecord::arm();
    let observed = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        owner.submit(/*now_ms*/ 100, request.clone())
    }));
    drop(fault);
    assert!(observed.is_err());
    assert!(owner.get(&request.request_id).is_none());
    let committed_length = owner.file.metadata()?.len();
    assert!(committed_length > 0);
    assert!(matches!(
        owner.submit(/*now_ms*/ 100, request.clone()),
        Err(Error::WriterUnavailable)
    ));
    assert_eq!(owner.file.metadata()?.len(), committed_length);
    assert!(!owner.production_metrics_ready());
    assert!(!owner.flush_production_metrics());
    drop(owner);
    drop(sink);

    // Close the actual file owner before cold replay, including on Windows.
    let committed_bytes = fs::read(&path)?;
    let recovered = DurableInferenceControl::open(&path, /*capacity*/ 32)?;
    assert_eq!(recovered.get(&request.request_id), Some(&expected));
    drop(recovered);
    assert_eq!(fs::read(&path)?, committed_bytes);
    Ok(())
}
