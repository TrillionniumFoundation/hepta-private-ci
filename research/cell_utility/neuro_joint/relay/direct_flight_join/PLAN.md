# Coalesce disclosure with the last exchange

On the [prior IPC workload](../direct_flight_ipc/PLAN.md), keep
the same eight processes, customer bids, registry scopes, fees,
grants, control frames and checks. Use the support-only control
and all five other protocols, the same 34 placements and the
same two traversal orders. Compare each increment-enabled protocol
against a separate same-run unmerged implementation. Use no new
labels. No change to control payload bytes or settlement amounts.

Append the two-byte disclosure inquiry to the last support reply.
The peer reads both and sends the final support receipt and its
combined disclosure in one write. The root reads each receipt,
decodes the disclosure, and sends its two-byte acknowledgment
together with the existing close frame. A peer may acknowledge
close only after checking both. Keep full event and support numbering,
including the largest event near end-of-service. Check completed
streams for the same totals in each direction, removing exactly
three writes per disclosure link. Do not count application calls
as network packets or propose changes to the protected 511 bytes.
Repeat equal incremental per-message pricing at 0, 8, 32 bytes and
compute break-even thresholds.

Measure cold and phase timings. Report the observation order and
latency at which the peer can know its disclosure was acknowledged,
and at which the root sees the close acknowledgment. Do not equate
an attempted write with reception. On synthetic sockets test
truncation after the last support reply, after its receipt, during
an audit body, after an audit acknowledgment and before completion
of the close handshake. Check short reads, duplicate or malformed
receipts and restart from a fresh ordered session. A partial run
cannot create an extra confirmed sale or a deployable receipt.
Failures do not erase costs already incurred. Fresh local replay
is a diagnostic, never a second sale or a recovery mechanism.
