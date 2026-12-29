//! One private counter pays preparation and every subsequent same-source step.
//! Fixed-policy V2 adds the original Q48 numerical helper; no graph, owner or fit.

use std::collections::BTreeSet;

use super::*;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work_meter::EpisodeWorkMeter;

#[derive(Debug, Default)]
struct State {
    prepare_started: bool,
    preparation: CohortPreparationV2,
    source: Option<CohortFrozenSourceV2>,
    partitions: Vec<CohortPartitionAttemptV2>,
    retained: u64,
    valuation: CohortValuationProgressV2,
    credit: CohortCoordinateCreditProgressV1,
}

/// Public reports cannot seed or reset this handle. It is deliberately non-Clone.
#[derive(Debug)]
pub struct EpisodeCohortV2 {
    counter: EpisodeCounter,
    work: u64,
    state: State,
    in_flight: bool,
    first_error: Option<CohortErrorV2>,
}
struct OperationGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for OperationGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer("unwound cohort operation"));
        }
    }
}
impl EpisodeCohortV2 {
    pub fn new(account: &EpisodeWorkAccountV1) -> Result<Self, CohortErrorV2> {
        let counter = account.counter().map_err(CohortErrorV2::Episode)?;
        Ok(Self {
            work: counter.spent(),
            counter,
            state: State::default(),
            in_flight: false,
            first_error: None,
        })
    }
    pub fn local_spent_units(&self) -> u64 {
        self.counter.spent()
    }
    pub fn retained_source_references(&self) -> u64 {
        self.state.retained
    }
    pub fn first_error(&self) -> Option<CohortErrorV2> {
        self.first_error.or(if self.in_flight {
            Some(CohortErrorV2::Unwound)
        } else {
            None
        })
    }
    pub fn preparation(&self) -> &CohortPreparationV2 {
        &self.state.preparation
    }
    pub fn partition_attempts(&self) -> &[CohortPartitionAttemptV2] {
        &self.state.partitions
    }
    /// Forensic source access remains available after a later partition failure.
    /// It cannot create a new view or restart this private counter.
    pub fn retained_source(&self) -> Option<&CohortFrozenSourceV2> {
        self.state.source.as_ref()
    }

    pub fn prepare(
        &mut self,
        input: &CohortSourceInputV2,
    ) -> Result<&CohortFrozenSourceV2, CohortErrorV2> {
        self.operation(|state, meter, work| {
            if state.prepare_started {
                return Err(CohortErrorV2::AlreadyPrepared);
            }
            state.prepare_started = true;
            let source = prepare_source(input, &mut state.preparation, meter, work)?;
            state.source = Some(source);
            Ok(())
        })?;
        self.state.source.as_ref().ok_or(CohortErrorV2::NotPrepared)
    }

    /// None is the unreachable empty-survival suffix, not a zero value or action.
    pub fn next_partition(&mut self) -> Result<Option<CohortStepViewV2<'_>>, CohortErrorV2> {
        let produced = self.operation(|state, meter, work| {
            charge(meter, work, 1)?;
            let source = state.source.as_ref().ok_or(CohortErrorV2::NotPrepared)?;
            let previous = state.partitions.last();
            if previous.is_some_and(|prior| prior.complete() && prior.survivor_indices().is_empty())
            {
                checkpoint(meter, *work)?;
                return Ok(false);
            }
            let age = match previous {
                None => 0,
                Some(prior) => prior
                    .age()
                    .checked_add(1)
                    .ok_or(CohortErrorV2::Arithmetic)?,
            };
            charge(meter, work, 128)?;
            state
                .partitions
                .push(CohortPartitionAttemptV2::empty(source.digest, age));
            let (attempt, older) = state
                .partitions
                .split_last_mut()
                .ok_or(CohortErrorV2::Membership)?;
            view::fill(
                source,
                older.last(),
                attempt,
                &mut state.retained,
                meter,
                work,
            )?;
            Ok(true)
        })?;
        if !produced {
            return Ok(None);
        }
        let source = self
            .state
            .source
            .as_ref()
            .ok_or(CohortErrorV2::NotPrepared)?;
        let last = self
            .state
            .partitions
            .last()
            .ok_or(CohortErrorV2::Membership)?;
        view::ready_view(source, last).map(Some)
    }

    /// The same private counter pays source, partitions, assessment binding and solve.
    pub fn prepare_fixed_policy_valuation(
        &mut self,
        input: &CohortValuationInputV2,
    ) -> Result<&CohortValuationProgressV2, CohortErrorV2> {
        self.operation(|state, meter, work| {
            let source = state.source.as_ref().ok_or(CohortErrorV2::NotPrepared)?;
            valuation::prepare_valuation(
                source,
                &state.partitions,
                input,
                &mut state.valuation,
                &mut state.retained,
                meter,
                work,
            )
        })?;
        Ok(&self.state.valuation)
    }

    /// No optimizer or external callback. Only the already frozen public plan.
    pub fn evaluate_fixed_policy_valuation(
        &mut self,
    ) -> Result<&CohortValuationReceiptV2, CohortErrorV2> {
        self.operation(|state, meter, work| {
            let source = state.source.as_ref().ok_or(CohortErrorV2::NotPrepared)?;
            valuation::solve_valuation(
                source,
                &state.partitions,
                &mut state.valuation,
                &mut state.retained,
                meter,
                work,
            )
        })?;
        self.state
            .valuation
            .receipt()
            .ok_or(CohortErrorV2::ValuationIncomplete)
    }

    /// Retained input/return prefixes are not completed valuation or owner receipts.
    pub fn valuation_progress(&self) -> &CohortValuationProgressV2 {
        &self.state.valuation
    }

    /// Fixed-unit smooth coordinates only; no weighted law, model VJP or owner adoption.
    pub fn continuous_coordinate_pullback(
        &mut self,
    ) -> Result<&CohortCoordinateCreditReceiptV1, CohortErrorV2> {
        self.operation(|state, meter, work| {
            let source = state.source.as_ref().ok_or(CohortErrorV2::NotPrepared)?;
            credit::solve(
                source,
                &state.partitions,
                &state.valuation,
                &mut state.credit,
                &mut state.retained,
                meter,
                work,
            )
        })?;
        self.state
            .credit
            .receipt()
            .ok_or(CohortErrorV2::CoordinateCreditIncomplete)
    }

    /// Partial arithmetic is forensic data; only receipt() marks a completed pullback.
    pub fn coordinate_credit_progress(&self) -> &CohortCoordinateCreditProgressV1 {
        &self.state.credit
    }

    fn operation<T>(
        &mut self,
        body: impl FnOnce(&mut State, &mut dyn WorkMeter, &mut u64) -> Result<T, CohortErrorV2>,
    ) -> Result<T, CohortErrorV2> {
        if let Some(error) = self.first_error() {
            self.first_error = Some(error);
            return Err(error);
        }
        // Set before any fallible meter entry. A caught unwind cannot reopen it.
        self.in_flight = true;
        let mut guard = OperationGuard {
            account: self.counter.account().clone(),
            returned: false,
        };
        let result = match EpisodeWorkMeter::new(&mut self.counter, self.work) {
            Ok(mut meter) => body(&mut self.state, &mut meter, &mut self.work),
            Err(error) => Err(meter_error(error)),
        };
        guard.returned = true;
        self.in_flight = false;
        if let Err(error) = result.as_ref() {
            self.first_error = Some(*error);
            self.counter
                .reject(EpisodeWorkFailureV1::Consumer("cohort operation failed"));
        }
        result
    }
}

fn prepare_source(
    input: &CohortSourceInputV2,
    prefix: &mut CohortPreparationV2,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<CohortFrozenSourceV2, CohortErrorV2> {
    charge(meter, work, 1)?;
    if input.records.is_empty() || input.records.len() > COHORT_MAX_SAMPLES_V2 {
        return Err(CohortErrorV2::Shape);
    }
    charge(meter, work, HEADER_WORK)?;
    prefix.origin = Some(input.origin.clone());
    prefix.context = Some(input.context.clone());
    prefix.profile = Some(input.profile);
    if input.profile != CohortObservationProfileV2::CompletionOrSurvivalOnly {
        return Err(CohortErrorV2::UnsupportedObservationProfile);
    }
    let context = &input.context;
    let identities = [
        input.origin.dataset,
        input.origin.model_revision,
        input.origin.disclosure,
        input.origin.units,
        input.origin.terminal_assessor,
        context.public.information,
        context.public.pending,
        context.public.eligibility,
        context.public.preference,
    ];
    if identities.into_iter().any(Digest32::is_zero)
        || context.deadline > RICCATI_MAX_CLOCK_V1
        || context.start_clock >= context.deadline
        || !(0..=4 * Q).contains(&context.accumulated_cost.raw())
        || context
            .held_preference
            .iter()
            .any(|value| !(-Q..=Q).contains(&value.raw()))
    {
        return Err(CohortErrorV2::Identity);
    }
    header(input, &mut prefix.canonical);
    if prefix.canonical.len() > MAX_HEADER_BYTES {
        return Err(CohortErrorV2::Shape);
    }
    let mut samples = BTreeSet::new();
    let mut evidence = BTreeSet::new();
    for (index, record) in input.records.iter().enumerate() {
        // Fee precedes the retained copy, bounded tree operations, and encoding.
        charge(
            meter,
            work,
            ROW_WORK + std::mem::size_of::<CohortRecordInputV2>() as u64,
        )?;
        prefix.records.push(record.clone());
        if record.state_id != context.state_id || record.action_id != context.action_id {
            return Err(CohortErrorV2::RowBinding { row: index });
        }
        if record.evidence.is_zero() {
            return Err(CohortErrorV2::Identity);
        }
        if !samples.insert(&record.sample_id) {
            return Err(CohortErrorV2::DuplicateSample { row: index });
        }
        if !evidence.insert(*record.evidence.as_array()) {
            return Err(CohortErrorV2::DuplicateEvidence { row: index });
        }
        if !(-Q..=Q).contains(&record.outcome.raw()) {
            return Err(CohortErrorV2::OutcomeRange { row: index });
        }
        let (duration, mark, public_next_state, fee) = completion(record, index)?;
        if duration == 0 || duration > context.deadline - context.start_clock {
            return Err(CohortErrorV2::InvalidDuration { row: index });
        }
        let total_cost = context
            .accumulated_cost
            .raw()
            .checked_add(fee.raw())
            .ok_or(CohortErrorV2::Arithmetic)?;
        if !(0..=4 * Q).contains(&fee.raw()) || !(0..=4 * Q).contains(&total_cost) {
            return Err(CohortErrorV2::CostDomain { row: index });
        }
        let before = prefix.canonical.len();
        row_bytes(
            record,
            duration,
            mark,
            public_next_state,
            fee,
            &mut prefix.canonical,
        );
        if prefix.canonical.len() - before > MAX_ROW_BYTES {
            return Err(CohortErrorV2::Shape);
        }
        prefix.validated += 1;
        checkpoint(meter, *work)?;
    }
    charge(meter, work, prefix.canonical.len() as u64)?;
    let digest = Digest32::of_bytes(&prefix.canonical);
    checkpoint(meter, *work)?;
    Ok(CohortFrozenSourceV2 {
        origin: prefix.origin.take().ok_or(CohortErrorV2::Identity)?,
        context: prefix.context.take().ok_or(CohortErrorV2::Identity)?,
        records: std::mem::take(&mut prefix.records),
        canonical: std::mem::take(&mut prefix.canonical),
        digest,
    })
}

fn header(input: &CohortSourceInputV2, bytes: &mut Vec<u8>) {
    bytes.extend_from_slice(b"hepta.ndu.augmented-cohort.declared-source.v2\0");
    bytes.push(1); // Exact CompletionOrSurvivalOnly profile.
    append_id(bytes, &input.origin.source_id);
    append_id(bytes, &input.origin.model_id);
    for digest in [
        input.origin.dataset,
        input.origin.model_revision,
        input.origin.disclosure,
        input.origin.units,
        input.origin.terminal_assessor,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    let context = &input.context;
    append_id(bytes, &context.state_id);
    append_id(bytes, &context.action_id);
    for digest in [
        context.public.information,
        context.public.pending,
        context.public.eligibility,
        context.public.preference,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&[context.start_clock, context.deadline]);
    bytes.extend_from_slice(&context.accumulated_cost.raw().to_be_bytes());
    for value in context.held_preference {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    bytes.extend_from_slice(&(input.records.len() as u32).to_be_bytes());
}

fn row_bytes(
    record: &CohortRecordInputV2,
    duration: u8,
    mark: &StableId,
    public_next_state: &StableId,
    fee: FixedQ32,
    bytes: &mut Vec<u8>,
) {
    append_id(bytes, &record.sample_id);
    bytes.extend_from_slice(record.evidence.as_array());
    append_id(bytes, &record.state_id);
    append_id(bytes, &record.action_id);
    append_id(bytes, &record.private_join_next_state);
    bytes.extend_from_slice(&record.outcome.raw().to_be_bytes());
    bytes.extend_from_slice(&[1, duration]); // Complete; each of the three fields is Public.
    append_id(bytes, mark);
    append_id(bytes, public_next_state);
    bytes.extend_from_slice(&fee.raw().to_be_bytes());
}

#[cfg(test)]
mod unwind_tests {
    use super::super::tests::fixture_account;
    use super::super::tests::fixture_three;
    use super::*;
    use pretty_assertions::assert_eq;
    use std::panic::AssertUnwindSafe;
    use std::panic::catch_unwind;

    #[test]
    fn cohort_caught_unwind_preserves_partial_bytes_and_poisoned_handle() {
        let account = fixture_account(1_000_000);
        let mut episode = EpisodeCohortV2::new(&account).unwrap();
        let result = catch_unwind(AssertUnwindSafe(|| {
            let _: Result<(), CohortErrorV2> = episode.operation(|state, meter, work| {
                charge(meter, work, 64)?;
                state
                    .preparation
                    .canonical
                    .extend_from_slice(b"partial-unvalidated");
                panic!("synthetic operation unwind");
            });
        }));
        assert!(result.is_err());
        assert_eq!(
            episode.preparation().canonical_prefix(),
            b"partial-unvalidated"
        );
        assert_eq!(episode.first_error(), Some(CohortErrorV2::Unwound));
        assert_eq!(
            account.snapshot().first_failure,
            Some(EpisodeWorkFailureV1::Consumer("unwound cohort operation"))
        );
        let spent = episode.local_spent_units();
        assert_eq!(
            episode.prepare(&fixture_three()).unwrap_err(),
            CohortErrorV2::Unwound
        );
        assert_eq!(episode.local_spent_units(), spent);
        assert!(episode.retained_source().is_none());
    }

    #[test]
    fn cohort_retained_reference_cap_precedes_next_member_copy() {
        let account = fixture_account(1_000_000);
        let mut episode = EpisodeCohortV2::new(&account).unwrap();
        episode.prepare(&fixture_three()).unwrap();
        // Internal guard regression only: no public API can import this total.
        episode.state.retained = COHORT_MAX_RETAINED_REFERENCES_V2 - 1;
        assert_eq!(episode.next_partition().unwrap_err(), CohortErrorV2::Shape);
        let attempt = &episode.partition_attempts()[0];
        assert!(attempt.current_indices().is_empty());
        assert_eq!(attempt.assigned_records(), 0);
        assert!(!attempt.complete());
    }
}

#[cfg(test)]
#[path = "cohort_coordinate_credit_episode_tests.rs"]
mod coordinate_credit_tests;
