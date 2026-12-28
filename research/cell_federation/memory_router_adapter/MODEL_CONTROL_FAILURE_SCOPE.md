# Finite controls: unknown completion and process counts

This supplements the implementation of the unchanged sixteen-case protocol.
It adds no numerical case, model prediction, or HIA experiment.

M13 and M14 use Event gates with ten-second waits and one forty-second total
join budget per thread group. Gates are released in finally, every started
thread receives a join attempt even if another join raises, and the original
enclosing exception and thread/join exceptions are retained. A thread that has
not been confirmed finished is recorded as unresolved. Restoring a mock is
never treated as confirmation of governed-use completion.

If any control thread remains unresolved, the final observation does not take
potentially held owner, builder or registry locks. It leaves the journal unsealed
and records unknown actual child/call remainder. The qualifier stops all later
cases. No registry reset, object issuance, retry, or quiescence claim follows.
This exceptional research-harness result would require separate recovery work;
it is not production crash recovery.

ReferenceWorker records entry before exact pair evaluation. If its first event
write fails before the try block, busy remains true and quiescent remains false.
The owner must therefore retain the unresolved dispatch and poison its state.
The final worker observation preserves that state; it must not be interpreted
as zero governed use or a completed pair evaluation.

Actual Rust process counts are separate from method-tail completeness. A PID
in an original returned child receipt or original CHILD_FINISH.json establishes
a known process even when the API journal tail is incomplete. An unmatched
method request retains an unknown completion remainder without erasing that
known process count. If process creation itself is uncertain, the known count
is retained and only the total count is null. Copied truncation/alteration
fixtures are never added to actual-call totals.

M14's injected clock affects only the builder module before dispatch. Its
synthetic internal duration is explicitly excluded from latency conclusions;
outer control/qualification clocks remain real. Event waiting in both controls
is fault coordination, never evidence of natural parallel execution or speed.
