# Can repeated in-memory address savings survive live streams?

Replay the same public matched-supplier task in eight local processes,
one root and seven connected peers. Preassign peer one as the only
trusted directory in all directory arms. Each participant receives
its own fixed-action tape. Use it incrementally to produce actual
support deltas, complete offers, matching replies, private candidates,
and buyer exercises with prior observations. The root must recompute
pairing, join prices and grants using the messages received. The
scheduler learns the final set only from its submissions and exact
corrections. Its identity table must not be passed to root logic.
No endpoint may consult future observations to choose a message.

Use the same local ordered channels and initial and final receipts as
the earlier eight-process benchmark. Use full window-conditioned data
frames and status bytes. All 17 placements per role and both orders
must match the in-memory billing under broadcast, immediate positive
confirmation and next-downlink confirmation. Compare all-to-one and
role-specific traffic, calls to write, grants, actual support states,
address counts, CPU, elapsed time and extra peer-one work. Separate
the old assignment from the sixteen shuffles. Keep open, terminal,
receipt and close charges.

Also test a map lost after dispatch. Consume exactly the response
frame from the reliable stream and discard it before resolution.
Bill all its bytes and writes even on fallback. Negatively acknowledge
on the next regular downlink and deliver full corrections. This is
an application fault, not physical packet loss. Inject a lost
deferred status on a positive path in a separate run. Require explicit
failure and no accepted final report. Include a synthetic stale response
and stream boundary check. Lower-layer retransmission, real user
data, remote links and atomic rollback remain out of scope.
