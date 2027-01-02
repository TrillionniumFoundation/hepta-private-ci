use super::*;
use pretty_assertions::assert_eq;

#[test]
fn restart_journal_writer_migrates_legacy_main_window() {
    let dir = tempfile::tempdir().expect("temp");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent");
    let release = ReleaseId::parse("release-a").expect("release");
    let journal = RestartBudgetJournal::new(
        agent,
        release,
        DurableRestartWindow {
            attempts: 2,
            window_started_unix_millis: Some(2_000),
        },
        DurableRestartWindow::empty(),
    )
    .expect("journal");
    write_restart_journal(dir.path(), &journal).expect("write");
    assert_eq!(
        read_record(dir.path())
            .expect("read")
            .and_then(|record| record.companion),
        Some(
            RestartBudgetJournal::new(
                journal.agent_id,
                journal.release_id,
                DurableRestartWindow::empty(),
                journal.matrix
            )
            .expect("companion projection")
        )
    );
    assert_eq!(
        read_main_restart_budget(dir.path())
            .expect("main projection")
            .expect("main budget")
            .attempts,
        2
    );
}
