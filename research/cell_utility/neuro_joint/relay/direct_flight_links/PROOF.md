# Conditional routing evidence

A notification edge has a registered owner s and a recipient i.
The owner may be the root. Recipients exclude both root and owner.
For slot k the old one-seed rule guarantees at most one owner per day.
A question counts exactly once on (s,i) when the unicast is installed.
An answer is present if the recipient transmits an admissible price for
that same k in a strictly later barrier. Record the first response only.
Further improvements still have the same effect and costs as before.
There are ten possible issuing barriers per day, but a question on the
tenth has only one remaining opportunity to be answered.

At the end of a day, add the two counts to persistent integer counters.
Before this close the deployed priority for every edge is frozen at its
old ratio (1 + answered) / (2 + sent). No response before closure changes
another ranking on that date. Thus the order is a deterministic function
of the previous dates' installed messages, this date's ordinal and the
present owner. A reply on an absent edge cannot enter either count.
Inductively the scheme needs no access to counterfactual outcomes,
private partner catalogs, an external trainer or a networked score
broadcast. The trusted root does all selection and retains the counters,
so this measures a logical directed graph over an existing star. It does
not demonstrate decentralized graph consensus.

There are 49 possible logical edges. The seven nonroot recipients can
each be paired with seven other endpoints. A fixed K with K≤4 activates
at most 8K distinct edges under the fixed ring, but a rotating or learned
graph can eventually cover the whole set. At most 384 questions per date
can hit one ordered pair, so a 12-date total fits 13 unsigned bits.
The two permanent counter arrays therefore fit in 196 bytes using 16-bit
entries. Live per-date routing tables and prices are additional.

Given Q unresolved registered seeds, a restricted selector sends KQ
copies. That is an exact per-seed exposure agreement. It is not a
promise of equal global traffic. A successful response today can make
a later submission unnecessary. For any two deployed paths r and s
their difference after extra write cost h is exactly

    1000 (sales_r − sales_s) − (bytes_r − bytes_s) − h (writes_r − writes_s).

No term pays for an unselected response. A graph with more unique
answered edges may still serve fewer purchases or send more records.
For example, a previously responsive endpoint may always answer a
morning question before the first eligible buyer, but its quote may
never beat that buyer's actual price. The response statistic cannot
identify the number of additional buyers that a different endpoint
would serve. With no free disclosure, an unasked endpoint could hold
zero useful records or a perfect complement. Those two states induce
identical selected histories. This test therefore retains whole-path
controls and draws no optimality inference from observed response rates.
