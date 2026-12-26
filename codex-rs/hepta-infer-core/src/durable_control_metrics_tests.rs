use super::DurableInferenceControl;
use super::native;
use super::production_tests::Fixture;
use super::production_tests::TestResult;
use super::production_tests::request;
use codex_hepta_evidence::metrics_group_commit::MetricsGroupCommitV1;
use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use pretty_assertions::assert_eq;
use std::fs;
use std::sync::Arc;

#[test]
fn native_and_legacy_wal_fsync_emit_non_authorizing_phase_metrics() -> TestResult {
    let fixture = Fixture::new("wal-metrics")?;
    let path = fixture.path("control.wal");
    let metrics_path = fixture.path("metrics.wal");
    let sink = Arc::new(DurablePhaseMetricSinkV1::open(
        &metrics_path,
        /*capacity*/ 32,
        /*group_size*/ 16,
        /*flush_interval_ms*/ 60_000,
    )?);
    let mut owner =
        DurableInferenceControl::open(&path, /*capacity*/ 32)?.with_metrics_sink(Arc::clone(&sink));
    assert!(owner.production_metrics_ready());
    owner.submit(/*now_ms*/ 100, request("request.1"))?;
    owner.reserve_native(
        native::NativeRequest {
            request_id: "native.1".to_string(),
            principal_id: "principal.1".to_string(),
            worker_generation: 2,
            model: "model".to_string(),
            payload_digest: "a".repeat(/*n*/ 64),
        },
        /*maximum_in_flight*/ 1,
    )?;
    assert!(owner.flush_production_metrics());
    assert_eq!(sink.status().persisted_rows, 2);
    drop(owner);
    drop(sink);
    let journal = MetricsGroupCommitV1::open(&metrics_path)?;
    assert_eq!(journal.committed_rows(), 2);
    drop(journal);
    // Read only after the actual Evidence writer has released its Windows lock.
    let raw = fs::read_to_string(&metrics_path)?;
    let events = raw
        .lines()
        .filter_map(|line| line.rsplit_once('|').map(|(_, payload)| payload))
        .flat_map(|payload| payload.split(';'))
        .map(|row| row.split(':').collect::<Vec<_>>())
        .collect::<Vec<_>>();
    assert_eq!(events.len(), 2);
    for event in &events {
        assert_eq!(event.len(), 5);
        assert_eq!(event[2], "7");
        assert_eq!(event[4], "1");
        assert_ne!(event[0], Digest32::ZERO.to_string());
        assert_ne!(event[1], Digest32::ZERO.to_string());
    }
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32)?;
    assert_eq!(
        reopened.get("request.1").map(|record| record.revision),
        Some(1)
    );
    assert!(reopened.native_record("native.1").is_some());
    assert!(!reopened.production_metrics_ready());
    Ok(())
}

#[test]
fn evidence_outage_is_not_an_authorization_failure_or_wal_retry() -> TestResult {
    let fixture = Fixture::new("wal-metrics-failed")?;
    let path = fixture.path("control.wal");
    let metrics_path = fixture.path("metrics.wal");
    fs::write(&metrics_path, b"")?;
    // A real read-only File passes replay but rejects the Evidence append.
    let sink = Arc::new(DurablePhaseMetricSinkV1::open_file(
        fs::File::open(&metrics_path)?,
        /*capacity*/ 32,
        /*group_size*/ 16,
        /*flush_interval_ms*/ 60_000,
    )?);
    assert!(
        sink.record(PhaseMetricEventV1 {
            scope_digest: Digest32::of_bytes(b"scope"),
            operation_digest: Digest32::of_bytes(b"operation"),
            phase: PhaseMetricKindV1::Wal,
            latency_micros: 1,
            succeeded: true,
        })
        .is_ok()
    );
    assert!(sink.flush().is_err());
    let mut owner =
        DurableInferenceControl::open(&path, /*capacity*/ 32)?.with_metrics_sink(Arc::clone(&sink));
    assert!(!owner.production_metrics_ready());
    assert_eq!(
        owner.submit(/*now_ms*/ 100, request("request.1"))?.revision,
        1
    );
    assert!(!owner.production_metrics_ready());
    assert!(!owner.flush_production_metrics());
    let committed_length = owner.file.metadata()?.len();
    assert_eq!(
        owner.submit(/*now_ms*/ 100, request("request.1"))?.revision,
        1
    );
    assert_eq!(
        owner.file.metadata()?.len(),
        committed_length,
        "idempotent submit must not append another WAL event"
    );
    let replacement = Arc::new(DurablePhaseMetricSinkV1::open(
        fixture.path("replacement-metrics.wal"),
        /*capacity*/ 32,
        /*group_size*/ 16,
        /*flush_interval_ms*/ 60_000,
    )?);
    owner = owner.with_metrics_sink(replacement);
    assert!(
        !owner.production_metrics_ready(),
        "replacement must not clear a prior loss"
    );
    drop(owner);
    drop(sink);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32)?;
    assert_eq!(
        reopened.get("request.1").map(|record| record.revision),
        Some(1)
    );
    Ok(())
}
