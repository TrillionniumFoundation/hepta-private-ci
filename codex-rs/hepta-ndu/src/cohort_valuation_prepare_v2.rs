//! Full source-order assessments and public-program binding. No detached counts.

use super::*;

pub(in crate::cohort_event_source_v2) fn prepare_valuation(
    source: &CohortFrozenSourceV2,
    partitions: &[CohortPartitionAttemptV2],
    input: &CohortValuationInputV2,
    state: &mut CohortValuationProgressV2,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    charge(meter, work, 1)?;
    if state.prepare_started {
        return Err(CohortErrorV2::ValuationAlreadyStarted);
    }
    state.prepare_started = true;
    let groups = complete_chain(source, partitions, meter, work)?;
    if input.assessments.len() != source.sample_count()
        || input.programs.len() != groups
        || groups == 0
        || groups > COHORT_MAX_PUBLIC_GROUPS_V2
    {
        return Err(CohortErrorV2::AssessmentShape);
    }
    check_reference_room(*retained, 2 * source.sample_count() as u64)?;
    charge(meter, work, 4_096 + 8 * source.sample_count() as u64)?;
    state.binding = Some(input.binding.clone());
    let binding = &input.binding;
    if binding.waiting_cost != CohortWaitingCostProfileV2::OnlyPublicCompletionFee {
        return Err(CohortErrorV2::UnmodeledWaitingCost);
    }
    if binding.source != source.digest()
        || binding.terminal_assessor != source.origin().terminal_assessor()
        || binding.units != source.origin().units()
        || binding.frozen_policy.is_zero()
    {
        return Err(CohortErrorV2::AssessmentIdentity);
    }
    state
        .canonical
        .extend_from_slice(b"hepta.ndu.cohort-fixed-public-policy.v2\0");
    for digest in [
        binding.source,
        binding.terminal_assessor,
        binding.units,
        binding.frozen_policy,
        crate::counted_riccati_profile_digest_v1(),
    ] {
        state.canonical.extend_from_slice(digest.as_array());
    }
    state.canonical.push(1); // Waiting has no additional fees before public Done.
    state
        .canonical
        .extend_from_slice(&(groups as u32).to_be_bytes());
    state
        .canonical
        .extend_from_slice(&(source.sample_count() as u32).to_be_bytes());
    // This is only an internal source-index map, not an input to any actor.
    state.row_program = vec![usize::MAX; source.sample_count()];
    for partition in partitions {
        for (key, members) in partition.done_memberships() {
            let ordinal = state.programs.len();
            charge(meter, work, PROGRAM_WORK)?;
            let program = input
                .programs
                .get(ordinal)
                .ok_or(CohortErrorV2::AssessmentShape)?;
            state.programs.push(program.clone());
            if &program.key != key
                || program.definition.is_zero()
                || program.profile != CohortPostProfileV2::HeldPreferenceNoNewSignalNoNewFee
                || program.duration > 9
                || key
                    .completion_clock()
                    .checked_add(program.duration)
                    .is_none_or(|clock| clock > key.deadline())
            {
                return Err(CohortErrorV2::PostProgram { program: ordinal });
            }
            let before = state.canonical.len();
            encode_program(program, &mut state.canonical);
            if state.canonical.len() - before > PROGRAM_WORK as usize {
                return Err(CohortErrorV2::AssessmentShape);
            }
            for index in members {
                charge(meter, work, 128)?;
                let slot = state
                    .row_program
                    .get_mut(*index)
                    .ok_or(CohortErrorV2::Membership)?;
                if *slot != usize::MAX {
                    return Err(CohortErrorV2::Membership);
                }
                *slot = ordinal;
                *retained = retained.checked_add(1).ok_or(CohortErrorV2::Arithmetic)?;
            }
            state.validated_programs += 1;
            checkpoint(meter, *work)?;
        }
    }
    for (index, assessment) in input.assessments.iter().enumerate() {
        charge(meter, work, ASSESSMENT_WORK)?;
        state.assessments.push(assessment.clone());
        *retained = retained.checked_add(1).ok_or(CohortErrorV2::Arithmetic)?;
        let original = source
            .records()
            .get(index)
            .ok_or(CohortErrorV2::AssessmentShape)?;
        let program = state
            .row_program
            .get(index)
            .and_then(|p| state.programs.get(*p))
            .ok_or(CohortErrorV2::Membership)?;
        if &assessment.sample != original.sample_id()
            || assessment.evidence != original.evidence()
            || assessment.program != program.definition
        {
            return Err(CohortErrorV2::AssessmentBinding { row: index });
        }
        append_id(&mut state.canonical, &assessment.sample);
        state
            .canonical
            .extend_from_slice(assessment.evidence.as_array());
        state
            .canonical
            .extend_from_slice(assessment.program.as_array());
        state
            .canonical
            .extend_from_slice(&assessment.gross.raw().to_be_bytes());
        state.validated_assessments += 1;
        checkpoint(meter, *work)?;
    }
    charge(meter, work, state.canonical.len() as u64)?;
    state.digest = Some(Digest32::of_bytes(&state.canonical));
    checkpoint(meter, *work)?;
    state.prepared = true;
    Ok(())
}

/// These immutable partitions can only have been completed by the owning episode.
/// We rejoin their chain and the full terminal membership before admitting a plan.
fn complete_chain(
    source: &CohortFrozenSourceV2,
    partitions: &[CohortPartitionAttemptV2],
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<usize, CohortErrorV2> {
    if partitions.is_empty()
        || partitions.len() > usize::from(RICCATI_MAX_CLOCK_V1)
        || partitions[0].current_indices().len() != source.sample_count()
        || !partitions
            .last()
            .is_some_and(|part| part.survivor_indices().is_empty())
    {
        return Err(CohortErrorV2::ValuationIncomplete);
    }
    let mut groups = 0_usize;
    for (index, part) in partitions.iter().enumerate() {
        charge(meter, work, 128 + 16 * part.current_indices().len() as u64)?;
        if !part.complete()
            || part.source_digest() != source.digest()
            || usize::from(part.age()) != index
            || part.current_indices().is_empty()
            || (index > 0 && partitions[index - 1].survivor_indices() != part.current_indices())
        {
            return Err(CohortErrorV2::ValuationIncomplete);
        }
        groups = groups
            .checked_add(part.done_memberships().count())
            .ok_or(CohortErrorV2::Arithmetic)?;
        checkpoint(meter, *work)?;
    }
    Ok(groups)
}

fn encode_program(program: &CohortPostProgramInputV2, bytes: &mut Vec<u8>) {
    let key = &program.key;
    let public = key.public_bindings();
    for digest in [
        public.information(),
        public.pending(),
        public.eligibility(),
        public.preference(),
        key.units(),
        key.disclosure(),
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    append_id(bytes, key.action());
    bytes.extend_from_slice(&[
        key.start_clock(),
        key.deadline(),
        key.age(),
        key.completion_clock(),
    ]);
    bytes.extend_from_slice(&key.initial_cost().raw().to_be_bytes());
    for p in key.held_preference() {
        bytes.extend_from_slice(&p.raw().to_be_bytes());
    }
    append_id(bytes, key.public_mark());
    append_id(bytes, key.public_next_state());
    bytes.extend_from_slice(&key.paid_fee().raw().to_be_bytes());
    bytes.extend_from_slice(&key.accumulated_cost().raw().to_be_bytes());
    append_id(bytes, &program.action);
    bytes.extend_from_slice(program.definition.as_array());
    bytes.extend_from_slice(&[program.duration, 1]); // exact supported post profile
}
