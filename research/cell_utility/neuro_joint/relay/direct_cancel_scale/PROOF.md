# Information growth differs from count growth

Training and held accounts are disjoint. Fix an account prefix,
a training condition and an observation x, keyed by flight and
date. For a partition into N Cells let m_N(x) be the number of
Cells owning at least one allowed training occurrence. Only one
copy per Cell is counted. Splitting a Cell can leave this number
unchanged or increase it, since both new Cells retain the original
key if both saw it. The owner rule nests by taking remainders of
one digest byte at powers of two. Thus for a fixed training prefix

    1 <= m_N(x) <= m_{2N}(x) <= min(2N, occurrences of x)

for every observed x. The dense count of a category is the sum of
its m_N values. The global deduplicated count is the number of
distinct keys in that category. It cannot change with N at fixed
prefix. An added account might supply no requests, only previously
seen keys, or new keys. None of these cases requires a new Cell.

## Replication

If a period has total distinct count T and category count c,
symmetric unit pseudocounts give (c+1)/(T+3). Replaying each key
N times produces (Nc+1)/(NT+3). The change is

    (N−1)(3c−T) / ((NT+3)(T+3)).

This approaches the raw empirical frequency as N grows for T>0.
It does not add observations. Duplicating a single observation
of class one improves the Brier score on class one and worsens
it on class two. A loss reduction from duplicate counts alone
can therefore be an artifact of changed smoothing. With actual
partitioning, category-dependent multiplicity can also change
relative frequencies. The replicated arm is an offline diagnostic.

## Costs and interpretation

A fixed predecessor ring requires N complete exchanges for N>1.
The tree uses N−1 upward and N−1 downward messages. Both use the
existing encoder, echoed request stamp and acknowledgement at
46 application bytes per message, including empty tables. N=1
requires neither. At N=2 ring and dense are identical since each
receiver has only one peer. Central and replica references receive
pooled keys directly. They have no distributed tariff assigned.

Relative to local training on the same partition, total savings
g must exceed the extra bytes times the byte price plus any
additional setup or processing costs for a net benefit. The
reported net column uses only a byte price of 1/100000. It does
not assume that additional users or reads are free in practice.
Counts of earlier-prefix and previous-partition comparisons refer
to paired accounts on the same evaluation set. Repeated orders,
shared endpoints and overlapping prefixes are correlated. There
is no independence-based significance test or causal inference
about user acquisition.

Memoization keys contain the base predicate, the multiset of
periods of the case's distinct legs, and the training counts.
The unchanged forecast multiplies per-period probabilities with
one factor per such leg. Therefore memoization uses no additional
input. Predictions are committed for each logical evaluation.
Training caches and aggregate experiment replays are local
implementation aids. No new real users, new online sessions or
throughput measurements are introduced.