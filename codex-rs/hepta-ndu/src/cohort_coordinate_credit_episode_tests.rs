use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

use super::super::credit;
use super::super::credit::tests::completed;
use super::super::credit::tests::one;
use super::super::tests::fixture_account;
use super::*;

const Q: i64 = 1_i64 << 32;

#[test]
fn cohort_coordinate_missing_source_rejects_before_starting_any_credit() {
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    assert_eq!(
        episode.continuous_coordinate_pullback().unwrap_err(),
        CohortErrorV2::NotPrepared
    );
    assert!(!episode.coordinate_credit_progress().started());
    assert_eq!(
        episode.coordinate_credit_progress().logical_numeric_calls(),
        (0, 0, 0)
    );
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn cohort_coordinate_missing_primal_keeps_source_but_cannot_publish_receipt() {
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    let original = episode.prepare(&one()).unwrap().digest();
    assert_eq!(
        episode.continuous_coordinate_pullback().unwrap_err(),
        CohortErrorV2::ValuationIncomplete
    );
    let progress = episode.coordinate_credit_progress();
    assert!(progress.started());
    assert_eq!(
        progress.first_error(),
        Some(CohortErrorV2::ValuationIncomplete)
    );
    assert!(progress.binding().is_none());
    assert!(progress.receipt().is_none());
    assert!(progress.local_attempts().is_empty());
    assert_eq!(episode.retained_source().unwrap().digest(), original);
    assert_eq!(account.snapshot().issued_counters, 1);
}

#[test]
fn cohort_coordinate_successful_attempt_cannot_be_reentered_or_reset() {
    let (account, mut episode) = completed(&one(), &[-Q], 0, 1_000_000);
    let charged = episode
        .continuous_coordinate_pullback()
        .unwrap()
        .charged_units();
    let binding = episode
        .coordinate_credit_progress()
        .receipt()
        .unwrap()
        .binding();
    let spent = episode.local_spent_units();
    assert_eq!(
        episode.continuous_coordinate_pullback().unwrap_err(),
        CohortErrorV2::CoordinateCreditAlreadyStarted
    );
    assert_eq!(episode.local_spent_units(), spent);
    assert_eq!(
        episode.coordinate_credit_progress().logical_numeric_calls(),
        (2, 1, 1)
    );
    assert_eq!(
        episode
            .coordinate_credit_progress()
            .receipt()
            .unwrap()
            .binding(),
        binding
    );
    assert_eq!(
        episode
            .coordinate_credit_progress()
            .receipt()
            .unwrap()
            .charged_units(),
        charged
    );
    assert_eq!(
        episode.first_error(),
        Some(CohortErrorV2::CoordinateCreditAlreadyStarted)
    );
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn cohort_coordinate_whole_reference_cap_precedes_any_output_array_copy() {
    let (_, mut episode) = completed(&one(), &[-Q], 0, 1_000_000);
    let value = episode.valuation_progress().receipt().unwrap().value();
    // Private guard injection; no public report can overwrite this count.
    episode.state.retained = COHORT_MAX_RETAINED_REFERENCES_V2;
    assert_eq!(
        episode.continuous_coordinate_pullback().unwrap_err(),
        CohortErrorV2::Shape
    );
    let progress = episode.coordinate_credit_progress();
    assert!(progress.started());
    assert!(progress.binding().is_none());
    assert!(progress.local_attempts().is_empty());
    assert!(progress.edge_attempts().is_empty());
    assert!(progress.terminal_attempts().is_empty());
    assert!(progress.done_fee_credits().is_empty());
    assert!(progress.receipt().is_none());
    assert_eq!(
        episode.retained_source_references(),
        COHORT_MAX_RETAINED_REFERENCES_V2
    );
    assert_eq!(
        episode.valuation_progress().receipt().unwrap().value(),
        value
    );
}

#[test]
fn cohort_coordinate_entry_precharge_rejects_without_a_fresh_episode_budget() {
    let (_, reference) = completed(&one(), &[-Q], 0, 1_000_000);
    let prefix_spent = reference.local_spent_units();
    let (account, mut episode) = completed(&one(), &[-Q], 0, prefix_spent + 1);
    assert_eq!(episode.local_spent_units(), prefix_spent);
    assert!(episode.continuous_coordinate_pullback().is_err());
    assert_eq!(episode.local_spent_units(), prefix_spent + 1);
    assert_eq!(account.snapshot().first_rejected_units, Some(1_024));
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(episode.coordinate_credit_progress().binding().is_none());
    assert!(
        episode
            .coordinate_credit_progress()
            .local_attempts()
            .is_empty()
    );
    assert!(episode.valuation_progress().receipt().is_some());
    let failure = episode.first_error();
    let spent = episode.local_spent_units();
    assert_eq!(episode.continuous_coordinate_pullback().err(), failure);
    assert_eq!(episode.local_spent_units(), spent);
}

/// Only this cfg(test) wrapper can inject a checkpoint return/unwind. It delegates
/// every positive charge to the real exclusive meter, never constructs an account.
struct CheckpointFailure<'a> {
    inner: &'a mut dyn WorkMeter,
    seen: u32,
    at: u32,
    unwind: bool,
}
impl WorkMeter for CheckpointFailure<'_> {
    fn charge(&mut self, report: &mut u64, units: u64) -> Result<(), WorkMeterError> {
        self.inner.charge(report, units)
    }
    fn checkpoint(&mut self, report: u64) -> Result<(), WorkMeterError> {
        self.inner.checkpoint(report)?;
        self.seen += 1;
        if self.seen == self.at {
            if self.unwind {
                panic!("synthetic coordinate checkpoint unwind");
            }
            return Err(WorkMeterError::Arithmetic);
        }
        Ok(())
    }
}
fn injected(episode: &mut EpisodeCohortV2, at: u32, unwind: bool) -> Result<(), CohortErrorV2> {
    episode.operation(|state, meter, work| {
        let source = state.source.as_ref().ok_or(CohortErrorV2::NotPrepared)?;
        let mut meter = CheckpointFailure {
            inner: meter,
            seen: 0,
            at,
            unwind,
        };
        credit::solve(
            source,
            &state.partitions,
            &state.valuation,
            &mut state.credit,
            &mut state.retained,
            &mut meter,
            work,
        )
    })
}

#[test]
fn cohort_coordinate_normal_checkpoint_error_keeps_the_returned_derivatives() {
    let (account, mut episode) = completed(&one(), &[-2 * Q], 0, 1_000_000);
    let original = episode.valuation_progress().age_attempts()[0]
        .arithmetic()
        .unwrap();
    let before = episode.local_spent_units();
    // Full validation and allocation checkpoints are 1 and 2; first local is 3.
    assert_eq!(
        injected(&mut episode, 3, false),
        Err(CohortErrorV2::Arithmetic)
    );
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.first_error(), Some(CohortErrorV2::Arithmetic));
    assert_eq!(progress.logical_numeric_calls(), (1, 0, 0));
    assert_eq!(progress.local_attempts().len(), 1);
    let row = &progress.local_attempts()[0];
    assert_eq!(row.arithmetic(), original);
    assert!(row.derivatives().is_some());
    assert!(row.mean_credit().is_some());
    assert!(row.log_e_credit().is_some());
    assert!(!row.complete());
    assert!(progress.receipt().is_none());
    assert_eq!(
        progress.observed_work_range(),
        (before, episode.local_spent_units())
    );
    assert_eq!(account.snapshot().spent_units, episode.local_spent_units());
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(account.snapshot().first_failure.is_some());
    assert!(episode.valuation_progress().receipt().is_some());
}

#[test]
fn cohort_coordinate_caught_unwind_retains_local_bytes_and_poisoned_owner() {
    let (account, mut episode) = completed(&one(), &[-2 * Q], 0, 1_000_000);
    let original = episode.valuation_progress().age_attempts()[0]
        .arithmetic()
        .unwrap();
    let result = catch_unwind(AssertUnwindSafe(|| {
        let _ = injected(&mut episode, 3, true);
    }));
    assert!(result.is_err());
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.first_error(), Some(CohortErrorV2::Unwound));
    assert_eq!(progress.logical_numeric_calls(), (1, 0, 0));
    let row = &progress.local_attempts()[0];
    assert_eq!(row.arithmetic(), original);
    assert!(row.derivatives().is_some());
    assert!(row.mean_credit().is_some());
    assert!(row.log_e_credit().is_some());
    assert!(!row.complete());
    assert!(progress.receipt().is_none());
    assert_eq!(episode.first_error(), Some(CohortErrorV2::Unwound));
    assert_eq!(
        account.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Consumer("unwound cohort operation"))
    );
    let spent = episode.local_spent_units();
    assert_eq!(
        episode.continuous_coordinate_pullback().unwrap_err(),
        CohortErrorV2::Unwound
    );
    assert_eq!(episode.local_spent_units(), spent);
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(episode.valuation_progress().receipt().is_some());
}

#[test]
fn cohort_coordinate_failed_edge_checkpoint_preserves_contribution_and_after() {
    let (_, mut episode) = completed(&one(), &[-Q], 0, 1_000_000);
    assert_eq!(
        injected(&mut episode, 4, false),
        Err(CohortErrorV2::Arithmetic)
    );
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.logical_numeric_calls(), (1, 1, 0));
    assert!(progress.local_attempts()[0].complete());
    assert_eq!(progress.edge_attempts().len(), 1);
    let row = &progress.edge_attempts()[0];
    assert_eq!(row.exact_count_ratio(), (1, 1));
    assert_eq!(row.contribution(), Some(row.mean_credit()));
    assert!(row.after().is_some());
    assert!(!row.complete());
    assert!(progress.terminal_attempts().is_empty());
    assert!(progress.receipt().is_none());
}

#[test]
fn cohort_coordinate_failed_final_checkpoint_keeps_all_rows_without_receipt() {
    let (_, mut episode) = completed(&one(), &[-Q], 0, 1_000_000);
    // validate, allocate, wait-local, edge, post-local, post-store, terminal, finish.
    assert_eq!(
        injected(&mut episode, 8, false),
        Err(CohortErrorV2::Arithmetic)
    );
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.logical_numeric_calls(), (2, 1, 1));
    assert!(progress.local_attempts().iter().all(|row| row.complete()));
    assert!(progress.edge_attempts().iter().all(|row| row.complete()));
    assert!(
        progress
            .terminal_attempts()
            .iter()
            .all(|row| row.complete())
    );
    assert_eq!(
        progress.done_fee_credits()[0].expected_and_accumulated(),
        (1, 1)
    );
    assert!(progress.receipt().is_none());
    assert!(episode.valuation_progress().receipt().is_some());
}

#[test]
fn cohort_coordinate_failed_terminal_checkpoint_keeps_both_cost_sums() {
    let (_, mut episode) = completed(&one(), &[-Q], 0, 1_000_000);
    assert_eq!(
        injected(&mut episode, 7, false),
        Err(CohortErrorV2::Arithmetic)
    );
    let progress = episode.coordinate_credit_progress();
    assert_eq!(progress.logical_numeric_calls(), (2, 1, 1));
    let row = &progress.terminal_attempts()[0];
    assert!(row.net_credit().is_some());
    assert_eq!(row.net_credit(), row.gross_credit());
    assert!(row.cumulative_cost_credit().is_some());
    assert_eq!(
        row.fee_sum_after(),
        Some(progress.done_fee_credits()[0].credit())
    );
    assert_eq!(
        row.initial_cost_sum_after(),
        Some(progress.retained_initial_cost_credit())
    );
    assert!(!row.complete());
    assert!(progress.receipt().is_none());
}
