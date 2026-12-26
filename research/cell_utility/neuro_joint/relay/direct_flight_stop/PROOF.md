# Which signs follow from the observable price records?

The auditor holds the root's own history, all submitted prices and
truthful buyer notices. It may also have completed some of the original
suppressed-decrease requests. This certificate uses only that information.
An incomplete history may leave a conservative interval even if the sign
could in principle be deduced by a stronger argument.

## Two obstructions

Let root 0 publish price 50 for a slot. At the next boundary peer 1
may privately obtain 60 on the same slot, or may have no price.
It cannot submit 60. A buyer at peer 3 then checks a lower price
against a direct quote of 70. At an unrelated later date peer 1
publishes one different price, costing 42 bytes and earning no hit.
This second publication is present in both histories.

The ordinary records and the buyer's notice are identical. Without
the hidden 60, peer 1's net is −42 in units of .0001. With that
price it is an alternative when the root does not publish. Of the
first slot's 42 bytes it now receives half the charge, and half the
hit. Its net is 4500−21−42 = 4437. Even the sign is unidentified.
All other peers can respond identically during an audit. In this
pair only peer 1's evidence can distinguish the histories.

For a separate worst case, take only root 0 publishing 50 with no
buyer. Every peer responds with an empty suppressed list. If any
peer were skipped, that peer could instead privately have 60 later,
changing its net from 0 to −21 without affecting the other replies.
Thus any protocol that certifies every sign exactly using such
per-peer disclosures must ask all seven peers on the all-empty
instance. This holds even if requests are chosen adaptively.

## Per-slot envelopes

Each date begins with infinite prices. The upper bound on any local
price is its last observed value. The lower bound is the same on
fully disclosed endpoints. For an undisclosed peer, on missing a
submission, lower its price bound to the minimum of its previous
bound and the last public price. A hidden improvement could equal
but never undercut that public price. Before any public price there
can be no hidden improvement. A visible submission sets both bounds
to the reported value. This invariant follows by induction.

Write L and U for the lower and upper bounds on the old minimum
among S. If S contains a known current public winner, these are
equal to the old public price. For each sender let d_i be its known
decrease price, or infinity when no change is known. Let c_i be
the least possible decrease price, taking d_i if known. For a silent
undisclosed peer it is the previous public minimum if its prior
upper bound is strictly higher, and infinity otherwise. Let D be
the minimum d_i over S and C_j the minimum c_i over S excluding j.
All empty minima are infinite.

* An upload from an active remote i is necessary if d_i < L. It is
  possible only if c_i < U.
* A reply to j is necessary if D < L and either j is inactive or
  c_j > D. The public price must then improve and j cannot tie it.
* A reply to j is possible only if C_j < U and either j is inactive
  or C_j < d_j. A different active sender must improve, beating any
  known new price at j.

These are sufficient and necessary tests in the indicated directions,
not a claim of joint attainability. Sum the lower and upper counts
within each physical block. The actual length function is increasing,
including the transitions from two to three to four records. Apply it
to both limits. With full disclosures the two prices coincide and
both tests for each link are exact, including ties.

## Signed marginal bounds

For each publication compare the seven uploads and seven replies for
T and T with i added. Subtract upper from lower for a lower marginal,
and lower from upper for an upper marginal. Three refinements avoid
unnecessary uncertainty.

* If on every slot i's previous lower bound and least possible new
  offer are both at least T's old upper minimum, adding i cannot
  change that publication. The marginal is exactly zero. This includes
  a fully disclosed sender with no offers.
* Enabling i can only remove other peers' uploads at the same
  publication because it cannot raise the old public minimum.
  Hence each such upper marginal is at most zero.
* A change cannot affect any other sender's uploads if i cannot
  reduce the old threshold on any slot. In that case these
  marginals are exactly zero.

Multiply by the nonnegative exact predecessor weights and sum,
intersecting the earlier global bound in
[the evidence derivation](../direct_flight_evidence/PROOF.md).
For count intervals, retain known eligible decreases from already
queried senders and apply the previous optional-sender argument
only to remaining unexamined peers. Subtract the byte interval
from 9000 times the count interval. Required signs are strict above
or below zero, or exactly zero, before verification charges.

A stopped audit identifies signs only. It cannot pay an exact share
without additional information. All reasoning is conditional on
truthful, complete responses and the checked eligibility and price
conditions from the earlier paid replay.
