# Partial delivery, sparse schedules and stalled workers

Keep the pinned eight-stream fixture, eight-task sync, 12 graphs, loss and
feedback order of [the runtime experiment](../runtime/PLAN.md). No new holdout.
Use eight actual child processes per arm, private binary pipes and a trusted
scheduler. Precompute the entire fanout before opening any stream.

* Replay clean full delivery and the original whole-block fallback with the
  same rotating outages, delayed and expired packets and two blackouts.
* On that exact fault calendar replace only each missing expert by the
  receiver's **current** own distribution at every task. Keep valid packets.
  Score all eight slots, including replacements. Compare to full outage at
  every boundary after the shared uniform start, and to no communication or
  peer prior at all.
* Restrict fanout before exchange to two remote offsets per receiver. For
  boundary b starting at 1 these are 1 + ((2(b−1) + h + phase) mod 7) with
  h in {0,1}, added to the receiver modulo 8. Nonselected slots use current
  self. Run clean and on the same fault calendar. Primary phase 0, plus all
  six shifts for sensitivity, no retrospective choice. Count uploads, actual
  relay frames and total bytes including the evaluator. Never credit omitted
  relay traffic as reduced native scoring or training work.

Check every forecast, task metric, final distribution and active set to 1e−12
against independent replay. Verify the exp-concavity regret bound against a
fixed peer on that receiver's own delivery calendar, and the two-layer bound
against its best fixed local graph. Primary evidence for per-edge fallback
requires lower Brier than whole-block fallback for each source, strictly
negative paired 95% intervals from 4,000 whole-task resamples and no accuracy
drop. Report the same check for phase 0 versus full fanout under the respective
calendar. No claim of independent tasks, privacy or remote transport.

Also force one child to acknowledge and stall before its second prediction
on synthetic data. Give the missing receipt one second after acknowledgement
and allow three seconds for group teardown. Require zero second-task labels
released, eight reaped children, no committed partial result and exact replay
in a fresh group. These are local deadline tests assuming a responsive host.
