//! Only source-owned index partitions can create these borrowed views.
//! No detached count, public-key digest, or externally supplied membership is accepted.

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::COHORT_MAX_PUBLIC_GROUPS_V2;
use super::COHORT_MAX_RETAINED_REFERENCES_V2;
use super::CohortContextInputV2;
use super::CohortErrorV2;
use super::CohortFrozenSourceV2;
use super::CohortPublicBindingsInputV2;
use super::CohortRecordInputV2;
use super::charge;
use super::checkpoint;
use super::completion;
use crate::episode_work_meter::WorkMeter;

/// The declared public history is initial context, age StillPending symbols,
/// then this Done tuple. Hidden outcome/evidence/private-next-state are absent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CohortPublicDoneKeyV2 {
    public: CohortPublicBindingsInputV2,
    units: Digest32,
    disclosure: Digest32,
    action: StableId,
    start_clock: u8,
    deadline: u8,
    age: u8,
    completion_clock: u8,
    initial_cost: FixedQ32,
    held_preference: [FixedQ32; 2],
    mark: StableId,
    public_next_state: StableId,
    paid_fee: FixedQ32,
    accumulated_cost: FixedQ32,
}
impl CohortPublicDoneKeyV2 {
    pub fn units(&self) -> Digest32 {
        self.units
    }
    pub fn disclosure(&self) -> Digest32 {
        self.disclosure
    }
    pub fn public_bindings(&self) -> &CohortPublicBindingsInputV2 {
        &self.public
    }
    pub fn start_clock(&self) -> u8 {
        self.start_clock
    }
    pub fn deadline(&self) -> u8 {
        self.deadline
    }
    pub fn initial_cost(&self) -> FixedQ32 {
        self.initial_cost
    }
    pub fn initial_public_information(&self) -> Digest32 {
        self.public.information
    }
    pub fn action(&self) -> &StableId {
        &self.action
    }
    pub fn age(&self) -> u8 {
        self.age
    }
    pub fn completion_clock(&self) -> u8 {
        self.completion_clock
    }
    pub fn public_mark(&self) -> &StableId {
        &self.mark
    }
    pub fn public_next_state(&self) -> &StableId {
        &self.public_next_state
    }
    pub fn paid_fee(&self) -> FixedQ32 {
        self.paid_fee
    }
    pub fn accumulated_cost(&self) -> FixedQ32 {
        self.accumulated_cost
    }
    pub fn held_preference(&self) -> [FixedQ32; 2] {
        self.held_preference
    }
}

#[derive(Debug)]
struct DoneGroup {
    key: CohortPublicDoneKeyV2,
    members: Vec<usize>,
}

/// Partial contents remain inspectable after rejection, but are not a ready view.
#[derive(Debug)]
pub struct CohortPartitionAttemptV2 {
    source: Digest32,
    age: u8,
    current: Vec<usize>,
    survivors: Vec<usize>,
    done: Vec<DoneGroup>,
    assigned: usize,
    complete: bool,
}
impl CohortPartitionAttemptV2 {
    pub fn source_digest(&self) -> Digest32 {
        self.source
    }
    pub fn age(&self) -> u8 {
        self.age
    }
    pub fn current_indices(&self) -> &[usize] {
        &self.current
    }
    pub fn survivor_indices(&self) -> &[usize] {
        &self.survivors
    }
    pub fn assigned_records(&self) -> usize {
        self.assigned
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
    pub fn done_memberships(&self) -> impl Iterator<Item = (&CohortPublicDoneKeyV2, &[usize])> {
        self.done
            .iter()
            .map(|group| (&group.key, group.members.as_slice()))
    }
    pub(super) fn empty(source: Digest32, age: u8) -> Self {
        Self {
            source,
            age,
            current: Vec::new(),
            survivors: Vec::new(),
            done: Vec::new(),
            assigned: 0,
            complete: false,
        }
    }
}

/// Read-only source lifetime, not an owner token, policy choice, or value receipt.
#[derive(Debug)]
pub struct CohortStepViewV2<'a> {
    source: &'a CohortFrozenSourceV2,
    partition: &'a CohortPartitionAttemptV2,
}
impl<'a> CohortStepViewV2<'a> {
    pub fn source_digest(&self) -> Digest32 {
        self.source.digest
    }
    pub fn age(&self) -> u8 {
        self.partition.age
    }
    pub fn current_count(&self) -> usize {
        self.partition.current.len()
    }
    pub fn survivor_count(&self) -> usize {
        self.partition.survivors.len()
    }
    pub fn current_records(&self) -> impl Iterator<Item = &'a CohortRecordInputV2> + 'a {
        let source = self.source;
        self.partition
            .current
            .iter()
            .map(move |index| &source.records[*index])
    }
    pub fn done_groups(&self) -> impl Iterator<Item = CohortDoneGroupViewV2<'a>> + 'a {
        let source = self.source;
        self.partition
            .done
            .iter()
            .map(move |group| CohortDoneGroupViewV2 { source, group })
    }
}
#[derive(Debug)]
pub struct CohortDoneGroupViewV2<'a> {
    source: &'a CohortFrozenSourceV2,
    group: &'a DoneGroup,
}
impl<'a> CohortDoneGroupViewV2<'a> {
    pub fn key(&self) -> &'a CohortPublicDoneKeyV2 {
        &self.group.key
    }
    pub fn count(&self) -> usize {
        self.group.members.len()
    }
    /// Audit membership; this does not expose a separate controllable node per row.
    pub fn records(&self) -> impl Iterator<Item = &'a CohortRecordInputV2> + 'a {
        let source = self.source;
        self.group
            .members
            .iter()
            .map(move |index| &source.records[*index])
    }
}

pub(super) fn ready_view<'a>(
    source: &'a CohortFrozenSourceV2,
    partition: &'a CohortPartitionAttemptV2,
) -> Result<CohortStepViewV2<'a>, CohortErrorV2> {
    if !partition.complete || partition.source != source.digest {
        return Err(CohortErrorV2::Membership);
    }
    Ok(CohortStepViewV2 { source, partition })
}

fn done_key(
    context: &CohortContextInputV2,
    scope: (Digest32, Digest32),
    age: u8,
    mark: &StableId,
    public_next_state: &StableId,
    paid_fee: FixedQ32,
) -> Result<CohortPublicDoneKeyV2, CohortErrorV2> {
    let completion_clock = context
        .start_clock
        .checked_add(age)
        .and_then(|value| value.checked_add(1))
        .ok_or(CohortErrorV2::Arithmetic)?;
    let cost = context
        .accumulated_cost
        .raw()
        .checked_add(paid_fee.raw())
        .ok_or(CohortErrorV2::Arithmetic)?;
    Ok(CohortPublicDoneKeyV2 {
        public: context.public.clone(),
        units: scope.0,
        disclosure: scope.1,
        action: context.action_id.clone(),
        start_clock: context.start_clock,
        deadline: context.deadline,
        age,
        completion_clock,
        initial_cost: context.accumulated_cost,
        held_preference: context.held_preference,
        mark: mark.clone(),
        public_next_state: public_next_state.clone(),
        paid_fee,
        accumulated_cost: FixedQ32::from_raw(cost),
    })
}

/// Prepaid indexing/copy/scan. Repeated references across ages are not new samples.
pub(super) fn fill(
    source: &CohortFrozenSourceV2,
    previous: Option<&CohortPartitionAttemptV2>,
    attempt: &mut CohortPartitionAttemptV2,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    charge(meter, work, 1)?;
    let count = previous.map_or(source.records.len(), |prior| prior.survivors.len());
    if count == 0 || attempt.source != source.digest {
        return Err(CohortErrorV2::Membership);
    }
    if let Some(prior) = previous {
        if !prior.complete
            || prior.source != source.digest
            || prior.age.checked_add(1) != Some(attempt.age)
        {
            return Err(CohortErrorV2::Membership);
        }
    } else if attempt.age != 0 {
        return Err(CohortErrorV2::Membership);
    }
    let next_age = attempt
        .age
        .checked_add(1)
        .ok_or(CohortErrorV2::Arithmetic)?;
    let additional = (count as u64)
        .checked_mul(2)
        .ok_or(CohortErrorV2::Arithmetic)?;
    if retained
        .checked_add(additional)
        .ok_or(CohortErrorV2::Arithmetic)?
        > COHORT_MAX_RETAINED_REFERENCES_V2
    {
        return Err(CohortErrorV2::Shape);
    }
    // This fee precedes vectors and the final membership bitset. It is a
    // structural schedule, not a machine-instruction or physical-time bound.
    charge(
        meter,
        work,
        128 + 16 * count as u64 + source.records.len() as u64,
    )?;
    attempt.current = previous.map_or_else(
        || (0..source.records.len()).collect(),
        |prior| prior.survivors.clone(),
    );
    *retained += count as u64;
    for position in 0..attempt.current.len() {
        charge(meter, work, 2_048)?;
        let index = attempt.current[position];
        let record = source.records.get(index).ok_or(CohortErrorV2::Membership)?;
        let (duration, mark, public_next_state, fee) = completion(record, index)?;
        if duration <= attempt.age {
            return Err(CohortErrorV2::Membership);
        }
        if duration == next_age {
            let key = done_key(
                &source.context,
                (source.origin.units, source.origin.disclosure),
                attempt.age,
                mark,
                public_next_state,
                fee,
            )?;
            let mut found = None;
            for (index, group) in attempt.done.iter().enumerate() {
                charge(meter, work, 1_024)?;
                if group.key == key {
                    found = Some(index);
                    break;
                }
            }
            let index = match found {
                Some(index) => index,
                None => {
                    if attempt.done.len() >= COHORT_MAX_PUBLIC_GROUPS_V2 {
                        return Err(CohortErrorV2::Shape);
                    }
                    charge(meter, work, 1_024)?;
                    attempt.done.push(DoneGroup {
                        key,
                        members: Vec::new(),
                    });
                    attempt.done.len() - 1
                }
            };
            charge(meter, work, 8)?;
            attempt.done[index].members.push(attempt.current[position]);
        } else {
            charge(meter, work, 8)?;
            attempt.survivors.push(index);
        }
        *retained += 1;
        attempt.assigned += 1;
        checkpoint(meter, *work)?;
    }
    charge(meter, work, 4 * count as u64)?;
    check_partition(source.records.len(), attempt)?;
    checkpoint(meter, *work)?;
    attempt.complete = true;
    Ok(())
}

/// Set equality, not just a count equation; no outcome participates in grouping.
fn check_partition(
    source_len: usize,
    attempt: &CohortPartitionAttemptV2,
) -> Result<(), CohortErrorV2> {
    let mut pending = vec![false; source_len];
    for index in &attempt.current {
        let slot = pending.get_mut(*index).ok_or(CohortErrorV2::Membership)?;
        if *slot {
            return Err(CohortErrorV2::Membership);
        }
        *slot = true;
    }
    for index in attempt
        .survivors
        .iter()
        .chain(attempt.done.iter().flat_map(|group| &group.members))
    {
        let slot = pending.get_mut(*index).ok_or(CohortErrorV2::Membership)?;
        if !*slot {
            return Err(CohortErrorV2::Membership);
        }
        *slot = false;
    }
    if attempt.assigned != attempt.current.len() || pending.into_iter().any(|value| value) {
        return Err(CohortErrorV2::Membership);
    }
    Ok(())
}

#[cfg(test)]
mod membership_tests {
    use super::super::tests::fixture_three;
    use super::*;
    use pretty_assertions::assert_eq;

    #[test]
    fn cohort_equal_counts_do_not_hide_duplicated_or_outside_membership() {
        let input = fixture_three();
        let mut attempt = CohortPartitionAttemptV2::empty(Digest32::of_bytes(b"source"), 0);
        let key = done_key(
            &input.context,
            (input.origin.units, input.origin.disclosure),
            0,
            &StableId::new("done").unwrap(),
            &StableId::new("public").unwrap(),
            FixedQ32::from_raw(0),
        )
        .unwrap();
        attempt.current = vec![0, 1];
        attempt.assigned = 2;
        attempt.done = vec![DoneGroup {
            key,
            members: vec![0, 0],
        }];
        assert_eq!(check_partition(3, &attempt), Err(CohortErrorV2::Membership));
        attempt.done[0].members = vec![0, 2];
        assert_eq!(check_partition(3, &attempt), Err(CohortErrorV2::Membership));
        attempt.done[0].members = vec![0, 1];
        assert_eq!(check_partition(3, &attempt), Ok(()));
    }
}
