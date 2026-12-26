# Four gains, serialized edits and no private branch draw

Every decision has exactly two possible actions. Start with the
common formula that asks if and only if the list has two prices.
Its action is the low bit of the last visible symbol in the
[previous encoding](../direct_flight_regret/PROOF.md). An edit
inverts it on one exact visible prefix. Prefixes include previous
purchased statuses and skip markers. They do not include hidden
gross gains, availability, placement identifiers or a known end
time shorter than the agreed horizon. A missing edit, including
on a new prefix, uses the default. Another fixed formula also
asks when the last purchased status was positive and forgets
that permission at the beginning of every deployment. The
latter has no table in the fixed control comparison.

## Frontier recurrence

A candidate has four weighted gain sums g and an additive edit
length c. Charge width times prefix depth if the action differs
from default, with width two bytes for a visible time and one
otherwise. Start with (0,0) at a leaf. At a decision node generate

* the decline continuation, plus this node's optional edit cost
* the inquiry continuation split by the observed status, plus
  this node's optional edit cost and weighted immediate gain.

The compatibility of each subsequent edit with prior actions
is determined by the branch. An unchosen branch need not be
serialized. At distinct observation prefixes take every sum of
one candidate from each child. The sum is exact because these
subtrees are distinguishable and incur disjoint table entries.

Within a subtree keep only vectors with no other vector that is
at least as good in all gains and no more costly, with at least
one strict improvement. Coalesce exact ties in lexicographic
table order. This is sound by induction. Replacing an inferior
subtree while retaining every other decision weakly improves
all combined scores and cannot increase total length. The same
holds for a nonnegative length-dependent transfer and a single
additional nonnegative charge on nonempty tables. Thus the root
frontier suffices for any of the objectives below. Values are
integers in units of 1/1280. A protected cap on intermediates
returns an unresolved result, never an approximate optimum.

## Prices

For c>0, a fresh install costs c+7 bytes. A dedicated pair of
writes adds sixteen. With c=0 the shared default requires no
initial transfer. A later replacement that returns to no edits
must still send an explicit empty table with seven bytes and
possible write fees. Tables carry setup sequence, length, a
dedicated profile and an echoed sequence, with no sequence
wrap in a trusted ordered session. The previous bank is retired
on uncertain setup. There is no delivery guarantee after a
failure. Each claimed cost includes the receiver reconstruction
check. Training and issue of a new common calendar are separate.

Let o_j be the known-law optimum and d_j the fixed double
filter total over S training deployments. Let C be the initial
table transfer fee. For each deterministic history rule take

    R = max_j(o_j−g_j) + r C
    G = min_j(g_j−d_j) − r C.

Minimize R or maximize G, breaking ties toward smaller transfers,
then larger sum of gains and lexicographic table order. Free,
fresh, and H batches correspond to r=0, S and 1/H respectively.
In fit S=16. Leave-one training uses S=15. Each held application
then pays its actual transfer on that order, without imputing H
future batches. Fixed reference rules are built into a prior
profile and pay no update fee. No action selector consults a
held label. Different refits have different policy tables. Report
both fresh initialization of a deployment and the realized
transmission on each table change, including explicit return to
the empty patch. The changes in held order are accounting
counterfactuals, not a chronological training experiment.
