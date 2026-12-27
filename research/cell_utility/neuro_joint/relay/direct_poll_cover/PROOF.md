# Lower bounds on observations and payments

Consider an approval rule which must approve the fully shared class
with probability one after at most N iid campaigns. This restriction
matters. It excludes a rule that refuses every purchase. In each
campaign the receiving delay index is uniform over five states.
A nonzero effective permutation class moves the single rare symbol
to one other state. Exactly two of five destination states therefore
carry a different source symbol than in the fully shared class.
Conditional on a destination index and the emitted byte, every other
available local observation is fixed by the receiving trace and the
probe's own actions. Even the bill and the full destination delay
index cannot distinguish two classes giving the same byte at that
index. Nothing else about the source can be observed in this test.

Take an adverse law with mass t=144/151 on the shared class and
remaining mass on any one other effective class. In one draw the
probability that the symbol matches the fully shared one is
B = 1 - (1-t) * 2/5 = 741/755. With probability B^N all N draws
match. Every destination sequence on this event is possible under
the fully shared class. Run both with the same random coins. Induction
makes even adaptive probe choices and responses identical. Perfect
acceptance on the fully shared class forces approval on this event,
up to null randomization sets. Thus B^N is a universal lower bound
on worst false approval under the stated restrictions. Observing
every mismatch attains it. A single draw can be reused across records
in a dependent process, in which case this product need not hold.

## Earliest certification

At a common prefix, all consistent worlds have the same next operation.
If terminating, the controller either observes no extra information or
observes the final bill. In each case group these worlds according to
what a terminal observation would reveal. When each group agrees on
the required match bit, stopping is sufficient. Otherwise two possible
worlds of opposite truth have identical available logs and final
observation. Stopping cannot classify them both, so every universally
resolving rule must continue. This argument applies at each observation
node, preserving the constraint that the paid proposal and order are
fixed. If a forced leaf still conflicts, its witness demonstrates
infeasibility. Stopping after committing the proposed assignment has
the same bill as retiring before it, and we consistently retire before
it. This minimizes gross charges without optimizing task payoff.

Continuing never reduces the charged bytes and rounds in these
profiles. An additional subscription increases or preserves eventual
drain length. For finite delay and n positive outstanding items, the
full drain charge in bytes is 2+ceil(n/8). Returning k items first
costs at least 2+ceil(k/8) since each item has one bit and its subset
also needs encoding. If k<n, add the remaining
2+ceil((n-k)/8). The combined amount cannot be smaller than the
original drain. A lost session drain has no items returned and the
extra poll still costs two. A poll adds a round. The one source byte
is charged even on early retirement. Enumerate sizes through 68 and
check every trace directly. Hence the earliest resolving controller
minimizes charge pointwise among controllers resolving every compatible
draw. This proof does not optimize over different proposals, altered
source messages or controllers willing to miss some discrepancies.

## Ending a campaign sequence early

If a paid campaign passes with probability u and its unconditional
expected charge is c, independent repeated campaigns until the first
mismatch or N calls have expected cost c times
1+u+...+u^(N-1). Reaching campaign k depends only on earlier draws,
so correlation between cost and acceptance within a campaign does
not invalidate this expression. Fixed sampling costs Nc. Both need
the same full upfront worst-case allowance when shared draws may
persist. We separately report realized worst paired task differences
against the matched local strategy. No later revenue funds acquisition.
