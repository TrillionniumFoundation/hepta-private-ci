//! Evaluate fixed programs, then the waiting chain; no actor sees hidden rows.
//! Every numerical result is retained before the following account checkpoint.

use super::*;
use crate::riccati_common_clock::transport_counted_sums_v2;
use crate::riccati_terminal_assessment_v1;

pub(in crate::cohort_event_source_v2) fn solve_valuation(
    source: &CohortFrozenSourceV2,
    partitions: &[CohortPartitionAttemptV2],
    state: &mut CohortValuationProgressV2,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    charge(meter, work, 1)?;
    if !state.prepared {
        return Err(CohortErrorV2::ValuationNotPrepared);
    }
    if state.solve_started {
        return Err(CohortErrorV2::ValuationAlreadyStarted);
    }
    state.solve_started = true;
    terminals(source, state, retained, meter, work)?;
    done_values(source, partitions, state, meter, work)?;
    waiting_values(source, partitions, state, meter, work)?;
    charge(meter, work, 256)?;
    let root = state
        .ages
        .last()
        .filter(|attempt| attempt.complete && attempt.age == 0)
        .and_then(|attempt| attempt.arithmetic)
        .ok_or(CohortErrorV2::ValuationIncomplete)?;
    let binding = state
        .binding
        .as_ref()
        .ok_or(CohortErrorV2::AssessmentIdentity)?;
    if state.terminal_calls as usize != source.sample_count()
        || state.transport_calls as usize != state.done.len() + partitions.len()
    {
        return Err(CohortErrorV2::ValuationIncomplete);
    }
    let receipt = CohortValuationReceiptV2 {
        source: source.digest(),
        assessment_binding: state.digest.ok_or(CohortErrorV2::AssessmentIdentity)?,
        policy: binding.frozen_policy,
        value: root.value,
        terminal_calls: state.terminal_calls,
        transport_calls: state.transport_calls,
    };
    checkpoint(meter, *work)?;
    state.receipt = Some(receipt);
    Ok(())
}

fn terminals(
    source: &CohortFrozenSourceV2,
    state: &mut CohortValuationProgressV2,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    for row in 0..source.sample_count() {
        check_reference_room(*retained, 1)?;
        charge(meter, work, TERMINAL_WORK)?;
        let program = *state
            .row_program
            .get(row)
            .ok_or(CohortErrorV2::Membership)?;
        let cost = state
            .programs
            .get(program)
            .ok_or(CohortErrorV2::Membership)?
            .key
            .accumulated_cost();
        let gross = state
            .assessments
            .get(row)
            .ok_or(CohortErrorV2::AssessmentShape)?
            .gross;
        state.terminals.push(CohortTerminalAttemptV2 {
            row,
            program,
            gross,
            cumulative_cost: cost,
            net: None,
            complete: false,
        });
        *retained = retained.checked_add(1).ok_or(CohortErrorV2::Arithmetic)?;
        state.terminal_calls = state
            .terminal_calls
            .checked_add(1)
            .ok_or(CohortErrorV2::Arithmetic)?;
        // The ONLY fee subtraction. Source outcome is never passed here.
        let net = riccati_terminal_assessment_v1(gross, cost).map_err(CohortErrorV2::Numeric)?;
        state.terminals[row].net = Some(net);
        checkpoint(meter, *work)?;
        state.terminals[row].complete = true;
    }
    Ok(())
}

fn done_values(
    source: &CohortFrozenSourceV2,
    partitions: &[CohortPartitionAttemptV2],
    state: &mut CohortValuationProgressV2,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    for part in partitions {
        for (key, members) in part.done_memberships() {
            let ordinal = state.done.len();
            charge(meter, work, 512)?;
            let program = state
                .programs
                .get(ordinal)
                .ok_or(CohortErrorV2::Membership)?;
            if &program.key != key || members.is_empty() {
                return Err(CohortErrorV2::Membership);
            }
            let duration = program.duration;
            let terminal_clock = key
                .completion_clock()
                .checked_add(duration)
                .filter(|clock| *clock <= key.deadline())
                .ok_or(CohortErrorV2::ValuationIncomplete)?;
            state.done.push(CohortDoneValuationAttemptV2 {
                program: ordinal,
                count: members.len() as u32,
                terminal_clock,
                cost: key.accumulated_cost(),
                accumulated: 0,
                lower_sum: 0,
                upper_sum: 0,
                arithmetic: None,
                complete: false,
            });
            for row in members {
                charge(meter, work, 128)?;
                let terminal = state
                    .terminals
                    .get(*row)
                    .filter(|item| item.complete && item.program == ordinal)
                    .ok_or(CohortErrorV2::Membership)?;
                let net = terminal.net.ok_or(CohortErrorV2::ValuationIncomplete)?;
                let attempt = &mut state.done[ordinal];
                attempt.lower_sum = attempt
                    .lower_sum
                    .checked_add(i128::from(net.lower.raw()))
                    .ok_or(CohortErrorV2::Arithmetic)?;
                attempt.upper_sum = attempt
                    .upper_sum
                    .checked_add(i128::from(net.upper.raw()))
                    .ok_or(CohortErrorV2::Arithmetic)?;
                attempt.accumulated = attempt
                    .accumulated
                    .checked_add(1)
                    .ok_or(CohortErrorV2::Arithmetic)?;
                checkpoint(meter, *work)?;
            }
            charge(meter, work, COHORT_NUMERIC_WORK_V2)?;
            let attempt = &mut state.done[ordinal];
            if attempt.accumulated != attempt.count {
                return Err(CohortErrorV2::Membership);
            }
            state.transport_calls = state
                .transport_calls
                .checked_add(1)
                .ok_or(CohortErrorV2::Arithmetic)?;
            attempt.arithmetic = Some(
                transport_counted_sums_v2(
                    source.context().held_preference(),
                    duration,
                    attempt.count,
                    attempt.lower_sum,
                    attempt.upper_sum,
                )
                .map_err(CohortErrorV2::Numeric)?,
            );
            checkpoint(meter, *work)?;
            attempt.complete = true;
        }
    }
    Ok(())
}

fn waiting_values(
    source: &CohortFrozenSourceV2,
    partitions: &[CohortPartitionAttemptV2],
    state: &mut CohortValuationProgressV2,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    let context = source.context();
    let mut done_end = state.done.len();
    for part in partitions.iter().rev() {
        charge(meter, work, 512 + 8 * part.current_indices().len() as u64)?;
        let survivors = part.survivor_indices().len() as u32;
        let still_value = if survivors == 0 {
            None
        } else {
            Some(
                state
                    .ages
                    .last()
                    .filter(|next| {
                        next.complete
                            && part.age().checked_add(1) == Some(next.age)
                            && next.mass == survivors
                    })
                    .and_then(|next| next.arithmetic)
                    .ok_or(CohortErrorV2::ValuationIncomplete)?
                    .value,
            )
        };
        let child_clock = context
            .start_clock()
            .checked_add(part.age())
            .and_then(|clock| clock.checked_add(1))
            .filter(|clock| *clock <= context.deadline())
            .ok_or(CohortErrorV2::ValuationIncomplete)?;
        let count = part.done_memberships().count();
        let done_start = done_end
            .checked_sub(count)
            .ok_or(CohortErrorV2::Membership)?;
        let index = state.ages.len();
        state.ages.push(CohortAgeValuationAttemptV2 {
            age: part.age(),
            mass: part.current_indices().len() as u32,
            edges: Vec::new(),
            accumulated: 0,
            lower_sum: 0,
            upper_sum: 0,
            arithmetic: None,
            complete: false,
        });
        if let Some(value) = still_value {
            push_edge(
                &mut state.ages[index],
                CohortValuationEdgeV2 {
                    done_program: None,
                    count: survivors,
                    clock: child_clock,
                    cost: context.accumulated_cost(),
                    value,
                },
                meter,
                work,
            )?;
        }
        for (local, (key, members)) in part.done_memberships().enumerate() {
            let ordinal = done_start + local;
            charge(meter, work, 1_024)?;
            let done = state
                .done
                .get(ordinal)
                .filter(|row| row.complete)
                .ok_or(CohortErrorV2::ValuationIncomplete)?;
            let program = state
                .programs
                .get(ordinal)
                .ok_or(CohortErrorV2::Membership)?;
            if &program.key != key
                || key.completion_clock() != child_clock
                || done.count as usize != members.len()
                || done.cost != key.accumulated_cost()
            {
                return Err(CohortErrorV2::Membership);
            }
            let value = done
                .arithmetic
                .ok_or(CohortErrorV2::ValuationIncomplete)?
                .value;
            // Edge clock is Done time. Its continuation contains only its own
            // declared future post segment, whose terminal clock is in done.
            push_edge(
                &mut state.ages[index],
                CohortValuationEdgeV2 {
                    done_program: Some(ordinal),
                    count: members.len() as u32,
                    clock: child_clock,
                    cost: key.accumulated_cost(),
                    value,
                },
                meter,
                work,
            )?;
        }
        charge(meter, work, COHORT_NUMERIC_WORK_V2)?;
        let attempt = &mut state.ages[index];
        if attempt.accumulated != attempt.mass {
            return Err(CohortErrorV2::Membership);
        }
        state.transport_calls = state
            .transport_calls
            .checked_add(1)
            .ok_or(CohortErrorV2::Arithmetic)?;
        // Exactly one current waiting tick AFTER the conditional branch mean.
        attempt.arithmetic = Some(
            transport_counted_sums_v2(
                context.held_preference(),
                1,
                attempt.mass,
                attempt.lower_sum,
                attempt.upper_sum,
            )
            .map_err(CohortErrorV2::Numeric)?,
        );
        checkpoint(meter, *work)?;
        attempt.complete = true;
        done_end = done_start;
    }
    if done_end != 0 {
        return Err(CohortErrorV2::Membership);
    }
    Ok(())
}

fn push_edge(
    attempt: &mut CohortAgeValuationAttemptV2,
    edge: CohortValuationEdgeV2,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    charge(meter, work, 256)?;
    if edge.count == 0 {
        return Err(CohortErrorV2::Membership);
    }
    attempt.edges.push(edge);
    let edge = attempt.edges.last().ok_or(CohortErrorV2::Membership)?;
    attempt.accumulated = attempt
        .accumulated
        .checked_add(edge.count)
        .ok_or(CohortErrorV2::Arithmetic)?;
    let lo = i128::from(edge.count)
        .checked_mul(i128::from(edge.value.lower.raw()))
        .ok_or(CohortErrorV2::Arithmetic)?;
    let hi = i128::from(edge.count)
        .checked_mul(i128::from(edge.value.upper.raw()))
        .ok_or(CohortErrorV2::Arithmetic)?;
    attempt.lower_sum = attempt
        .lower_sum
        .checked_add(lo)
        .ok_or(CohortErrorV2::Arithmetic)?;
    attempt.upper_sum = attempt
        .upper_sum
        .checked_add(hi)
        .ok_or(CohortErrorV2::Arithmetic)?;
    checkpoint(meter, *work)
}
