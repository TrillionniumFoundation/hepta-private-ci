# Minimum retrospective polls and exact frame budget on frozen dispatch paths

Use the same protocol, teacher timing, global and keyed proposals,
five lag conditions and no-refund cap as the
[skipped-clock experiment](../direct_tick_skip/PLAN.md). The protocol
requires one explicit assignment per release, polling a teacher
reveals all its currently due reports, missed answers are preserved
until the next poll, and a drain is required for nonempty pending
queues. Price every ordinal escape, poll, count, colex payload,
assignment, drain, startup and terminal control exactly. The task
key remains a separate cost.

Given the frozen selected request stream, a hindsight scheduler can
choose the best workers to poll. At decision time it still needs
the same interval proof of an unchanged action against all pending
outcomes and unknown arrivals. It may use hindsight to place polls
but cannot introduce an arbitrary action or an extra label-free
signal as a replacement certificate. Compute two lower benchmarks,
the minimum number of explicit predecision polls and the minimum
total protocol bytes for that path. Retain tradeoffs and compare
with the three feasible schedules of the earlier experiment.

Build exact temporal dynamic programming over each worker's latest
physical tick and returned prefix count in completion order.
Just-polled missing reports remain absent only for the current
release. Remove impossible transitions and merge only states with
identical future costs and information. Check the best schedules
by a separate literal replay of the frame encoder and decoder.
Verify exactness by enumerating all admissible polling subsets on
small synthetic examples. Give a finite resource ceiling of 100,000
retained states per decision. If an instance crosses it return
an explicit open range, never an unverified optimum. Bind the
computed paths to the frozen clock results. Distinguish offline
minimums, shared-clock assumptions, causal procedures and live
transaction costs. No additional data or model service is used.
