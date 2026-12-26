# Does the one-byte permit survive the eight-process stream?

Reuse the [seven-link live replay](../direct_flight_desk_live/README.md).
Keep the complete matched offers, old placement and sixteen shuffles
in each role. Each independent launch has a new credit allocation.
Use the agreed double-then-continue rule and a new setup on every
launch. Do not transfer an unobserved balance across placements.
Endpoint one must learn the initial authorization through an
actual control message with an explicit echo. Separate setup
charges from the reserve earmarked for service.

Compare these modes under forward and reversed stream handling.

* Full broadcast with no added control.
* A one-byte permit and a one-byte amount receipt at initial
  service reserve 11. Both go on the next downlink. The amount
  setup transmits a two-byte balance with a two-byte echo,
  the permit setup one bit in one byte and a one-byte echo.
* Insufficient service credit of 10 with the same permit setup.
* Service credit of 30 with every first response deliberately
  discarded after reading, then reliable negative acknowledgment
  and broadcast fallback.
* The same service credit and same initial response drop with one
  paid recovery. Before acting, hold the two-byte address reply,
  its write, one-byte receipt, one-byte retry signal and its write,
  and a second two-byte reply and write. Total prepayment is 30.
  Both processes know whether this protocol is active. Trigger
  at most one exact resend. Compute the next permit against the
  same 30-unit cost. This stress profile always drops the first
  response and always delivers its retry. Never borrow an
  anticipated saving to issue the retry.

All deployment paths use eight processes and precreated local
socket pairs. Derive actual gross savings from the observed
correction lengths after reception. Recompute the credit ledger
against the archived rows for each mode. Check all grants, activity
and support finalization, prices, actual directed messages, reply
and retry status fields, IPC reporting and per-side resource times.
Test explicit missing confirmation on a nonempty exchange and an
interrupted retry request. Require rejection without a completed
record. Preserve a terminal barrier example even when the public
corpus has no activation there. Account actual wire bytes and
application writes separately from the network's unknown packet
and retransmission behavior. No production or payment inference.
