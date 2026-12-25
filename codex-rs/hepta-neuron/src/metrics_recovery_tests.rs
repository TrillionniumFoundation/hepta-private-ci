use super::*;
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

    fn file(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.0)
            .expect("fixture file")
    }

    fn open(&self) -> NeuronMetricsGroupCommitWriterV1 {
        NeuronMetricsGroupCommitWriterV1::open(
            self.file(),
            d("scope"),
            Generation::new(/*value*/ 1).expect("generation"),
        )
        .expect("writer")
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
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
        .expect("legacy complete");
    writer
        .record_dispatch_intent(dispatched.plan_digest, /*request_count*/ 1)
        .expect("intent");
    writer
        .append_group(std::slice::from_ref(&dispatched))
        .expect("complete");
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
            .expect("legacy"),
        expected_legacy
    );
    assert_eq!(
        writer
            .recorded_execution(dispatched.plan_digest)
            .expect("dispatched"),
        expected_dispatched
    );
    assert_eq!(writer.completed_execution_count(), 2);
    assert!(writer.contains_committed_plan(legacy.plan_digest));
    // Windows exclusive locks deny `fs::read` from a second handle.
    drop(writer);
    let bytes = std::fs::read(&fixture.0).expect("bytes");
    let writer = fixture.open();
    assert_eq!(
        writer
            .recorded_execution(legacy.plan_digest)
            .expect("legacy"),
        expected_legacy
    );
    assert_eq!(
        writer
            .recorded_execution(dispatched.plan_digest)
            .expect("dispatched"),
        expected_dispatched
    );
    assert_eq!(writer.recorded_sequence(), 3);
    drop(writer);
    assert_eq!(std::fs::read(&fixture.0).expect("bytes"), bytes);
}

#[test]
fn unresolved_or_mismatched_terminal_stays_uncompleted_on_cold_replay() {
    let fixture = Fixture::new();
    let mut writer = fixture.open();
    let mut terminal = metric("pending");
    writer
        .record_dispatch_intent(terminal.plan_digest, /*request_count*/ 2)
        .expect("intent");
    assert_eq!(
        writer.append_group(std::slice::from_ref(&terminal)),
        Err(NeuronMetricsErrorV1::DuplicatePlan)
    );
    drop(writer);
    let mut writer = fixture.open();
    assert_eq!(
        writer
            .recorded_execution(terminal.plan_digest)
            .expect("pending"),
        None
    );
    assert_eq!(writer.completed_execution_count(), 0);
    terminal.request_count = 2;
    writer
        .append_group(std::slice::from_ref(&terminal))
        .expect("matching terminal");
    assert_eq!(
        writer
            .recorded_execution(terminal.plan_digest)
            .expect("terminal"),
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
        .expect("intent");
    writer.file = std::fs::File::open(&fixture.0).expect("read-only handle");
    writer.file.try_lock().expect("exclusive owner");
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
            .expect("cold pending"),
        None
    );
}

#[test]
fn complete_or_partial_replay_requires_same_file_sync_before_exposing_execution_facts() {
    for partial_tail in [false, true] {
        let fixture = Fixture::new();
        let mut writer = fixture.open();
        let terminal = metric("sync-boundary");
        writer
            .record_dispatch_intent(terminal.plan_digest, /*request_count*/ 1)
            .expect("intent");
        let previous_length = writer.length;

        // The real complete frame write runs before this controlled refusal.
        // This is not a simulated successful sync or a reproduced OS failure.
        let rejection = sync_faults::RejectNext::arm();
        assert_eq!(
            writer.append_group(std::slice::from_ref(&terminal)),
            Err(NeuronMetricsErrorV1::Poisoned)
        );
        assert!(rejection.was_consumed());
        drop(rejection);
        assert!(writer.poisoned);
        assert_eq!(writer.recorded_sequence(), 1);
        assert_eq!(writer.completed_execution_count(), 0);
        assert_eq!(
            writer.recorded_execution(terminal.plan_digest),
            Err(NeuronMetricsErrorV1::Poisoned)
        );
        assert_eq!(
            writer.file.metadata().expect("held file").len(),
            (previous_length + FRAME_LEN) as u64
        );
        assert!(matches!(
            NeuronMetricsGroupCommitWriterV1::open(
                fixture.file(),
                d("scope"),
                Generation::new(/*value*/ 1).expect("generation"),
            ),
            Err(NeuronMetricsErrorV1::Busy)
        ));
        drop(writer);
        let complete = std::fs::read(&fixture.0).expect("complete uncertain tail");
        if partial_tail {
            let mut file = fixture.file();
            file.seek(SeekFrom::End(0)).expect("tail");
            file.write_all(&[0]).expect("partial trailing prefix");
        }

        let rejection = sync_faults::RejectNext::arm();
        let failed = NeuronMetricsGroupCommitWriterV1::open(
            fixture.file(),
            d("scope"),
            Generation::new(/*value*/ 1).expect("generation"),
        );
        assert!(matches!(
            failed,
            Err(NeuronMetricsErrorV1::Io(std::io::ErrorKind::Other))
        ));
        assert!(rejection.was_consumed());
        drop(rejection);
        assert_eq!(
            std::fs::read(&fixture.0).expect("failed replay bytes"),
            complete
        );

        // With no refusal armed, the original same-File sync_data runs before
        // the recovered complete execution can be observed as a healthy fact.
        let writer = fixture.open();
        assert_eq!(writer.recorded_sequence(), 2);
        assert_eq!(
            writer
                .recorded_execution(terminal.plan_digest)
                .expect("confirmed fact"),
            Some(NeuronRecordedExecutionV1 {
                execution_digest: terminal.execution_digest,
                after_dispatch_intent: true,
            })
        );
        drop(writer);
        assert_eq!(
            std::fs::read(&fixture.0).expect("confirmed replay bytes"),
            complete
        );
    }
}

#[test]
fn invalid_complete_replay_is_rejected_before_any_confirmation_sync() {
    let fixture = Fixture::new();
    let mut writer = fixture.open();
    writer.append_group(&[metric("damaged")]).expect("complete");
    drop(writer);
    let mut bytes = std::fs::read(&fixture.0).expect("complete bytes");
    let last = bytes.last_mut().expect("complete WAL is not empty");
    *last ^= 1;
    std::fs::write(&fixture.0, &bytes).expect("damage checksum");

    let rejection = sync_faults::RejectNext::arm();
    let result = NeuronMetricsGroupCommitWriterV1::open(
        fixture.file(),
        d("scope"),
        Generation::new(/*value*/ 1).expect("generation"),
    );
    assert!(matches!(result, Err(NeuronMetricsErrorV1::Corrupt)));
    assert!(!rejection.was_consumed());
    drop(rejection);
    assert_eq!(std::fs::read(&fixture.0).expect("rejected bytes"), bytes);
}
