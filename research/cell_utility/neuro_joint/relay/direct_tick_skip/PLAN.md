# Remove idle synchronization while preserving assignment deadlines

Use the same public release streams and stop-aware subscriptions as
[the bundled protocol](../direct_tick_fold/PLAN.md). Compare all
global and keyed paths, four finite lags and permanent loss. Retain
the previous baseline and its full control ledger.

Allow a worker without a current assignment to skip clock updates.
A poll advances its local clock to the designated release and
returns all earlier reports then due, encoded as a per-stream
pending-set rank with a count byte. Keeping a report until a later
poll can delay its disclosure. Test three schedules, each using the
same explicit immediate assignment packet.

* Poll every worker with unresolved subscribed requests before
  every dispatch.
* Poll those workers only if some completion of the pending set can
  change the current assignment. In that case poll all of them.
* In the ambiguous case poll one unresolved worker at a time,
  prioritize the largest unresolved weight divided by the corresponding
  total mass, and retest the bounds until the action is forced.

Use only currently known labels, issued assignments, task key when
enabled and pending subscription metadata. No future readiness or
label may inform polling. Treat every unresolved report as unknown,
even if the worker already holds the value. For a worker just
polled, pending items are absent at this release. They can again
be contenders next time. The no-refund rule and the fixed cap are
essential when skipping feedback. Drain all deferred results at
the end. Record changed visibility, digest every assignment and
check it against the frozen sequence at each delay. Distinguish
outstanding reports and clock-skipped disclosures from actual loss.

Encode assignment and poll commands using each worker's last active
clock index. Reserve explicit escapes for large ordinal jumps and
check same-tick assignment after a poll. Count all control and
application traffic in both directions, process start and exit, CPU,
and latency in both domain orders. Add an identically coded fixed
first-five arm with no subscription or polling. Test irregular jumps,
collisions, ties and the scope of any byte lower bound. Distinguish
the simulated timing fixture from actual deployment.
