use super::*;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn sample(phase: PhaseMetricKindV1) -> PhaseMetricEventV1 {
    PhaseMetricEventV1 {
        scope_digest: Digest32::of_bytes(b"scope"),
        operation_digest: Digest32::of_bytes(b"operation"),
        phase,
        latency_micros: 15,
        succeeded: true,
    }
}

#[test]
fn producer_records_and_worker_durably_commits_group() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("group.log");
    {
        let sink = DurablePhaseMetricSinkV1::open(
            &path, /*capacity*/ 64, /*group_size*/ 3, /*flush_interval_ms*/ 1000,
        )
        .unwrap();
        sink.record(sample(PhaseMetricKindV1::Cas)).unwrap();
        sink.record(sample(PhaseMetricKindV1::Signature)).unwrap();
        sink.record(sample(PhaseMetricKindV1::Cns)).unwrap();
        sink.flush().unwrap();
        let state = sink.status();
        assert!(state.healthy);
        assert_eq!(state.persisted_rows, 3);
        assert_eq!(state.dropped, 0);
    }
    let reopened = MetricsGroupCommitV1::open(&path).unwrap();
    assert_eq!(reopened.pending(), 0);
}

#[test]
fn refuses_missing_identity_and_stale_writer_lock() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("metrics.log");
    let first = DurablePhaseMetricSinkV1::open(
        &path, /*capacity*/ 2, /*group_size*/ 2, /*flush_interval_ms*/ 25,
    )
    .unwrap();
    assert!(
        DurablePhaseMetricSinkV1::open(
            &path, /*capacity*/ 2, /*group_size*/ 2, /*flush_interval_ms*/ 25
        )
        .is_err()
    );
    let mut invalid = sample(PhaseMetricKindV1::NeuronFeature);
    invalid.operation_digest = Digest32::ZERO;
    assert_eq!(
        first.record(invalid),
        Err(PhaseMetricSinkErrorV1::Unavailable)
    );
    drop(first);
    let reopened = DurablePhaseMetricSinkV1::open(
        &path, /*capacity*/ 2, /*group_size*/ 2, /*flush_interval_ms*/ 25,
    )
    .unwrap();
    assert!(reopened.healthy());
}

#[test]
fn metrics_flush_barrier_and_restart_preserve_exact_committed_sample_counts() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("metrics.log");
    {
        let sink = DurablePhaseMetricSinkV1::open(
            &path, /*capacity*/ 8, /*group_size*/ 3, /*flush_interval_ms*/ 60_000,
        )
        .unwrap();
        sink.record(sample(PhaseMetricKindV1::Admission)).unwrap();
        sink.record(sample(PhaseMetricKindV1::Microbatch)).unwrap();
        sink.flush().unwrap();
        assert_eq!(sink.status().persisted_rows, 2);
        assert_eq!(sink.status().persisted_batches, 1);
    }
    {
        let sink = DurablePhaseMetricSinkV1::open(
            &path, /*capacity*/ 8, /*group_size*/ 3, /*flush_interval_ms*/ 60_000,
        )
        .unwrap();
        sink.record(sample(PhaseMetricKindV1::NeuronFeature))
            .unwrap();
        sink.flush().unwrap();
        assert_eq!(sink.status().persisted_rows, 1);
    }
    let reopened = MetricsGroupCommitV1::open(&path).unwrap();
    assert_eq!(reopened.committed_rows(), 3);
    assert_eq!(reopened.committed_groups(), 2);
}

#[test]
fn metrics_abrupt_exit_fixture() {
    // The child is intentionally isolated in another process: process::exit
    // skips Drop and simulates losing unflushed, in-memory telemetry.
    let Some(path) = std::env::var_os("HEPTA_METRICS_ABORT_PATH") else {
        return;
    };
    let mut writer = MetricsGroupCommitV1::open(path).unwrap();
    writer
        .stage(MetricSampleV1 {
            scope_digest: Digest32::of_bytes(b"scope"),
            operation_digest: Digest32::of_bytes(b"committed"),
            phase: MetricPhaseV1::Admission,
            latency_micros: 1,
            succeeded: true,
        })
        .unwrap();
    writer.flush().unwrap();
    writer
        .stage(MetricSampleV1 {
            scope_digest: Digest32::of_bytes(b"scope"),
            operation_digest: Digest32::of_bytes(b"not-committed"),
            phase: MetricPhaseV1::Microbatch,
            latency_micros: 2,
            succeeded: true,
        })
        .unwrap();
    std::process::exit(/*code*/ 91);
}

#[test]
fn metrics_abrupt_process_exit_recovers_committed_prefix_and_exposes_loss_window() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("metrics.log");
    let status = std::process::Command::new(std::env::current_exe().unwrap())
        .arg("--exact")
        .arg("metrics_sink::tests::metrics_abrupt_exit_fixture")
        .arg("--nocapture")
        .env("HEPTA_METRICS_ABORT_PATH", &path)
        .status()
        .unwrap();
    assert_eq!(status.code(), Some(91));
    let reopened = MetricsGroupCommitV1::open(&path).unwrap();
    assert_eq!(reopened.committed_rows(), 1);
    assert_eq!(reopened.committed_groups(), 1);
    assert_eq!(reopened.pending(), 0);
}

#[test]
fn every_current_phase_round_trips_through_the_owned_journal() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("all-phases.log");
    let phases = [
        PhaseMetricKindV1::Admission,
        PhaseMetricKindV1::Microbatch,
        PhaseMetricKindV1::Cas,
        PhaseMetricKindV1::Signature,
        PhaseMetricKindV1::Cns,
        PhaseMetricKindV1::NeuronFeature,
        PhaseMetricKindV1::Wal,
        PhaseMetricKindV1::NduRead,
        PhaseMetricKindV1::FinalUse,
    ];
    {
        let sink = DurablePhaseMetricSinkV1::open(
            &path, /*capacity*/ 16, /*group_size*/ 9, /*flush_interval_ms*/ 60_000,
        )
        .unwrap();
        for phase in phases {
            sink.record(sample(phase)).unwrap();
        }
        sink.flush().unwrap();
        assert_eq!(
            sink.status(),
            PhaseMetricWriterStatusV1 {
                healthy: true,
                dropped: 0,
                persisted_batches: 1,
                persisted_rows: 9,
            }
        );
    }
    {
        let reopened = MetricsGroupCommitV1::open(&path).unwrap();
        assert_eq!(reopened.committed_rows(), 9);
        assert_eq!(reopened.committed_groups(), 1);
        assert_eq!(reopened.pending(), 0);
    }
    // Inspect only after the real writer owner has released its file lock.
    let raw = std::fs::read_to_string(&path).unwrap();
    let lines = raw.lines().collect::<Vec<_>>();
    assert_eq!(lines.len(), 1);
    let payload = lines[0].rsplit_once('|').expect("group payload").1;
    let encoded_phases = payload
        .split(';')
        .map(|row| row.split(':').nth(/*n*/ 2).expect("phase column"))
        .collect::<Vec<_>>();
    assert_eq!(
        encoded_phases,
        ["1", "2", "3", "4", "5", "6", "7", "8", "9"]
    );
}
