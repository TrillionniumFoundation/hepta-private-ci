# Price frontier for matching the no-feedback route

Reuse the frozen direct_poll_curve actions with no additional selection.
Use the same first-five no-feedback and static fallback controls from
direct_five_slots. Both controls need only 286 wire bytes and zero
poll rounds. Pool the same two domains at the same real delay from 0
to 3,600 seconds. Check original path, success, switch and archival
cost ranges against the previous study.

Score one success minus 0.1 per switch from the domain's incumbent.
Subtract the incremental charges of the on-demand protocol over the
matched control, keeping a separate per-byte, per-decision-round and
per-archive-cost-unit price. Include a charged-key sensitivity at
32 extra bytes for each of 55 task keys in the keyed policy. Do not
assign measured exchange rates to these artificial units.

For every feasible path the profit inequality is linear in prices.
Retain the nondominated inequalities for nonnegative costs, including
negative increments in archival model costs. For zero archive charge,
calculate the exact upper envelope of profitable byte prices as a
function of nonnegative round price. Identify independently the largest
admissible round price. Report interval lengths for zero prices,
half and full break-even prices on each axis and half the single-axis
limits together. Check every point against the original inequalities.
Distinguish existence with hindsight, uniformly positive gain across
unknown delays, and conditional benefit in a realized trace.
If no price works, record that failure. This concerns calls in archived
simulations, with no change in authorization or actual payment.
