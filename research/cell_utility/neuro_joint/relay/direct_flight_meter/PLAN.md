# Pool the publisher allowance without an extra broadcast

Use the 34 previous placements, with their chosen observations,
four-batch boundary, shared support, price expiry, full context
audit of registered records, one eligible buyer registration
per endpoint across all twelve dates including local notices, and
the earliest eligible seller. Reconstruct the earlier unrestricted
and 511B both-capped results unchanged. Keep .80 reward and
immediate collection with the same control fees. Use the prior
all-accepting path and 20,000 units. Report loss relative to
uncapped eligible observations. No acquisition of new labels.

In each new arm admit **only** a local price that strictly improves
the last delivered public price and whose value is representable.
A peer keeps its best eligible local value per slot through date
end, whether or not it had an opportunity to transmit. Send the
lowest slot number among improving representable options at each
authorized boundary. Simultaneous losing bids are submitted and
remain in the audit. Local prices that cannot improve the public
table are never registered. This changes the scope of possible
substitute evidence and does not claim recovery of unregistered bids.
A publisher never inspects other proposals before submitting.

Compare these authorization policies at two widths, full 32 bit
and exact unsigned 16 bit. Buyer direct prices stay at the original
width. The latter narrows *only* published price eligibility.
A rejected wide price can later become admissible after a decrease.
There is no rounding or saturation.

1. First improving registration per publisher across the whole run.
2. Static allocation of the full worst-case capacity. Share 8 or
   12 registrations equally, assigning any remainder to the first
   four endpoint numbers. Keep the reverse allocation as a sensitivity
   check. For 32 bit all three static policies coincide.
3. Synchronized counters with the next authorized set cycling
   by boundary index. Also rotate the cycle by four as a sensitivity
   check. Allocate from already held allowances. Debit only when
   the public table actually changes. Never reuse a current round's
   possible refund for another decision within that round.

The shared counter starts at 336 price bytes. Let c be six or four
bytes per price. Authorize a=min(8,floor(balance/(7c))) distinct
senders, at most one price each. If the table improves in s slots,
debit c(6s+a) if s>0 and zero otherwise. Each worker recomputes
the debit from its delivered changes including any locally sent
winning price. Check all eight balances agree. For all protocols
verify exact bytes, proposal scope, prior-slot causality,
registered disclosure and eventual incremental results. The other
175 bytes still cover audit and buyer exchanges. Retain the 511
hold. Seller invitations and outcomes, tool checks, base traffic and
transport overhead remain separate.

Report acceptance conditions and sharp worst-case examples,
overwide and suppressed prices, participation and requests kept,
lost or recovered, tied and replacement submissions, deployment
net and relative fees, directionality, nominal reservation,
debit slack, unused capacity and opportunities lost at time of
exhaustion. Check stale balances, failed publication, a simultaneous
burst, a tie, four-byte and six-byte encoding boundaries, date expiry
and the price exactly beyond the narrower domain. Keep the old
assignment separately. No claim about response delay or real credit.
