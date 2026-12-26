# Reserve, supplement and a protocol bound

Let each ledger item be a signed integer credit or debit in the
specified order. A credit enters the balance only on collection.
Let D_t be cumulative debits minus collected credits through item
t, with D_0=0. The final unrecovered loss is L=max(0,D_end).
A deployment starting with R units can honor all of its unchanged
obligations without borrowing exactly when

    R ≥ R* = max_t D_t.

Necessity follows from the balance R−D_t at each item. For
sufficiency, add each collected credit and refuse a debit larger
than the current balance. This procedure sees one item at a time.
Induction shows it completes the trace at R* and fails at R*−1
whenever R* is positive. R*−L is the temporary part of the drawdown
above the final loss. A before-audit drawdown only runs through
the final service date, possibly excluding one collection day.

This is an ex post bound for the observed sequence. An obligation
already promised cannot be cancelled for free. A failed debit
demonstrates that an unchanged path cannot be completed. Counting
paths with R* greater than a fixed cap therefore lower bounds the
number that must be denied, altered or independently funded.
The procedure is not an admission policy with foresight about
future costs. Counting just L instead would miss even a one-hit
path with an upfront tool charge and a larger later collection.

All successful purchases are preceded by a positive tool debit.
If none succeeds, complete audit alone has positive cost. With
zero initial balance, no advance and no credit line, no unchanged
path can finish. Delaying collection only increases or preserves
each D_t at a common point in the service sequence, so the minimum
reserve is nondecreasing in ordered collection delays. The last
next-date payment is scheduled after the audit, like the final
post-audit credit. End losses do not depend on collection timing.

## A conservative prior envelope

The optional prefix for 384 records has 1971 bytes. Each of seven
receivers can get one such reply in each of 132 nonterminal
publications. In the first publication of each of twelve dates the
same upper bound applies to uploads. In each of the 120 remaining
publications, one remote peer has at most 384 local slot decreases.
Each decrease can be uploaded or can appear later in its suppressed
report, never both. Each costs at most six bytes by the prefix and
[combined disclosure bounds](../direct_flight_short/PROOF.md).
Add seven control bytes and up to twelve buyer notices of seven
bytes per peer. This gives a joint bound on price and audit traffic

    7 × (132 × 1971 + 12 × 1971 + 120 × 384 × 6 + 7 + 12 × 7)
      = 3,922,765 bytes.

Adding independently maximal upload and suppressed-report sizes
would double-count mutually exclusive changes and give 5,578,405.
For each of at most 96 rights, a remote buyer needs at most 13
grant bytes, six other remote candidates cost 13 bytes each, and
two remote outcome exchanges at most ten bytes. A root buyer can
instead ask seven remotes but needs no buyer messages. Thus 101
bytes per right is safe for all consent masks. A sufficient reserve
when paying reward r, never using any incoming credit, is

    3,922,765 + 96 × (101 + 1000 + r).

For r=8000 this gives 4,796,461 units or 479.6461 score. This is
an intentionally broad capacity bound under reliable delivery
and the existing eight-endpoint price and audit contracts. It
does not price unrelated base service, unbounded retransmission,
true money transfer, persistent storage or compute.
