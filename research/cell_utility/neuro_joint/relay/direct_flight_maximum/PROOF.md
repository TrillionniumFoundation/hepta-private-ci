# Sharp public cost with at most one bid per authorized sender

Let L(n) be the actual price prefix length for n distinct slots.
It is zero for n=0, c for n=1, and otherwise
1+2[n≥4]+ceil(n(9+w)/8) bytes. Here c=2+w/8 and w is 16 or
32. L is increasing. In particular L(4)−L(3) can exceed c,
so assuming each extra recipient entry costs at most c is unsafe.

Fix the authorized set of size a, with r=1 if it includes the
root and zero otherwise. Let s>0 slots improve between the
two agreed public tables. All bidders must submit a strict
improvement over the **previous** table. Every submitted slot
improves publicly. Let u=a−r, h=s−r and D=L(s)−L(s−1).
The charge is zero if s=0.

## A compatible maximum

At least h remotes must have a winning price among their own bids.
Such a winner needs a reply containing s−1 prices. Other remotes
need s prices. A remote uploader adds c. A root can win without
any upload. If any improving slot falls by two or more units,
the exact maximum bytes are

    cu + h L(s−1) + (7−h) L(s).

For an absent old price use 65536 at width 16, or the previous
32-bit sentinel at width 32. To attain the upper bound, assign
one winner per slot including the root if authorized. Every
remaining remote bids one unit above the new minimum on the
slot with slack. All nonwinners upload but nobody ties. The
construction respects strict improvement even if the new minimum
is zero.

If all changed prices fall by one unit, any additional bid ties
the winning price. Each additional remote bidder now contributes
c−D bytes. It is optional. Subtract (a−s) min(c,D) from the
preceding expression. This chooses all surplus bidders for
D≤c and none for D>c. An extra root bid itself costs zero. If
the root can bid, assigning one required winner to the root
cannot reduce this maximum. It frees a remote that can still
tie or stay silent. A compatible abstract tape assigns the
desired single new decrease to each participating endpoint.
Each winning or losing decrease is below the previous public
price and hence below any price already submitted by that endpoint
on the slot. This is a maximum given public tables and identities
alone, not a feasible-demand claim for one airline inventory.

## Reservation before any proposal

There are q slots with old effective price at least one. Use
s=0 through min(q,a). For every positive s, if any old slot has
price at least two, choose it among the s and set its new price
two units lower. Otherwise the all-unit case is necessary.
Taking the maximum of these finitely many attainable expressions
gives the exact previous-table reserve. Choose the longest prefix
of the same cyclic order whose reserve fits, including zero.
No current change, private buyer or predicted collision is used.
Only after all replies have installed the same table may a peer
release a difference. Failure stops the shared service.

## Two independent changes

* The fixed-size prefix reserves the old 7ca. The larger prefix
  option reserves the exact public maximum.
* The older settlement charges c(6s+a) when s>0. With the larger
  prefix it can exceed the exact amount reserved. Charge the
  smaller of these two valid upper bounds so that an overestimate
  cannot overdraw the budget. The exact settlement option instead
  charges the compatible post-update maximum above.

The four combinations preserve the 336-byte publisher guarantee
and the separate [511-byte bound](../direct_flight_meter/PROOF.md).
The clipped settlement is a real change, made explicit to keep
the reservation-only comparison feasible. Actual bytes, nominal
debits, clip counts, balances, grant consumption and simulated net
are checked independently. No private proposal counts are used to
release shared funds.
