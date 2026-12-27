# Sharing a public answer while preserving single-buyer marginal law

A buyer has already decided to purchase, and must choose one of its
distinct public keys uniformly. Every status is fixed before sampling,
stable across a synchronous batch and identical at every Cell. The
duplicate query may be removed only if the corresponding public answer
may lawfully serve both buyers. The simulation transports no reservation
or account field. Actual flight choices could still be identifying
information. No real sharing permission is presumed.

## Pairs and independent controls

For sets A and B of sizes m,n, at any shared key the collision mass
cannot exceed min(1/m,1/n). Assign this mass to each common diagonal
entry. Distribute any remaining mass as the product of the remaining
marginals divided by their sum. At every common coordinate at least
one marginal has been exhausted so no new collision is possible.
The total collision probability is |A intersect B|/max(m,n), versus
|A intersect B|/(mn) independently. The code checks marginals and
samples exactly on the rational grid with an ideal random integer.
A matching between the two groups of Cells maximizes the sum of
pair collision gains. This objective does not account for a third
request already buying the same key.

Across independent matched pairs, treat each pair as one event per
key. Its probability of using the key is the larger of the original
two marginal probabilities at that key. Different such groups draw
independently. Thus the probability of at least one use is one minus
the product of their nonuse probabilities. The same formula with
singleton groups gives the independent deduplication control. Pair
coupling weakly reduces expected unique calls under this control,
since replacing two nonuse factors by the smaller one increases or
preserves their product. A third guaranteed purchaser can eliminate
all additional gain.

## Shared rank

Give every distinct key an independent continuous priority and let
each buyer choose its minimum. Every marginal remains uniform. For
a fixed key, its use event is the union of minimum events for requests
containing it. The intersection for any subcollection means it ranks
first in the union of those sets, with probability one divided by that
union size. Inclusion-exclusion yields exact occupancy. Drop repeated
sets and supersets first since the subset event contains theirs.
For two requests and outcomes x in A and y in B, if x=y the joint
mass is 1/|A union B|. Otherwise the minimum of the union must be
either x, possible only when x is absent from B, or y, possible only
when y is absent from A. The remaining order is uniform. Thus the
joint mass is

    ([x not in B]/n + [y not in A]/m) / |A union B|.

Distinct batches use independent randomness. Compute total score
variance by adding individual variances and twice each covariance.
For loss indicators add their pairwise covariances to the independent
expected count of unordered jointly losing pairs. This count can
exceed one. It is not a probability of any loss. Individual gross and
net means are unchanged at the original per-buyer price. Physical
call savings are a separate system resource, not also a buyer refund.

Any joint policy must use each key with probability at least the
largest individual marginal at that key. The sum bounds the expected
number of unique calls from below. It need not be attainable. For
the triangle {a,b}, {b,c}, {a,c}, the bound is 3/2 but every choice
uses at least two keys. A shared order achieves two. A gap cannot
occur with just two requests by the pair construction, or with just
two keys since any singleton mandates its key and identical two-key
sets can share one selection. This is a smallest counterexample.

## Service and communication assumptions

The replay uses a root in Cell 0 and pre-existing connections to the
other seven. Local independent deduplication uses no network messages.
Every global batch collects a request from every other Cell including
empty reports. Calls can be served once at the root. No caching across
batches, prices or panels. Each upload has a four-byte batch number
and two-byte count. The reply and terminal acknowledgement each begin
with the same four-byte number. For independent and shared-order
sampling the Cell sends unique selected keys and receives one category
byte per key. A key uses a one-byte number length, the UTF-8 number
and ten ASCII date bytes. In the pairing rule the root needs the
candidate lists before committing to an assignment. Each accepted
request sends its one-byte length and all keys, including unqueried
ones. It receives one index byte and one category byte. The implicit
list position belongs only to the originating Cell. A shared-order
schedule additionally sends a four-byte batch number and eight-byte
seed to each other Cell before the uploads. The upload echoes the
batch number. Control traffic, empty reports and acknowledgements are
all included. No link traffic is inferred from the root's local work.

The seed-based illustrative ordering is a deterministic reproduction,
not an exact proof that a fixed number of seed bits implements an ideal
random permutation. All expectation calculations assume private unbiased
draws or an ideal independent priority source. The fixed draws are
executed separately over byte encode/decode loops on one host, with no
network transport. It is not assumed that one Cell can group future
requests. Large batches are upper scenarios on tolerated waiting.
The common role map and batch barrier are prearranged. Discovery,
missed acknowledgements, compute, identity, prices, waiting and real
transport costs would have to be added before using any break-even
limit. With no permission or freshness guarantees stay local.

For each key the shared ordering weakly reduces expected use relative
to independent selection. The event that a particular buyer does not
select that key is increasing in its own key priority value and in
the negatives of all the other priority values. These variables are
independent. Increasing events on independent coordinates are positively
associated. To see this for one coordinate, two increasing functions
have nonnegative covariance by averaging the product of their
differences on two independent copies. For higher dimension first
condition on one coordinate, apply induction, then apply the
one-coordinate inequality to the two conditional means. Iterating
over products of event indicators proves joint nonuse at least as
probable as the independent product. No conclusion about net fees
or risk follows without further accounting.
