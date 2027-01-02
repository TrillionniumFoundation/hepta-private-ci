use super::*;
use crate::cell_test_support::FixtureValue;

use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-neuron-metrics-{}-{serial}",
            std::process::id()
        ));
        Self(path)
    }

    fn file(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.0)
            .fixture_value("open")
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

fn scope() -> Digest32 {
    Digest32::of_bytes(b"scope")
}

fn generation() -> Generation {
    Generation::new(/*value*/ 1).fixture_value("generation")
}

fn event(value: u8) -> NeuronBatchMetricV1 {
    NeuronBatchMetricV1 {
        plan_digest: Digest32::of_bytes(&[value, 1]),
        execution_digest: Digest32::of_bytes(&[value, 2]),
        request_count: 2,
        elapsed_micros: 20,
        observed_cpu_micros: 0,
        observed_rss_bytes: 0,
        p95_micros: 20,
        p99_micros: 20,
        lock_wait_micros: 1,
        measurements_mask: 0b100,
    }
}

#[test]
fn group_commit_and_reopen_preserve_sequence_chain() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .fixture_value("open");
    let receipt = writer
        .append_group(&[event(/*value*/ 1), event(/*value*/ 2)])
        .fixture_value("commit");
    assert_eq!(receipt.committed_events, 2);
    assert_eq!(receipt.first_sequence, 1);
    assert_eq!(receipt.final_sequence, 2);
    assert_eq!(receipt.data_syncs, 1);
    drop(writer);
    let mut replay = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .fixture_value("reopen");
    assert_eq!(
        replay
            .append_group(&[event(/*value*/ 3)])
            .fixture_value("append")
            .final_sequence,
        3
    );
}

#[test]
fn positioned_empty_file_initializes_a_recoverable_metrics_ledger() {
    let fixture = Fixture::new();
    let mut file = fixture.file();
    file.seek(SeekFrom::Start(4_096))
        .fixture_value("position empty file");
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(file, scope(), generation())
        .fixture_value("initialize positioned empty file");
    let metric = event(/*value*/ 1);
    let receipt = writer
        .append_group(std::slice::from_ref(&metric))
        .fixture_value("commit");
    drop(writer);

    let reopened = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .fixture_value("reopen");
    assert_eq!(reopened.recorded_sequence(), receipt.final_sequence);
    assert_eq!(
        reopened.completed_execution_count(),
        receipt.committed_events
    );
    assert!(reopened.contains_committed_plan(metric.plan_digest));
}

#[test]
fn partial_tail_is_recovered_but_complete_corruption_is_not() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .fixture_value("open");
    writer
        .append_group(&[event(/*value*/ 1)])
        .fixture_value("commit");
    drop(writer);

    let mut file = fixture.file();
    file.seek(SeekFrom::End(0)).fixture_value("seek");
    file.write_all(&[0, 0]).fixture_value("partial prefix");
    file.sync_data().fixture_value("sync");
    drop(file);
    let mut reopened =
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
            .fixture_value("recover");
    assert!(
        reopened
            .append_group(&[event(/*value*/ 2)])
            .fixture_value("commit")
            .recovered_partial_tail
    );
    drop(reopened);

    let mut file = fixture.file();
    file.seek(SeekFrom::End(-1)).fixture_value("seek");
    let mut old_byte = [0_u8; 1];
    file.read_exact(&mut old_byte).fixture_value("read");
    file.seek(SeekFrom::End(-1)).fixture_value("seek");
    file.write_all(&[old_byte[0] ^ 0xFF])
        .fixture_value("tamper");
    file.sync_data().fixture_value("sync");
    drop(file);
    assert!(matches!(
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation()),
        Err(NeuronMetricsErrorV1::Corrupt)
    ));
}

#[test]
fn scope_mismatch_and_competing_writer_fail_closed() {
    let fixture = Fixture::new();
    let writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .fixture_value("first owner");
    assert!(matches!(
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation()),
        Err(NeuronMetricsErrorV1::Busy)
    ));
    drop(writer);
    assert!(matches!(
        NeuronMetricsGroupCommitWriterV1::open(
            fixture.file(),
            Digest32::of_bytes(b"other scope"),
            generation(),
        ),
        Err(NeuronMetricsErrorV1::ScopeMismatch)
    ));
}

#[test]
fn dispatch_intent_survives_reopen_and_accepts_one_matching_terminal_receipt() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .fixture_value("open");
    let candidate = event(/*value*/ 9);
    let plan = candidate.plan_digest;
    let intent = writer
        .record_dispatch_intent(plan, candidate.request_count)
        .fixture_value("persist intent");
    assert_eq!(intent.final_sequence, 1);
    assert!(writer.contains_recorded_plan(plan));
    assert!(!writer.contains_committed_plan(plan));
    drop(writer);

    let mut reopened =
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
            .fixture_value("reopen intent");
    assert!(reopened.contains_recorded_plan(plan));
    assert_eq!(reopened.completed_execution_count(), 0);
    assert_eq!(
        reopened.record_dispatch_intent(plan, candidate.request_count),
        Err(NeuronMetricsErrorV1::DuplicatePlan)
    );
    let mut wrong = candidate.clone();
    wrong.request_count += 1;
    assert_eq!(
        reopened.append_group(&[wrong]),
        Err(NeuronMetricsErrorV1::DuplicatePlan)
    );
    assert_eq!(reopened.recorded_sequence(), 1);
    assert_eq!(
        reopened
            .append_group(std::slice::from_ref(&candidate))
            .fixture_value("terminal")
            .final_sequence,
        2,
    );
    drop(reopened);

    let mut terminal =
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
            .fixture_value("reopen terminal");
    assert!(terminal.contains_committed_plan(plan));
    assert_eq!(terminal.completed_execution_count(), 1);
    assert_eq!(
        terminal.append_group(&[candidate]),
        Err(NeuronMetricsErrorV1::DuplicatePlan)
    );
}
