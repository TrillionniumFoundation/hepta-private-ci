# Missing differences, late snapshots and prior knowledge

Fix a receiver and define T_e as the total from its external
suppliers through scheduled epoch e, with T_0=0. Both formats
have the same nine unsigned 16-bit fields and the existing
32-bit epoch tag. The transport uses a known graph and one
identified session. A sender stops on width exhaustion, never
wraps. A cumulative encoding may exhaust sooner than a delta.
All stress paths here are simulated separately with no epoch
wrap, clock discontinuity, inflight change of membership or
simultaneous reuse of the same session.

## What each model has at prediction time

Write E_t for the set of epochs made visible at the end of
rounds strictly before t. The receiver sees

    sum over e in E_t of (T_e−T_(e−1))        for differences
    T_max(E_t union {0})                      for snapshots.

The first identity follows by accepting every successfully
delivered tag at most once. Its out-of-order implementation
keeps a set of received tags. The second follows by retaining
only the highest visible tag and replacing, rather than adding,
its table. A highest-tag-only delta implementation would
also drop a late but necessary difference. Neither recurrence
requires or permits knowledge of future data. The tree computes
an external snapshot for each receiver by subtracting that
receiver's own cumulative send at the originating epoch. If
application is delayed, subtracting a more recent local sum
would introduce an error. The replay subtracts on delivery
and only delays application of the resulting external record.

At a given visible maximum k the delta trails the snapshot by
the sum of missing differences through k. This gap is
coordinatewise nonnegative, since observations are append-only.
Snapshots repair every earlier gap at the next successful
later delivery. Deltas do not. Consider a single new key in
the failed first epoch followed solely by empty increments.
With no retransmissions the delta receiver never learns it.
This is a state comparison. A more complete table is not
guaranteed to have lower prediction loss on a particular task.

## Transport accounting

Every requested table uses a 4-byte epoch request. A supplied
answer costs 38 bytes plus a 4-byte receipt. In the ring an
unavailable outgoing supplier 7 prevents one of eight replies.
Seven complete and one missing delivery cost 326 bytes.
In the binary tree with parent (i−1)//2, losing 7 prevents
the responses of 7, 3 and 1. All seven upward requests are
issued, four complete, and no downward broadcast is attempted.
This costs 196 bytes and all eight models miss that epoch.
The no-failure costs are 368 and 644 bytes. Failures are
known in the simulation at the barrier timeout. No retry is
assumed and no duration assigned to this timeout. Delaying
the model queue or losing its first event after receipt incurs
the complete wire cost. All traffic is application-layer byte
accounting over in-memory encodings. No credit or useful-work
settlement follows from a receipt alone.
