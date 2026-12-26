# What the socket replay can check

## Clock and visibility

The buyer tests its primary price against the local prefix of each
individual batch and the last installed table, before appending that
batch's legs. The old dataset has at most one eligible event per buyer
and day, verified against the paid full-information witness. The
request is queued until the end of the four-batch window. This means
0 to 3 **additional batch positions** of waiting, before the network
exchange. The root processes every queued request before merging any
new prices and in event order. A site's new uploads are physically
available to the root by then. The grant function receives only its
previous table and owner map, previously used rights, and the request.
New uploads do not determine any grant in the current window. A buyer
consults its local recorded outcome only on a positive decision.

This deferral preserves grants only because the old tape is fixed. No
outcome changes a later primary routing decision or the recorded paid
inputs. An interactive teacher stopping early, a mutable inventory, a
second buyer attempt in the window, demand-dependent labels or a
deadline sooner than that barrier would require a different study.

## Induction

At initialization the root unions the disjoint warm masks and sends
the same result to all participants. Assume the common support is B,
the previous public prices agree, and each party has retained just its
own observations and earlier inbound questions. If its provisional
support is V_i, its upload contains X_i = V_i XOR B. For D the bitwise
OR of all X_i, the response D AND NOT X_i reconstructs
V_i XOR (D AND NOT X_i) = B XOR D. The logical replay separately
checks the chronological primary decision against this support.

Each endpoint filters against its own earlier dates and known uploads.
A response is computed only for an earlier forwarded seed. For each
slot the root minimizes (price, supplier count, mask, reply flag) over
strictly cheaper bids, independently of link iteration. A complete bid
or reply is a candidate at its own value, hence the new price never
exceeds a participant's previous price or most recent bid. A strictly
lower correction suffices. A partial is never installed as a price.
History counts a reply at most once per directed slot, and changes
recipient ranking only when a date closes. Expired quotes are not sent
at the last barrier. A fresh table is used at the start of each date.

Only the root joins contributions. A nonroot seller can check a
matching public price and an earlier upload for that slot costing no
more, which is a necessary condition and does not certify the exact
complement. The public result and the complete owner path are checked
against a separate logical replay in the evaluator, not supplied to
the workers. A fork can inherit memory pages. The API and code paths
constrain use, without process isolation or external verification.

## Cost and completion

For each nonroot buyer or seller in a successful sale, the negotiation
is 8+3+2 bytes followed by 3+2 bytes. There is no loopback command.
Local replies and queued requests share a stream, but exact-length
responses are consumed in a dedicated phase. Ledger checks require
144 alternating data exchanges and seven two-byte terminal receipts.
A new data item confirms the previous reply on the same ordered
stream. Thus the final reply needs the explicit terminal receipt.
The application close has its own request and confirmation. Losing
the terminal echo causes the run to fail. There is no rollback or
cross-process atomic commit guarantee.

The old grant metric charges 1000 for a tool, splits 8000 among the
one or two actual sellers, and credits 10000 to the buyer, all in
hypothetical units. The incremental residual is thus
1000 times sales minus price and control bytes minus any surcharge
per additional write. Shared support and session costs are charged
separately, including opening seeds, all barriers and teardown.
This residual is relative to a fixed paid support deployment with
no auxiliary graph traffic. It is neither a cash balance nor a claim
that the whole service is profitable. Reports on measurement pipes
are not protocol inputs. Their time and serialized sizes are tracked
separately.
