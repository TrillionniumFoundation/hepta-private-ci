# One-way shared observations between disjoint airline task groups

Split the 17 airline evaluation task keys by parity of sorted position
into 9 and 8 keys. Run both directions separately. Use identical global
warm rates and nominal calendars but separate teacher queues, five
override allowances per group and the 220-byte, 96-round per-group
guard. There is no transfer of a remaining allowance. The two groups
together have more capacity than the earlier single stream, so compare
only against a no-edge control with the same two groups and local caps.

The designated source runs the upper-first proposal with no voluntary
retirement until its cap, guard or lifetime. It cannot see receiver
information. The receiving controller uses the same purchase and
permanent stopping tree as direct_poll_tree. Evaluate a common extra
response lag over [0,3600] using geometric length and the five original
settings with equal weights. They are hypothetical measures. The
groups contain disjoint simulated tasks, not independent users.

Compare no edge, a fixed heartbeat, poll count, poll and arrival counts,
and those counts plus the number of successful replies. All bridge
variants use one identical two-byte frame per scheduled source release,
including empty frames after stopping. A preloaded ordered stream adds
four control bytes and two serial control rounds. A frame is usable only
at a receiver release strictly later than source release plus bridge
delay, tested at 0, 1, 10 and 60 seconds. No labels or query states after
that cutoff may affect a branch. Always charge the entire source stream
even if the receiver retires early. Control costs apply in their own
budget shared by the bridge variants. Compare both a source already
operating and a dedicated source whose own reward change, extra bytes
and query rounds must also count. Preserve source and receiver program
costs separately.

Compute exact best mean receiver gains subject to identical decisions on
identical observed histories, using retrospective evaluation as an upper
bound. Derive the whole nonnegative common price range where the bridge
beats the no-edge comparator, pricing an incremental byte and a serial
round equally. Report 0, 0.00001, 0.00005 and 0.001 success-unit probes.
Explain zero value under independent lag draws and a deterministic
heartbeat with a preloaded schedule. Check nominal boundaries, equal
time exclusion, size and empty frames on synthetic examples. Separate
direct success-summary information from count metadata that may itself
depend on the source's previous success history. No physical connection
or real payment is represented.
