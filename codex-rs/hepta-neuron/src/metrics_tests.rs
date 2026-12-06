use super::*;

use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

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
            .expect("open")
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
    Generation::new(1).expect("generation")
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
        .expect("open");
    let receipt = writer.append_group(&[event(1), event(2)]).expect("commit");
    assert_eq!(receipt.committed_events, 2);
    assert_eq!(receipt.first_sequence, 1);
    assert_eq!(receipt.final_sequence, 2);
    assert_eq!(receipt.data_syncs, 1);
    drop(writer);
    let mut replay = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("reopen");
    assert_eq!(
        replay
            .append_group(&[event(3)])
            .expect("append")
            .final_sequence,
        3
    );
}

#[test]
fn initialization_rewinds_an_empty_file_with_a_nonzero_cursor() {
    let fixture = Fixture::new();
    let mut file = fixture.file();
    file.seek(SeekFrom::Start(HEADER_LEN as u64))
        .expect("position an empty file away from its beginning");
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(file, scope(), generation())
        .expect("initialize the empty ledger");
    let metric = event(5);
    let committed = writer
        .append_group(std::slice::from_ref(&metric))
        .expect("commit to the initialized ledger");
    drop(writer);

    let reopened = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("reopen the acknowledged ledger");
    assert_eq!(reopened.recorded_sequence(), committed.final_sequence);
    assert!(reopened.contains_committed_plan(metric.plan_digest));
}

#[test]
fn append_restores_the_end_after_a_shared_handle_reads_the_header() {
    let fixture = Fixture::new();
    let file = fixture.file();
    let mut observer = file.try_clone().expect("retain a readback handle");
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(file, scope(), generation())
        .expect("initialize the ledger");
    let first = event(5);
    let second = event(6);
    writer
        .append_group(std::slice::from_ref(&first))
        .expect("commit the first record");
    observer.seek(SeekFrom::Start(0)).expect("read the header");
    observer
        .read_exact(&mut [0_u8; HEADER_LEN])
        .expect("observe without changing any ledger bytes");
    let committed = writer
        .append_group(std::slice::from_ref(&second))
        .expect("commit after the readback");
    drop(writer);
    drop(observer);

    let reopened = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("every acknowledged record must remain recoverable");
    assert_eq!(reopened.recorded_sequence(), committed.final_sequence);
    assert!(reopened.contains_committed_plan(first.plan_digest));
    assert!(reopened.contains_committed_plan(second.plan_digest));
}

#[test]
fn concurrent_clone_seeks_cannot_redirect_commits_or_recovery() {
    const RECORDS: u8 = 128;
    let fixture = Fixture::new();
    let file = fixture.file();
    let mut observer = file.try_clone().expect("retain the observer");
    let recovery = file.try_clone().expect("retain the recovery handle");
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(file, scope(), generation())
        .expect("initialize the ledger");
    let reopened = std::thread::scope(|threads| {
        let (stop, stopping) = std::sync::mpsc::channel::<()>();
        let (ready, started) = std::sync::mpsc::channel();
        let observer = threads.spawn(move || -> std::io::Result<u64> {
            observer.seek(SeekFrom::Start(0))?;
            ready.send(()).expect("publish the first observer seek");
            let mut seeks = 1;
            while matches!(
                stopping.try_recv(),
                Err(std::sync::mpsc::TryRecvError::Empty)
            ) {
                observer.seek(SeekFrom::Start(0))?;
                seeks += 1;
                std::thread::yield_now();
            }
            Ok(seeks)
        });
        started.recv().expect("wait for the real observer");
        let result = (|| {
            for value in 1..=RECORDS {
                writer.append_group(&[event(value)])?;
            }
            drop(writer);
            NeuronMetricsGroupCommitWriterV1::open(recovery, scope(), generation())
        })();
        // Dropping this sender also stops the observer if an assertion unwinds.
        drop(stop);
        let seeks = observer.join().expect("join observer").expect("seek");
        assert!(seeks > 0);
        result.expect("acknowledged records must survive concurrent cursor movement")
    });
    assert_eq!(reopened.recorded_sequence(), u64::from(RECORDS));
    for value in 1..=RECORDS {
        assert!(reopened.contains_committed_plan(event(value).plan_digest));
    }
}

#[test]
fn partial_tail_is_recovered_but_complete_corruption_is_not() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("open");
    writer.append_group(&[event(1)]).expect("commit");
    drop(writer);

    let mut file = fixture.file();
    file.seek(SeekFrom::End(0)).expect("seek");
    file.write_all(&[0, 0]).expect("partial prefix");
    file.sync_data().expect("sync");
    drop(file);
    let mut reopened =
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
            .expect("recover");
    assert!(
        reopened
            .append_group(&[event(2)])
            .expect("commit")
            .recovered_partial_tail
    );
    drop(reopened);

    let mut file = fixture.file();
    file.seek(SeekFrom::End(-1)).expect("seek");
    let mut old_byte = [0_u8; 1];
    file.read_exact(&mut old_byte).expect("read");
    file.seek(SeekFrom::End(-1)).expect("seek");
    file.write_all(&[old_byte[0] ^ 0xFF]).expect("tamper");
    file.sync_data().expect("sync");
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
        .expect("first owner");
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
        .expect("open");
    let candidate = event(9);
    let plan = candidate.plan_digest;
    let intent = writer
        .record_dispatch_intent(plan, candidate.request_count)
        .expect("persist intent");
    assert_eq!(intent.final_sequence, 1);
    assert!(writer.contains_recorded_plan(plan));
    assert!(!writer.contains_committed_plan(plan));
    drop(writer);

    let mut reopened =
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
            .expect("reopen intent");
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
            .expect("terminal")
            .final_sequence,
        2,
    );
    drop(reopened);

    let mut terminal =
        NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
            .expect("reopen terminal");
    assert!(terminal.contains_committed_plan(plan));
    assert_eq!(terminal.completed_execution_count(), 1);
    assert_eq!(
        terminal.append_group(&[candidate]),
        Err(NeuronMetricsErrorV1::DuplicatePlan)
    );
}

#[cfg(unix)]
#[test]
fn empty_hardlinked_file_is_rejected_before_header_initialization() {
    let fixture = Fixture::new();
    let file = fixture.file();
    let alias = Fixture::new();
    std::fs::hard_link(&fixture.0, &alias.0).expect("create an alias to the empty file");
    let before_len = file.metadata().expect("metadata before open").len();
    let before = std::fs::read(&fixture.0).expect("bytes before open");

    let result = NeuronMetricsGroupCommitWriterV1::open(file, scope(), generation());
    let rejected = matches!(&result, Err(NeuronMetricsErrorV1::NotRegular));
    drop(result);

    assert_eq!(
        (
            rejected,
            std::fs::metadata(&fixture.0)
                .expect("metadata after open")
                .len(),
            std::fs::read(&alias.0).expect("aliased bytes after open"),
        ),
        (true, before_len, before),
        "an aliased inode must be rejected before initializing the ledger",
    );
}

#[cfg(unix)]
#[test]
fn existing_hardlinked_ledger_is_rejected_without_modifying_committed_bytes() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("initialize an unaliased ledger");
    writer.append_group(&[event(1), event(2)]).expect("commit");
    drop(writer);

    let alias = Fixture::new();
    std::fs::hard_link(&fixture.0, &alias.0).expect("alias the committed ledger");
    let file = alias.file();
    let before_len = file.metadata().expect("metadata before reopen").len();
    let before = std::fs::read(&fixture.0).expect("committed bytes before reopen");

    let result = NeuronMetricsGroupCommitWriterV1::open(file, scope(), generation());
    let rejected = matches!(&result, Err(NeuronMetricsErrorV1::NotRegular));
    drop(result);

    assert_eq!(
        (
            rejected,
            std::fs::metadata(&fixture.0)
                .expect("metadata after reopen")
                .len(),
            std::fs::read(&alias.0).expect("committed aliased bytes after reopen"),
        ),
        (true, before_len, before),
        "a complete ledger must retain its bytes when alias enrollment is rejected",
    );
}

#[test]
fn failed_open_releases_its_lock_while_a_cloned_handle_is_alive() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("initialize the ledger");
    let committed = writer.append_group(&[event(1)]).expect("commit");
    drop(writer);

    let file = fixture.file();
    let observer = file.try_clone().expect("retain an independent observer");
    let before = std::fs::read(&fixture.0).expect("committed bytes");
    assert!(matches!(
        NeuronMetricsGroupCommitWriterV1::open(
            file,
            Digest32::of_bytes(b"wrong owner scope"),
            generation(),
        ),
        Err(NeuronMetricsErrorV1::ScopeMismatch)
    ));

    let recovered = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("a rejected constructor must release its lock before returning");
    assert_eq!(recovered.recorded_sequence(), committed.final_sequence);
    assert!(recovered.contains_committed_plan(event(1).plan_digest));
    assert_eq!(
        std::fs::read(&fixture.0).expect("bytes after retry"),
        before
    );
    // Keep the cloned description alive through the independent owner's reopen.
    drop(observer);
}

#[path = "metrics_semantic_tests.rs"]
mod semantic_tests;
