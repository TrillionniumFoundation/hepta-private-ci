use super::*;
use crate::episode_work_meter::EpisodeWorkMeter;
use crate::episode_work_meter::LocalWorkMeter;
use crate::episode_work_meter::WorkMeter;
use crate::episode_work_meter::WorkMeterError;
use pretty_assertions::assert_eq;

fn make_account(cap: u64) -> EpisodeWorkAccountV1 {
    let (control, _) = WorkControlV1::new(10_000, cap).unwrap();
    EpisodeWorkAccountV1::new(control)
}

#[test]
fn independent_counters_do_not_deduplicate_equal_reports() {
    let account = make_account(100);
    let mut a = account.counter().unwrap();
    let mut b = account.counter().unwrap();
    let (mut ra, mut rb) = (0, 0);
    EpisodeWorkMeter::new(&mut a, 0)
        .unwrap()
        .charge(&mut ra, 10)
        .unwrap();
    EpisodeWorkMeter::new(&mut b, 0)
        .unwrap()
        .charge(&mut rb, 10)
        .unwrap();
    assert_eq!((ra, rb), (10, 10));
    assert_eq!(account.snapshot().spent_units, 22);
    assert_eq!((a.spent(), b.spent()), (11, 11));
}

#[test]
fn repeated_observation_and_new_menu_never_reset_private_work() {
    let account = make_account(100);
    let mut counter = account.counter().unwrap();
    let mut first = 0;
    {
        let mut meter = EpisodeWorkMeter::new(&mut counter, 0).unwrap();
        meter.charge(&mut first, 12).unwrap();
        meter.checkpoint(first).unwrap();
        meter.checkpoint(first).unwrap();
    }
    let mut next = 0;
    EpisodeWorkMeter::new(&mut counter, 0)
        .unwrap()
        .charge(&mut next, 9)
        .unwrap();
    assert_eq!((first, next, counter.spent()), (12, 9, 22));
    assert_eq!(account.snapshot().spent_units, 22);
}

#[test]
fn rejected_increment_keeps_both_prefixes_and_first_error() {
    let account = make_account(20);
    let mut counter = account.counter().unwrap();
    counter.charge(10).unwrap();
    let error = counter.charge(10).unwrap_err();
    assert_eq!(
        error,
        EpisodeWorkFailureV1::Control(WorkControlError::OperationBudgetExceeded,)
    );
    assert_eq!(counter.spent(), 11);
    let report = account.snapshot();
    assert_eq!(report.spent_units, 11);
    assert_eq!(report.first_rejected_units, Some(10));
    assert_eq!(counter.charge(1), Err(error));
    assert_eq!(account.counter().unwrap_err(), error);
    assert_eq!(account.snapshot(), report);
}

#[test]
fn arithmetic_overflow_rejects_without_advancing_any_prefix() {
    let account = make_account(100);
    let mut counter = account.counter().unwrap();
    counter.charge(7).unwrap();
    assert_eq!(
        counter.charge(u64::MAX),
        Err(EpisodeWorkFailureV1::Arithmetic)
    );
    assert_eq!(counter.spent(), 8);
    assert_eq!(account.snapshot().spent_units, 8);
    assert_eq!(account.snapshot().first_rejected_units, Some(u64::MAX));
}

#[test]
fn changed_report_is_never_admitted_as_private_work() {
    let account = make_account(100);
    let mut counter = account.counter().unwrap();
    let mut report = 0;
    let mut meter = EpisodeWorkMeter::new(&mut counter, 0).unwrap();
    meter.charge(&mut report, 10).unwrap();
    report = 0;
    assert_eq!(
        meter.charge(&mut report, 1),
        Err(WorkMeterError::Episode(
            EpisodeWorkFailureV1::CounterBinding,
        ))
    );
    assert_eq!(report, 0);
    assert_eq!(account.snapshot().spent_units, 11);
}

#[test]
fn detached_snapshot_cannot_refund_or_increase_admission() {
    let account = make_account(20);
    let mut counter = account.counter().unwrap();
    counter.charge(10).unwrap();
    let mut detached = account.snapshot();
    detached.spent_units = 0;
    detached.maximum_units = u64::MAX;
    detached.first_failure = None;
    assert_eq!(detached.spent_units, 0);
    assert_eq!(
        counter.charge(10),
        Err(EpisodeWorkFailureV1::Control(
            WorkControlError::OperationBudgetExceeded,
        ))
    );
    assert_eq!(account.snapshot().spent_units, 11);
}

#[test]
fn original_cancel_flag_is_shared_and_cannot_be_reset() {
    let (control, cancellation) = WorkControlV1::new(10_000, 100).unwrap();
    let original = control.clone();
    let account = EpisodeWorkAccountV1::new(control);
    let mut counter = account.counter().unwrap();
    counter.charge(5).unwrap();
    cancellation.cancel();
    assert_eq!(original.checkpoint(0), Err(WorkControlError::Cancelled));
    assert_eq!(
        counter.charge(1),
        Err(EpisodeWorkFailureV1::Control(WorkControlError::Cancelled,))
    );
    assert_eq!(account.snapshot().spent_units, 6);
}

#[test]
fn original_absolute_deadline_is_not_restarted_by_account_creation() {
    let (control, _) = WorkControlV1::new(1, 100).unwrap();
    std::thread::sleep(std::time::Duration::from_millis(5));
    let account = EpisodeWorkAccountV1::new(control);
    assert_eq!(
        account.counter().unwrap_err(),
        EpisodeWorkFailureV1::Control(WorkControlError::DeadlineExceeded,)
    );
    assert_eq!(account.snapshot().spent_units, 0);
}

#[test]
fn concurrent_explicit_charges_have_one_linearized_global_total() {
    let account = make_account(808);
    std::thread::scope(|scope| {
        for _ in 0..8 {
            let handle = account.clone();
            scope.spawn(move || {
                let mut counter = handle.counter().unwrap();
                counter.charge(100).unwrap();
                assert_eq!(counter.spent(), 101);
            });
        }
    });
    let report = account.snapshot();
    assert_eq!(report.spent_units, 808);
    assert_eq!(report.issued_counters, 8);
    assert_eq!(report.first_failure, None);
}

#[test]
fn account_identity_is_not_a_caller_chosen_digest() {
    let account = make_account(100);
    assert!(account.same(&account.clone()));
    assert!(!account.same(&make_account(100)));
}

#[test]
fn legacy_meter_retains_its_original_local_counter_semantics() {
    let (control, _) = WorkControlV1::new(10_000, 20).unwrap();
    let mut meter = LocalWorkMeter::new(&control);
    let mut report = 7;
    meter.charge(&mut report, 12).unwrap();
    assert_eq!(report, 19);
    assert_eq!(
        meter.charge(&mut report, 2),
        Err(WorkMeterError::Control(
            WorkControlError::OperationBudgetExceeded,
        ))
    );
    assert_eq!(report, 19);
}

#[test]
fn semantic_failure_is_absorbing_without_refunding_admitted_work() {
    let account = make_account(100);
    let mut counter = account.counter().unwrap();
    counter.charge(12).unwrap();
    let first = account.reject(EpisodeWorkFailureV1::Consumer("fixed failure"));
    assert_eq!(first, EpisodeWorkFailureV1::Consumer("fixed failure"));
    assert_eq!(account.reject(EpisodeWorkFailureV1::Arithmetic), first);
    assert_eq!(counter.charge(1), Err(first));
    assert_eq!(account.snapshot().spent_units, 13);
}

#[test]
fn concurrent_budget_failure_preserves_all_admitted_prefixes() {
    let account = make_account(500);
    let counters = (0..8)
        .map(|_| account.counter().unwrap())
        .collect::<Vec<_>>();
    let totals = Mutex::new(Vec::new());
    std::thread::scope(|scope| {
        for mut counter in counters {
            let totals = &totals;
            scope.spawn(move || {
                let admitted = counter.charge(100).is_ok();
                totals.lock().unwrap().push((admitted, counter.spent()));
            });
        }
    });
    let totals = totals.into_inner().unwrap();
    assert_eq!(totals.iter().filter(|(ok, _)| *ok).count(), 4);
    assert_eq!(totals.iter().map(|(_, n)| n).sum::<u64>(), 408);
    assert_eq!(account.snapshot().spent_units, 408);
    assert_eq!(account.snapshot().issued_counters, 8);
    assert_eq!(account.snapshot().first_rejected_units, Some(100));
}
