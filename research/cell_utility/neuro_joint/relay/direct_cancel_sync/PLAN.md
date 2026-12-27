# Would sharing paid count increments justify an active circuit?

Use direct_cancel_memory with the identical carrier clock, both orders
and both positive purchase rates. No additional labels. Give each
receiver its next request per round, skipping empty streams. Predict
before purchase. Keep local training and online status memory, update
local counts immediately after the request. A data exchange at the
end of every 1st, 8th or 32nd round may affect only later rounds.
Retain the last scheduled exchange even when the panel ends there.
Exhausted nodes keep participating with zero increments. Use an
existing synchronized round clock, reliable links and no withdrawals.
The present study is a causal schedule replay with in-memory encoding,
not a latency test or real cross-user synchronization.

For the fixed ring send the new count table to the successor. For
the fixed dense tree use a sum followed by broadcast, subtracting
each receiver's own contribution before applying it. Preserve all
nine period-category entries per sender and use the prior packet
sizes, requests, tags and receipts for every exchange. Do not route
or propagate individual status keys. Only locally purchased,
locally novel direct observations enter the outbound increment.
Training tables and received increments are never relayed as new
observations. Keep a separate no-sync arm on each topology plus
an equal-length count-only control that strips categories and
rescales the receiver's original per-period proportions by the same
number of remote observations. Account for the full static start,
round traffic and at least one control path with no communication
after the start. Include a diagnostic for cross-receiver duplication
against other training and purchased keys. Never use that diagnostic
to determine the actual synchronization schedule.

Report exact paired Brier improvements and added fees relative to
the no-sync arm and the same-length control as well as read costs,
individual cells, both disjoint-number directions, the full panel,
both orders and spacing tradeoffs. The comparison has no rollout
selection and no assumption that prior users' public status data can
be shared in deployment. Freeze all scheduled predictions and bills
before independent scoring. This is a repeatedly tested public archive.
