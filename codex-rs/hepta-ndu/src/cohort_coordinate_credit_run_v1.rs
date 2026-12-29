//! Entry, identity/shape validation and bounded storage; no forward reevaluation.

use super::*;
use crate::RICCATI_MAX_CLOCK_V1;

#[derive(Clone, Copy)]
struct Shape {
    rows: usize,
    groups: usize,
    ages: usize,
    edges: usize,
}

pub(in crate::cohort_event_source_v2) fn solve(
    source: &CohortFrozenSourceV2,
    parts: &[CohortPartitionAttemptV2],
    primal: &CohortValuationProgressV2,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    if out.started {
        return Err(CohortErrorV2::CoordinateCreditAlreadyStarted);
    }
    out.started = true;
    out.in_flight = true;
    out.start_work = *work;
    out.reported_work = *work;
    let result = run(source, parts, primal, out, retained, meter, work);
    out.in_flight = false;
    if let Err(error) = result.as_ref() {
        out.first_error = Some(*error);
    }
    result
}

fn run(
    source: &CohortFrozenSourceV2,
    parts: &[CohortPartitionAttemptV2],
    primal: &CohortValuationProgressV2,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    prepay(out, meter, work, 1)?;
    prepay(out, meter, work, BINDING_WORK)?;
    let receipt = primal.receipt().ok_or(CohortErrorV2::ValuationIncomplete)?;
    let binding = primal
        .binding()
        .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
    let shape = shape(source, parts, primal)?;
    let required = shape
        .rows
        .checked_add(2 * shape.ages)
        .and_then(|n| n.checked_add(4 * shape.groups))
        .and_then(|n| n.checked_add(shape.edges))
        .and_then(|n| n.checked_add(1))
        .ok_or(CohortErrorV2::Arithmetic)?;
    check_room(
        *retained,
        u64::try_from(required).map_err(|_| CohortErrorV2::Arithmetic)?,
    )?;
    if !primal.prepared()
        || receipt.source_digest() != source.digest()
        || binding.source() != source.digest()
        || receipt.frozen_policy_digest() != binding.frozen_policy()
        || binding.units() != source.origin().units()
        || binding.terminal_assessor() != source.origin().terminal_assessor()
        || receipt.terminal_calls() as usize != shape.rows
        || receipt.transport_calls() as usize != shape.ages + shape.groups
        || primal.validated_assessments() != shape.rows
        || primal.validated_programs() != shape.groups
    {
        return Err(CohortErrorV2::CoordinateCreditBinding);
    }
    out.binding = Some(CohortCreditBindingV1 {
        source: source.digest(),
        assessment: receipt.assessment_binding_digest(),
        policy: receipt.frozen_policy_digest(),
        units: binding.units(),
        original_value: receipt.value(),
    });
    retained_one(retained)?;
    let checks = shape
        .rows
        .checked_add(shape.groups)
        .and_then(|n| n.checked_add(shape.ages))
        .and_then(|n| n.checked_add(shape.edges))
        .ok_or(CohortErrorV2::Arithmetic)?;
    prepay(out, meter, work, checked_units(0, checks, VALIDATE_WORK)?)?;
    validate(source, parts, primal, shape)?;
    checkpoint(meter, *work)?;
    allocate(primal, out, retained, shape, meter, work)?;
    walk::waiting(primal, out, retained, meter, work)?;
    walk::posts(primal, out, retained, meter, work)?;
    terminal::run(source, primal, out, retained, meter, work)?;
    prepay(out, meter, work, checked_units(FINISH_WORK, checks, 16)?)?;
    if out.locals.len() != shape.ages + shape.groups
        || out.edges.len() != shape.edges
        || out.terminals.len() != shape.rows
        || out.done_fees.len() != shape.groups
        || out.locals.iter().any(|row| !row.complete)
        || out.edges.iter().any(|row| !row.complete)
        || out.terminals.iter().any(|row| !row.complete)
        || out.done_fees.iter().any(|row| row.accumulated != row.count)
        || out.derivative_calls as usize != shape.ages + shape.groups
        || out.edge_scale_calls as usize != shape.edges
        || out.terminal_scale_calls as usize != shape.rows
    {
        return Err(CohortErrorV2::CoordinateCreditIncomplete);
    }
    let receipt = CohortCoordinateCreditReceiptV1 {
        binding: out.binding.ok_or(CohortErrorV2::CoordinateCreditBinding)?,
        initial_cost: source.context().accumulated_cost(),
        initial_credit: out.initial_credit,
        terminal_rows: shape.rows as u32,
        done_groups: shape.groups as u32,
        waiting_rows: shape.ages as u32,
        edge_rows: shape.edges as u32,
        charged_units: work
            .checked_sub(out.start_work)
            .ok_or(CohortErrorV2::Arithmetic)?,
    };
    checkpoint(meter, *work)?;
    out.receipt = Some(receipt);
    Ok(())
}

fn shape(
    source: &CohortFrozenSourceV2,
    parts: &[CohortPartitionAttemptV2],
    primal: &CohortValuationProgressV2,
) -> Result<Shape, CohortErrorV2> {
    let rows = source.sample_count();
    let groups = primal.programs().len();
    let ages = parts.len();
    if rows == 0
        || rows > COHORT_MAX_SAMPLES_V2
        || groups == 0
        || groups > COHORT_MAX_PUBLIC_GROUPS_V2
        || ages == 0
        || ages > usize::from(RICCATI_MAX_CLOCK_V1)
        || primal.terminals().len() != rows
        || primal.assessments().len() != rows
        || primal.done_attempts().len() != groups
        || primal.age_attempts().len() != ages
    {
        return Err(CohortErrorV2::Shape);
    }
    let mut edges = 0_usize;
    for age in primal.age_attempts() {
        if age.edges().len() > groups + 1 {
            return Err(CohortErrorV2::Shape);
        }
        edges = edges
            .checked_add(age.edges().len())
            .ok_or(CohortErrorV2::Arithmetic)?;
    }
    if edges > groups + ages {
        return Err(CohortErrorV2::Shape);
    }
    Ok(Shape {
        rows,
        groups,
        ages,
        edges,
    })
}

fn validate(
    source: &CohortFrozenSourceV2,
    parts: &[CohortPartitionAttemptV2],
    primal: &CohortValuationProgressV2,
    shape: Shape,
) -> Result<(), CohortErrorV2> {
    let mut program = 0_usize;
    let mut total_done = 0_usize;
    for (age, part) in parts.iter().enumerate() {
        let row = &primal.age_attempts()[shape.ages - 1 - age];
        let arithmetic = row
            .arithmetic()
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        let child_clock = source
            .context()
            .start_clock()
            .checked_add(age as u8)
            .and_then(|clock| clock.checked_add(1))
            .ok_or(CohortErrorV2::Arithmetic)?;
        if !part.complete()
            || part.source_digest() != source.digest()
            || part.age() as usize != age
            || !row.complete()
            || row.age() != part.age()
            || row.sample_count() as usize != part.current_indices().len()
            || row.accumulated_count() != row.sample_count()
            || arithmetic.sample_count != row.sample_count()
            || row.sums() != (arithmetic.lower_sum_raw, arithmetic.upper_sum_raw)
        {
            return Err(CohortErrorV2::CoordinateCreditBinding);
        }
        let mut edge_index = 0;
        let survivors = part.survivor_indices().len();
        if survivors != 0 {
            let next = primal
                .age_attempts()
                .get(
                    shape
                        .ages
                        .checked_sub(age + 2)
                        .ok_or(CohortErrorV2::CoordinateCreditBinding)?,
                )
                .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
            let edge = row
                .edges()
                .first()
                .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
            if next.sample_count() as usize != survivors
                || edge.done_program().is_some()
                || edge.count() as usize != survivors
                || edge.clock() != child_clock
                || edge.cumulative_cost() != source.context().accumulated_cost()
                || edge.value()
                    != next
                        .arithmetic()
                        .ok_or(CohortErrorV2::CoordinateCreditBinding)?
                        .value
            {
                return Err(CohortErrorV2::CoordinateCreditBinding);
            }
            edge_index += 1;
        }
        for (key, members) in part.done_memberships() {
            let plan = primal
                .programs()
                .get(program)
                .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
            let done = primal
                .done_attempts()
                .get(program)
                .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
            let done_arithmetic = done
                .arithmetic()
                .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
            let edge = row
                .edges()
                .get(edge_index)
                .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
            if members.is_empty()
                || plan.key() != key
                || !done.complete()
                || done.program() != program
                || done.count() as usize != members.len()
                || done.accumulated_rows() != done.count()
                || done_arithmetic.sample_count != done.count()
                || done.sums() != (done_arithmetic.lower_sum_raw, done_arithmetic.upper_sum_raw)
                || done.cumulative_cost() != key.accumulated_cost()
                || Some(done.terminal_clock())
                    != key.completion_clock().checked_add(plan.duration())
                || edge.done_program() != Some(program)
                || edge.count() != done.count()
                || edge.clock() != child_clock
                || edge.cumulative_cost() != key.accumulated_cost()
                || edge.value() != done_arithmetic.value
            {
                return Err(CohortErrorV2::CoordinateCreditBinding);
            }
            for index in members {
                if primal
                    .terminals()
                    .get(*index)
                    .is_none_or(|terminal| terminal.program() != program)
                {
                    return Err(CohortErrorV2::CoordinateCreditBinding);
                }
            }
            total_done = total_done
                .checked_add(members.len())
                .ok_or(CohortErrorV2::Arithmetic)?;
            program += 1;
            edge_index += 1;
        }
        if edge_index != row.edges().len() {
            return Err(CohortErrorV2::CoordinateCreditBinding);
        }
    }
    if program != shape.groups
        || total_done != shape.rows
        || primal
            .age_attempts()
            .last()
            .and_then(super::super::valuation::CohortAgeValuationAttemptV2::arithmetic)
            .map(|a| a.value)
            != primal
                .receipt()
                .map(super::super::valuation::CohortValuationReceiptV2::value)
    {
        return Err(CohortErrorV2::CoordinateCreditBinding);
    }
    for (index, row) in primal.terminals().iter().enumerate() {
        let record = &source.records()[index];
        let assessment = &primal.assessments()[index];
        let plan = primal
            .programs()
            .get(row.program())
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        if !row.complete()
            || row.row() != index
            || row.net().is_none()
            || row.gross() != assessment.gross()
            || row.cumulative_cost() != plan.key().accumulated_cost()
            || assessment.sample() != record.sample_id()
            || assessment.evidence() != record.evidence()
            || assessment.program() != plan.definition()
        {
            return Err(CohortErrorV2::CoordinateCreditBinding);
        }
    }
    Ok(())
}

fn allocate(
    primal: &CohortValuationProgressV2,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    shape: Shape,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    let bytes = shape
        .ages
        .checked_add(shape.groups)
        .and_then(|n| n.checked_mul(std::mem::size_of::<CohortCotangentQ32V1>()))
        .and_then(|n| {
            shape
                .groups
                .checked_mul(std::mem::size_of::<Option<CohortCotangentQ32V1>>())
                .and_then(|size| n.checked_add(size))
        })
        .and_then(|n| {
            shape
                .groups
                .checked_mul(std::mem::size_of::<CohortDoneFeeCreditV1>())
                .and_then(|size| n.checked_add(size))
        })
        .and_then(|n| {
            (shape.ages + shape.groups)
                .checked_mul(std::mem::size_of::<CohortLocalCreditAttemptV1>())
                .and_then(|size| n.checked_add(size))
        })
        .and_then(|n| {
            shape
                .edges
                .checked_mul(std::mem::size_of::<CohortEdgeCreditAttemptV1>())
                .and_then(|size| n.checked_add(size))
        })
        .and_then(|n| {
            shape
                .rows
                .checked_mul(std::mem::size_of::<CohortTerminalCreditAttemptV1>())
                .and_then(|size| n.checked_add(size))
        })
        .ok_or(CohortErrorV2::Arithmetic)?;
    prepay(out, meter, work, checked_units(ALLOCATION_WORK, bytes, 1)?)?;
    out.locals = Vec::with_capacity(shape.ages + shape.groups);
    out.edges = Vec::with_capacity(shape.edges);
    out.terminals = Vec::with_capacity(shape.rows);
    out.done_fees = Vec::with_capacity(shape.groups);
    out.age_incoming = vec![ZERO; shape.ages];
    *retained = retained
        .checked_add(shape.ages as u64)
        .ok_or(CohortErrorV2::Arithmetic)?;
    out.age_incoming[0] = ONE;
    out.done_incoming = vec![ZERO; shape.groups];
    *retained = retained
        .checked_add(shape.groups as u64)
        .ok_or(CohortErrorV2::Arithmetic)?;
    out.post_mean = vec![None; shape.groups];
    *retained = retained
        .checked_add(shape.groups as u64)
        .ok_or(CohortErrorV2::Arithmetic)?;
    for (program, plan) in primal.programs().iter().enumerate() {
        out.done_fees.push(CohortDoneFeeCreditV1 {
            program,
            fee: plan.key().paid_fee(),
            count: primal.done_attempts()[program].count(),
            accumulated: 0,
            credit: ZERO,
        });
        retained_one(retained)?;
    }
    checkpoint(meter, *work)
}
