//! Shared-cost aggregation follows ORIGINAL source row order, not group sorting.

use super::*;

pub(super) fn run(
    source: &CohortFrozenSourceV2,
    primal: &CohortValuationProgressV2,
    out: &mut CohortCoordinateCreditProgressV1,
    retained: &mut u64,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
) -> Result<(), CohortErrorV2> {
    for original in primal.terminals() {
        let row = original.row();
        let program = original.program();
        let evidence = source
            .records()
            .get(row)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?
            .evidence();
        let mean_credit = out
            .post_mean
            .get(program)
            .copied()
            .flatten()
            .ok_or(CohortErrorV2::CoordinateCreditIncomplete)?;
        let count = primal
            .done_attempts()
            .get(program)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?
            .count();
        let net = original
            .net()
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        check_room(*retained, 1)?;
        prepay(out, meter, work, TERMINAL_WORK)?;
        let index = out.terminals.len();
        out.terminals.push(CohortTerminalCreditAttemptV1 {
            row,
            program,
            evidence,
            gross: original.gross(),
            cost: original.cumulative_cost(),
            net,
            count,
            mean_credit,
            gross_credit: None,
            cost_credit: None,
            fee_sum_after: None,
            initial_sum_after: None,
            complete: false,
        });
        retained_one(retained)?;
        out.terminal_scale_calls = out
            .terminal_scale_calls
            .checked_add(1)
            .ok_or(CohortErrorV2::Arithmetic)?;
        let gross_credit = numeric(bounds::probability(mean_credit, 1, count))?;
        out.terminals[index].gross_credit = Some(gross_credit);
        let cost_credit = negate(gross_credit)?;
        out.terminals[index].cost_credit = Some(cost_credit);
        let before = out
            .done_fees
            .get(program)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?
            .credit;
        let fee_after = numeric(bounds::add(before, cost_credit))?;
        out.terminals[index].fee_sum_after = Some(fee_after);
        let group = out
            .done_fees
            .get_mut(program)
            .ok_or(CohortErrorV2::CoordinateCreditBinding)?;
        group.credit = fee_after;
        group.accumulated = group
            .accumulated
            .checked_add(1)
            .ok_or(CohortErrorV2::Arithmetic)?;
        if group.accumulated > group.count {
            return Err(CohortErrorV2::CoordinateCreditBinding);
        }
        let initial_after = numeric(bounds::add(out.initial_credit, cost_credit))?;
        out.terminals[index].initial_sum_after = Some(initial_after);
        out.initial_credit = initial_after;
        checkpoint(meter, *work)?;
        out.terminals[index].complete = true;
    }
    Ok(())
}
