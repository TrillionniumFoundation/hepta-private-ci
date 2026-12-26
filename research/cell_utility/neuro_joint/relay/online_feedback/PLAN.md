# Observe the deployed model before revealing each block's feedback

Combine the [sparse input transport](../sparse_ingress/PLAN.md) and
the [fixed 241-coordinate update](../native_edit/PLAN.md) in eight
independently started processes. Public SGD A feedback, B-derived
parameters and eight synthetic sources stay fixed. This is an exposed,
trusted local replay. No new human traces, rewards, ledger actions or
proof of behavior by untrusted parties.

## Message order

The client sends only sparse raw feature shards first. Each remote
owns 40 of the 320 features and corresponding first-layer weights.
Each sends the original five signed Q8 coordinates to the root.
The root owns the other 40 coordinates and unchanged upper layers.
The root returns its current corrected probability per row *before*
the client sends packed outcome bits for those rows to that root.
Send the baseline probability separately in the same response for
evaluation and account for the extra eight bytes per row. The root
must reject missing, premature, stale, malformed or mismatched required
frames and not publish a pending source correction. The client waits
for a matching acceptance receipt before sending new input. No labels
go to the seven senders. The root sees all labels and projections.

Publish new versions only on a source's final receipt. Expose the
unchanged previous version throughout that source for both methods.
Within it, accumulate native mixed-precision ridge statistics or
perform same-basis Adam steps of at most 512 rows using the previous
native schedule and fixed original regularization denominator. Archive
no traces. For numerical comparison send the root's final coefficient
snapshot to the local benchmark client at source boundaries, billed
as instrumentation. Separate model setup, message headers including
empty acknowledgments, client input, intercell projections, label,
probability and diagnostic bytes. Report wall latency, including
the client round trips and source boundary updates, on the local
stream sockets. Reuse no features or label-derived cache between arms
or between complete and rebuilt runs. Bind programs and reference
digests before measurement.

## Controls and gates

Run three fresh passes for each fixed seed, alternating method order.
Each pass includes an independent seven-source replay with source 3
excluded and no feature reuse. For ridge also request direct subtraction
using the retained moments and compare that result to the clean replay.
For Adam the independent replay is the withdrawal path. Reuse only
the common immutable model setup across reset sessions. Record full,
withdrawal and setup time separately. Rebuilding a model does not
erase already returned outputs or the impact of labels on any external
system.

Compare source-by-source prequential Brier to the fixed baseline
and to same-basis Adam, dialogue weighted after averaging the three
seed losses. Show source 0 separately, then pool only sources 1 through
7, with 4,000 paired dialogue bootstrap draws. Report the proportion
of sources helped, neutral and hurt. Do not use these feedback rows
as a fresh validation set or the bootstrap as a guarantee about
future users. Require zero premature label flow, complete and rebuilt
ridge deltas within 1e-7 of locked native coefficients, matching Adam
within 1e-5, exact repeated statuses and costs, and positive mean
prequential improvement over baseline on post-first-source dialogues.
Retain failures. Native single-process quality and timing remain
separate. Do not infer throughput on an external network.
