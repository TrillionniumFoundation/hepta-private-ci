//! Waiting rows run in age order; each original edge order is preserved.

use super::*;
use crate::riccati_common_clock::CohortTransportArithmeticV2;

pub(super) fn waiting(
    primal: &CohortValuationProgressV2,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    for row in primal.age_attempts().iter().rev() {
        let age = usize::from(row.age());
        let incoming = *out
            .age_incoming
            .get(age)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        let arithmetic = row
            .arithmetic()
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        let mean_credit = local(
            CohortCreditStageV1::Waiting { age: row.age() },
            arithmetic,
            incoming,
            out,
            retained,
            meter,
            work,
        )?;
        for (ordinal, edge) in row.edges().iter().enumerate() {
            let (target, before) = match edge.done_program() {
                Some(program) => (
                    CohortCreditStageV1::Post { program },
                    *out.done_incoming
                        .get(program)
                        .ok_or(CohortErrorV2::CoordinateCreditBinding)?,
                ),
                None => {
                    let next = row.age().checked_add(1).ok_or(CohortErrorV2::Arithmetic)?;
                    (
                        CohortCreditStageV1::Waiting { age: next },
                        *out.age_incoming
                            .get(usize::from(next))
                            .ok_or(CohortErrorV2::CoordinateCreditBinding)?,
                    )
                }
            };
            check_room(*retained, 1)?;
            prepay(out, meter, work, EDGE_WORK)?;
            let index = out.edges.len();
            out.edges.push(CohortEdgeCreditAttemptV1 {
                age: row.age(),
                edge: ordinal,
                target,
                count: edge.count(),
                total: row.sample_count(),
                clock: edge.clock(),
                cost: edge.cumulative_cost(),
                value: edge.value(),
                mean_credit,
                before,
                contribution: None,
                after: None,
                complete: false,
            });
            retained_one(retained)?;
            out.edge_scale_calls = out
                .edge_scale_calls
                .checked_add(1)
                .ok_or(CohortErrorV2::Arithmetic)?;
            let contribution = numeric(bounds::probability(
                mean_credit,
                edge.count(),
                row.sample_count(),
            ))?;
            out.edges[index].contribution = Some(contribution);
            let after = numeric(bounds::add(before, contribution))?;
            out.edges[index].after = Some(after);
            match target {
                CohortCreditStageV1::Waiting { age } => {
                    *out.age_incoming
                        .get_mut(usize::from(age))
                        .ok_or(CohortErrorV2::CoordinateCreditBinding)? = after;
                }
                CohortCreditStageV1::Post { program } => {
                    *out.done_incoming
                        .get_mut(program)
                        .ok_or(CohortErrorV2::CoordinateCreditBinding)? = after;
                }
            }
            checkpoint(meter, *work)?;
            out.edges[index].complete = true;
        }
    }
    Ok(())
}

pub(super) fn posts(
    primal: &CohortValuationProgressV2,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    for row in primal.done_attempts() {
        let program = row.program();
        let incoming = *out
            .done_incoming
            .get(program)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        let arithmetic = row
            .arithmetic()
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        let mean = local(
            CohortCreditStageV1::Post { program },
            arithmetic,
            incoming,
            out,
            retained,
            meter,
            work,
        )?;
        *out.post_mean
            .get_mut(program)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)? = Some(mean);
        checkpoint(meter, *work)?;
    }
    Ok(())
}

fn local(
    stage: CohortCreditStageV1,
    arithmetic: CohortTransportArithmeticV2,
    incoming: CohortCotangentQ32V1,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<CohortCotangentQ32V1, CohortErrorV2> {
    check_room(*retained, 1)?;
    prepay(out, meter, work, LOCAL_WORK)?;
    let index = out.locals.len();
    out.locals.push(CohortLocalCreditAttemptV1 {
        stage,
        arithmetic,
        incoming,
        derivatives: None,
        mean: None,
        log_e: None,
        complete: false,
    });
    retained_one(retained)?;
    out.derivative_calls = out
        .derivative_calls
        .checked_add(1)
        .ok_or(CohortErrorV2::Arithmetic)?;
    let (a, b) = numeric(bounds::derivatives(
        arithmetic.mean_interval,
        arithmetic.exp_lower_q48,
        arithmetic.exp_upper_q48,
    ))?;
    out.locals[index].derivatives = Some((a, b));
    let mean = numeric(bounds::product(incoming, a))?;
    out.locals[index].mean = Some(mean);
    let log_e = numeric(bounds::product(incoming, b))?;
    out.locals[index].log_e = Some(log_e);
    checkpoint(meter, *work)?;
    out.locals[index].complete = true;
    Ok(mean)
}
