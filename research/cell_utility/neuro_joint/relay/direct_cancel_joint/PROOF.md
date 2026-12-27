# Exact minimum status calls at a fixed buyer law

Fix one public batch with admitted request sets A_i of sizes m_i.
A buyer must select exactly one uniform element, preserving its own
expected gain for any fixed public statuses. The common law must use
only the visible sets and no status outcomes. Minimize the expectation
of the number of distinct selections. This objective has no term for
joint risk or messaging. The report accounts for both separately.

## Exact reduction

Let D consist of the keys required by any singleton buyer. Every valid
outcome uses all of D, so pay |D| exactly once. Join buyers in a graph
only through shared keys outside D. The remaining cost is additive on
its connected components, because each key outside D occurs in only
one component. Each restriction of a feasible full law is feasible for
that component. Conversely independent component laws can be combined
and keep all marginals. Therefore optimal costs add even though one
could correlate different components. The same argument applies to
different Cells when sharing is forbidden, counting a forced key once
in each relevant Cell.

For a key x outside D let p_x be the largest 1/m_i among its buyers.
The event that x is used has probability at least p_x. Equality holds
iff every buyer's x event is contained almost surely in the event of
one buyer attaining p_x. Equal maximum events must agree up to null
sets, but different smaller events need not be nested. Summing over
keys gives a lower bound. If any shared key crossing two Cells has a
local use probability of one at a Cell, this does not remove the need
to count that key separately at other Cells when working locally.

## A finite constructive certificate

For each component try L equally likely columns with L the least
common multiple of its row sizes. Require L/m_i occurrences of each
key in row i. Process the rows in increasing size. For a shared key
the first use creates its full maximum mask. Each later occurrence
must take a subset of this mask. Different keys in one row require
disjoint masks. Once all shared masks are allocated, private and
forced keys can fill any remaining positions in that row. The first
row can be put into canonical contiguous blocks by relabeling columns.
Every successful table obeys the marginal equations and attains the
sum bound. The code independently checks both with exact probabilities.

We cap at 30,000 trial masks, 120 rows and 12 columns per component.
Inability to fill such a table is inconclusive even if the search
budget is ample, since the best law may require a different support
size or may have higher cost. A triangle of sets {a,b},{a,c},{b,c}
has lower bound 3/2, but every outcome uses two or more keys.
The equiprobable outcomes (a,a,b),(b,c,c) attain exactly two.

## Complete finite LP for small unresolved components

There is one nonnegative mass w_u per outcome u in the Cartesian
product of all A_i. Impose sum of w_u for u_i=x equal to 1/m_i.
Each row of marginal constraints implies normalization. The objective
is sum_u w_u c(u), where c counts distinct selected keys outside D.
For unrestricted rational weights d_i(x), if

    sum_i d_i(u_i) <= c(u)  for every outcome u,

then the expected cost of any feasible law is bounded below by

    sum_i sum_{x in A_i} d_i(x)/m_i.

This follows by taking expectations in the inequalities. Check a
candidate distribution and prices by exact rational arithmetic over
every outcome. Equality certifies optimality without trusting numerical
termination. SciPy supplies only candidates, rationalized with denominator
limit one million. If product size exceeds 20,000 or no certificate is
obtained, use independent draws and the sum bound. Report the resulting
interval. Runtime and storage beyond these limits are not extrapolated.

## Risk and resource value

For a component, compute the expected squared sum of individual net
gains over the joint table and subtract the square of its mean. This
replaces the sum of individual variances. For each outcome count its
losing buyers r and take the expectation of r(r−1)/2. Replace the
corresponding independent pair expectation within that component.
Pairs crossing independent components retain the product of individual
loss probabilities. A fallback component uses independent sampling.

Global scheduling uses the identical application frames as the pairing
arm of direct_cancel_match. Each remote uploads every admitted candidate
list, even for an isolated row. The root uses only Cell and message
position to identify a row, then returns a selected position and
category. The local version has no wire traffic or shared draw and can
use independent per-Cell generators. Deterministic seeds illustrate a
single execution. Exact expectation statements assume unbiased draws.
Common public answers must be stable within the batch and permitted to
be reused. No identifiers or candidate lists are published.

Write C_L and C_G for local and global expected calls. With unit work
price p, expected global bytes B, non-byte overhead H and byte price b,
strict system gain requires p(C_L−C_G)>bB+H. This is an accounting
criterion for the given protocol. It excludes monetary transfers,
strategic pricing, arrival models and any utility from private data.
The chosen transcript has fixed size conditional on the admitted sets,
so the minimum expected call law is optimal for its own resource-only
cost at nonnegative p with common overhead. A cheaper protocol making
more calls can still dominate it.
