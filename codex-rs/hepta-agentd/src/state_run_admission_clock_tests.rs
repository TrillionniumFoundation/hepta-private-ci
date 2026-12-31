use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

use super::*;
use crate::AgentRunError;
use crate::RunReceipt;
use crate::RuntimeComposition;

#[derive(Clone, Copy)]
enum DurableEntry {
    CanonicalSnapshot,
    DurableRecord,
}

fn coordinator() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.lock-deadline".to_string(),
        supervisor_generation: 2,
        agentd_generation: 3,
        configuration_digest: "1".repeat(64),
        ports_digest: "2".repeat(64),
        max_active_runs: 2,
    })
    .expect("actual run coordinator")
}

fn admit(
    entry: DurableEntry,
    runs: &mut AgentRunCoordinator,
    now_ms: u64,
    record: &RunStartRecordV1,
) -> Result<RunReceipt, AgentRunError> {
    match entry {
        DurableEntry::CanonicalSnapshot => runs.start_run(
            now_ms,
            crate::run_start_projection::project_run_start(record)?,
        ),
        DurableEntry::DurableRecord => runs.start_revalidated_run_start(now_ms, record),
    }
}

#[test]
fn run_lock_wait_rechecks_original_deadline_before_both_durable_admissions() {
    for entry in [DurableEntry::CanonicalSnapshot, DurableEntry::DurableRecord] {
        let owner = Mutex::new(coordinator());
        thread::scope(|scope| {
            // Hold the actual owner from before t0 until the observed clock
            // reaches D. No scheduling assumption or long sleep releases it.
            let held = owner.lock().expect("hold run owner");
            let (sampled, waiting) = mpsc::sync_channel(/*bound*/ 0);
            let owner_ref = &owner;
            let worker = scope.spawn(move || {
                let before = crate::authbus_ingress::now_ms().expect("Unix clock");
                let deadline_ms = before.checked_add(1).expect("next millisecond");
                let mut record = crate::objective_runtime::test_run_start_record(
                    "run.lock-deadline",
                    /*sequence*/ 1,
                    RunStartObjectiveDispositionV1::Compiled,
                );
                record.admission.observed_at_unix_micros =
                    before.checked_mul(1_000).expect("Unix microseconds");
                record.admission.deadline_unix_micros =
                    deadline_ms.checked_mul(1_000).expect("original deadline");
                // Reusing t0 after the wait would admit this exact tuple.
                // These coordinator calls do not authenticate the fixture.
                assert!(admit(entry, &mut coordinator(), before, &record).is_ok());
                sampled.send(deadline_ms).expect("publish earlier sample");
                let (mut runs, current) =
                    lock_after_authentication(owner_ref, before).expect("locked current clock");
                let outcome = admit(entry, &mut runs, current, &record);
                (current, outcome, runs.run(record.snapshot.run_id.as_str()))
            });
            let deadline_ms = waiting
                .recv_timeout(Duration::from_secs(5))
                .expect("worker sampled time while owner was held");
            let watchdog = Instant::now();
            while crate::authbus_ingress::now_ms().expect("Unix clock") < deadline_ms {
                assert!(watchdog.elapsed() < Duration::from_secs(5));
                thread::yield_now();
            }
            drop(held);
            let (current, outcome, stored) = worker.join().expect("admission worker");
            assert!(current >= deadline_ms);
            assert_eq!(
                (outcome, stored),
                (Err(AgentRunError::InvalidDeadline), None)
            );
        });
    }
}

#[test]
fn locked_clock_does_not_rewind_the_prior_authentication_sample() {
    let owner = Mutex::new(coordinator());
    let (_runs, current) =
        lock_after_authentication(&owner, u64::MAX).expect("locked current clock");
    assert_eq!(current, u64::MAX);
}
