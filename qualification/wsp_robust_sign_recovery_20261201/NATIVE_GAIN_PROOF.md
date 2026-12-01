# A native lower bound for a coupled policy difference

The candidate can permute the two terminal score words only. All other score
words, legal masks, tie order, transitions and costs stay fixed. Both terminal
actions are required legal. Their indices follow every nonterminal index, so
permuting their two values cannot change whether the policy continues or stops.
The verifier checks this property with the actual score words at every state.

At a changed terminal, a probability interval gives an ideal improvement lower
bound `4*lo-2` or `2-4*hi`. The recorded terminal arithmetic is admitted with the
declared `2^-50` absolute allowance. The native verifier subtracts that allowance
with downward rounding and refuses a nonpositive unresolved result. Unchanged
terminal decisions have difference exactly zero. This terminal proof is for the
specified reward contract; accepting arbitrary caller labels is not supported.

At a continuation, the same immediate cost appears in both policies and cancels.
Let each already certified child lower bound be `l[j]`, let `p[j]` be the exact
normalization of the saved nonnegative row, and let the declared TV radius be `a`.
Every admissible probability row `q` satisfies

    sum(q[j]*l[j]) >= sum(p[j]*l[j]) - a*(max(l)-min(l))
    sum(q[j]*l[j]) >= min(l).

The first inequality follows by moving at most `a` total probability mass from
the largest value to the smallest. The bound is not asserted to equal the exact
TV linear program when a probability boundary limits that transfer.

The implementation uses a downward sum of nonnegative products divided by an
upward total row mass, and subtracts an upward span penalty. It takes the maximum
of that lower bound, the minimum child bound, and zero. All these are valid lower
bounds. Replacing exact child values by smaller certified children is sound by
monotonicity of expectation and of its infimum over the uncertainty set.

Strictly increasing transition ticks provide a finite backwards induction. The
native result therefore lies below the exact robust coupled gain. The experiment
tests this inequality at every one of the 1,244,376 state/radius-pair positions,
using an independent exact Fraction mass-transfer solver with a separate rational
vertex audit. No tolerance permits a positive error.

The parser rejects nonfinite values, wrong word permutations, illegal terminal
actions, changed stopping decisions, zero-mass rows, invalid successors, cycles,
trailing bytes and excessive input/output sizes. It creates the certificate only
after all rows pass; an existing output cannot be silently overwritten. A later
file-system write failure is an incomplete artifact, never a verified result.

These are gross utility bounds within explicit sensitivity sets and a fixed
policy graph. Extra inference cost does not cancel. Market model error, a future
world distribution and the conversion of resource use to utility are separate
unresolved quantities. The native program does not authenticate checkpoint bytes
or construct posterior intervals; the experiment's pinned wrapper supplies that
provenance, and a future typed runtime integration must own those operations.
