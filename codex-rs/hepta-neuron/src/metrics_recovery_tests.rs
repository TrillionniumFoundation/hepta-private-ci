use super::*;
use crate::cell_test_support::FixtureValue;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        Self(std::env::temp_dir().join(format!(
            "hepta-metric-recovery-{}-{serial}",
            std::process::id()
        )))
    }

    fn open(&self) -> NeuronMetricsGroupCommitWriterV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.0)
            .fixture_value("fixture file");
        NeuronMetricsGroupCommitWriterV1::open(
            file,
            d("scope"),
            Generation::new(/*value*/ 1).fixture_value("generation"),
        )
        .fixture_value("writer")
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

// Observe the original locked file at the original assertion points. A second
// pathname open cannot read through the live owner's mandatory Windows lock.
fn locked_fixture_bytes(writer: &mut NeuronMetricsGroupCommitWriterV1) -> Vec<u8> {
    let position = writer.file.stream_position().expect("fixture cursor");
    writer.file.rewind().expect("fixture rewind");
    let mut bytes = Vec::new();
    (&mut writer.file)
        .take((MAX_LEDGER_BYTES + 1) as u64)
        .read_to_end(&mut bytes)
        .expect("fixture bytes");
    writer
        .file
        .seek(SeekFrom::Start(position))
        .expect("restore fixture cursor");
    assert!(bytes.len() <= MAX_LEDGER_BYTES);
    bytes
}

fn d(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}

fn metric(name: &str) -> NeuronBatchMetricV1 {
    NeuronBatchMetricV1 {
        plan_digest: d(name),
        execution_digest: d(&format!("result:{name}")),
        request_count: 1,
        elapsed_micros: 4,
        observed_cpu_micros: 0,
        observed_rss_bytes: 0,
        p95_micros: 2,
        p99_micros: 2,
        lock_wait_micros: 0,
        measurements_mask: 0,
    }
}

#[test]
fn exact_execution_and_intent_predecessor_survive_reopen_without_changing_legacy_completion() {
    let fixture = Fixture::new();
    let mut writer = fixture.open();
    let legacy = metric("legacy");
    let dispatched = metric("dispatched");
    writer
        .append_group(std::slice::from_ref(&legacy))
        .fixture_value("legacy complete");
    writer
        .record_dispatch_intent(dispatched.plan_digest, /*request_count*/ 1)
        .fixture_value("intent");
    writer
        .append_group(std::slice::from_ref(&dispatched))
        .fixture_value("complete");
    let expected_legacy = Some(NeuronRecordedExecutionV1 {
        execution_digest: legacy.execution_digest,
        after_dispatch_intent: false,
    });
    let expected_dispatched = Some(NeuronRecordedExecutionV1 {
        execution_digest: dispatched.execution_digest,
        after_dispatch_intent: true,
    });
    assert_eq!(
        writer
            .recorded_execution(legacy.plan_digest)
            .fixture_value("legacy"),
        expected_legacy
    );
    assert_eq!(
        writer
            .recorded_execution(dispatched.plan_digest)
            .fixture_value("dispatched"),
        expected_dispatched
    );
    assert_eq!(writer.completed_execution_count(), 2);
    assert!(writer.contains_committed_plan(legacy.plan_digest));
    let bytes = locked_fixture_bytes(&mut writer);
    drop(writer);
    assert_eq!(std::fs::read(&fixture.0).fixture_value("bytes"), bytes);
    let mut writer = fixture.open();
    assert_eq!(
        writer
            .recorded_execution(legacy.plan_digest)
            .fixture_value("legacy"),
        expected_legacy
    );
    assert_eq!(
        writer
            .recorded_execution(dispatched.plan_digest)
            .fixture_value("dispatched"),
        expected_dispatched
    );
    assert_eq!(writer.recorded_sequence(), 3);
    assert_eq!(locked_fixture_bytes(&mut writer), bytes);
    drop(writer);
    assert_eq!(std::fs::read(&fixture.0).fixture_value("bytes"), bytes);
}

#[test]
fn unresolved_or_mismatched_terminal_stays_uncompleted_on_cold_replay() {
    let fixture = Fixture::new();
    let mut writer = fixture.open();
    let mut terminal = metric("pending");
    writer
        .record_dispatch_intent(terminal.plan_digest, /*request_count*/ 2)
        .fixture_value("intent");
    assert_eq!(
        writer.append_group(std::slice::from_ref(&terminal)),
        Err(NeuronMetricsErrorV1::DuplicatePlan)
    );
    drop(writer);
    let mut writer = fixture.open();
    assert_eq!(
        writer
            .recorded_execution(terminal.plan_digest)
            .fixture_value("pending"),
        None
    );
    assert_eq!(writer.completed_execution_count(), 0);
    terminal.request_count = 2;
    writer
        .append_group(std::slice::from_ref(&terminal))
        .fixture_value("matching terminal");
    assert_eq!(
        writer
            .recorded_execution(terminal.plan_digest)
            .fixture_value("terminal"),
        Some(NeuronRecordedExecutionV1 {
            execution_digest: terminal.execution_digest,
            after_dispatch_intent: true
        })
    );
}

#[cfg(unix)]
#[test]
fn uncertain_real_file_write_fences_execution_readback_until_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.open();
    let terminal = metric("write-failure");
    writer
        .record_dispatch_intent(terminal.plan_digest, /*request_count*/ 1)
        .fixture_value("intent");
    writer.file = std::fs::File::open(&fixture.0).fixture_value("read-only handle");
    writer.file.try_lock().fixture_value("exclusive owner");
    assert_eq!(
        writer.append_group(std::slice::from_ref(&terminal)),
        Err(NeuronMetricsErrorV1::Poisoned)
    );
    assert_eq!(
        writer.recorded_execution(terminal.plan_digest),
        Err(NeuronMetricsErrorV1::Poisoned)
    );
    drop(writer);
    let writer = fixture.open();
    assert_eq!(
        writer
            .recorded_execution(terminal.plan_digest)
            .fixture_value("cold pending"),
        None
    );
}
