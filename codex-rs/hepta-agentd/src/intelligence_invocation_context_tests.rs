use super::*;

use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use pretty_assertions::assert_eq;

fn live_record() -> RunStartRecordV1 {
    let mut record = crate::objective_runtime::test_run_start_record(
        "retained-context",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let now = wall_clock_micros().expect("clock");
    record.admission.observed_at_unix_micros = now;
    record.admission.deadline_unix_micros = now.checked_add(30_000_000).expect("deadline");
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    record
}

fn context(
    record: &RunStartRecordV1,
    deadline: Instant,
    writer: Option<Arc<File>>,
) -> AgentdIntelligenceInvocationContextV1 {
    AgentdIntelligenceInvocationContextV1::from_window(
        record.clone(),
        RunStartProvenance::from_record(record).expect("original provenance"),
        record.admission.observed_at_unix_micros,
        deadline,
        writer,
    )
    .expect("live context")
}

#[test]
fn context_keeps_original_record_and_instant_without_an_owner_grant() {
    let record = live_record();
    let deadline = Instant::now() + std::time::Duration::from_secs(20);
    let original = context(&record, deadline, /*writer*/ None);
    let retained = original.clone();
    assert_eq!(retained.deadline(), deadline);
    assert_eq!(retained.record_binding(), original.record_binding());
    assert!(retained.require_record(&record).is_ok());
    assert!(retained.require_writer().is_err());
    let mut changed = record;
    changed.authentication.sequence += 1;
    assert!(retained.require_record(&changed).is_err());
}

#[test]
fn context_refuses_an_elapsed_cutoff_even_with_a_live_record() {
    let record = live_record();
    let deadline = Instant::now() - std::time::Duration::from_secs(1);
    assert!(
        AgentdIntelligenceInvocationContextV1::from_window(
            record.clone(),
            RunStartProvenance::from_record(&record).expect("original provenance"),
            record.admission.observed_at_unix_micros,
            deadline,
            /*writer*/ None,
        )
        .is_err()
    );
}

#[cfg(unix)]
#[test]
fn context_retains_the_original_file_and_refuses_added_links_or_retirement() {
    use std::os::unix::fs::OpenOptionsExt;
    let temporary = tempfile::tempdir().expect("temporary original writer");
    let path = temporary.path().join("writer.lock");
    let file = Arc::new(
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&path)
            .expect("original file"),
    );
    let weak = Arc::downgrade(&file);
    let record = live_record();
    let retained = context(
        &record,
        Instant::now() + std::time::Duration::from_secs(20),
        Some(Arc::clone(&file)),
    );
    assert!(Arc::ptr_eq(
        retained.require_writer().expect("writer"),
        &file
    ));
    drop(file);
    assert!(weak.upgrade().is_some());
    let alias = temporary.path().join("writer-alias.lock");
    std::fs::hard_link(&path, &alias).expect("extra link");
    assert!(retained.require_live().is_err());
    std::fs::remove_file(alias).expect("remove extra link");
    assert!(retained.require_live().is_ok());
    std::fs::remove_file(path).expect("retire original");
    assert!(retained.require_live().is_err());
    drop(retained);
    assert!(weak.upgrade().is_none());
}
