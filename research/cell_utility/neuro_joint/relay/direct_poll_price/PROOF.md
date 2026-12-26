# A deterministic byte minimax rule with unknown readiness

The benchmark is the minimum cost of forcing the same winner at one
dispatch after seeing which replies a world contains. Even this oracle
must supply an interval certificate. At each unresolved teacher the
ready subset and labels are arbitrary and independent of all other
teachers. Responses are fixed for the dispatch. Teacher i charges
q_i = 2 + e_i + b_i, where e_i is the command escape and b_i is the
payload for the ready count in that world. Polling the winner saves its
assignment escape, so the relevant extra price there is r_i=q_i−e_i.

Use the notation of [the fixed-availability argument](../direct_poll_rank/PROOF.md).
Scores include teacher tie priority. Let t have greatest lower endpoint
L_t. The set H has upper endpoints above U_t. The set W has upper
endpoints strictly between L_t and U_t. Any other rival is irrelevant.
If W is empty, descending U has zero regret. Otherwise query H by
descending U and stop when forced. These questions are necessary in
every incident where asked. If any H reply beats L_t, descending U
remains oracle-optimal. In that case t cannot be an unqueried winner.
For lower bounds keep all H low. They are then necessary whichever of
t or W wins. They cannot help distinguish the hard worlds.

## Two possibilities after the necessary questions

Call a rival reply low when its score is below L_t, high otherwise.
Both are attainable for each i in W. Write a_i for the greatest low
reply price, m_i for the least low price, and b'_i for the greatest high
price, each including its query. These prices need not be equal.

**Ask t first.** Then use descending U. Let x be the score in the
reply of t and r the associated net price. A positive gap is possible
only if every rival is low. Then the oracle can omit t by polling every
W rival, while the algorithm polls t and the rivals with U_i>x.
The exact worst excess is

    A = max(0, max over (x,r) of r − sum of m_i for i in W with U_i<x).

The expression is attainable by independent low replies. Moreover,
any strategy asking t before exhausting W along any all-low prefix
has worst excess at least A. Use the maximizing t reply in that
prefix. Choose future low replies at price m_i for the rivals with
U_i<x. The oracle that polls all rivals and omits t is feasible.
Each earlier query is charged equally to that oracle. Beyond these,
the strategy must still pay for t and every remaining rival with
U_i>x. There are at most the stated savings. If A is zero the
inequality follows from feasibility.

**Avoid t on every all-low path.** In this case every W rival must be
queried unless a high reply appears. Use some order, switching to
descending U at the first high. Once this happens t is mandatory,
either as winner against the high reply or as a potential challenger.
All further queries in descending U are necessary. Thus prior W
queries, including the first high one, bound the excess. Choose t at
U_t and make earlier low replies as expensive as possible to attain
that entire excess. For order i_1,...,i_k the maximum is

    B = max over j of b'_(i_j) + sum of a_(i_h) for h<j.

If all rivals are low, the rule omits t. The oracle can instead query t
at net price r and all rivals with U_i>x. The exact all-low excess is

    C = max(0, max over (x,r) of sum of a_i for U_i<x, minus r).

The choice of x and prices is independent. To see why adapting the order
cannot help, follow a deterministic rule giving each rival a fixed
maximum-price low reply. This fixes an order through W. For every j
replace only its j-th answer by a maximum-price high one and set t to
its upper endpoint. The prefix is unchanged and incurs at least the
corresponding term in B. The all-low answers realize C on choosing t
suitably. Fixed low H replies can be interleaved without affecting this
lower bound. Extra irrelevant questions cannot reduce the excess.

Sorting by decreasing b'_i−a_i minimizes B. For adjacent i,j in this
order the pair contributes max(b'_i,a_i+b'_j) after its prefix, at
most a_j+b'_i in the reversed order. The later prefix cost is unchanged.
Since C does not depend on order, the exact deterministic byte regret
is min(A,max(B,C)). This reduces to the earlier fixed-price expression
when q_i is independent of its reply and every endpoint can be attained.

## No enumeration of outcome vectors needed

For a fixed returned count c, choose as many double-weight positions as
possible. The all-zero assignment realizes the smallest attainable score
for this c, the all-one assignment the greatest. The payload cost is
fixed by c. Thus each c gives one pair of extremal scores sufficient
for low/high feasibility and the maxima defining A and C. The minimum
score realizes the largest A term at fixed c. The maximum realizes
the largest C term. The implementation scans counts and sorts W.
If total pending count is N and k is the number of workers, the direct
price arithmetic takes O(N+k log k+k n_t) operations where n_t is
the number pending at t. Coefficient evaluation and exact rational
arithmetic carry separate bit costs. In this codec each worker has
at most 152 positions.

## Oblivious randomization for the number of polls

This part counts polls, with no claim of optimal randomized byte cost.
When k=|W| is positive let M=max(k−1,(k+1)/2), p=M/(1+M).
Use descending U with probability p. Otherwise randomly permute W,
ask until the first high reply and then use descending U. Handle H first
as before. This assumes a world chosen independently of the private draw.

If all W replies are low, let c count rivals with U_i below the score of t.
Descending U uses max(1−c,0) excess polls. The other branch has excess
max(c−1,0). Their mixture costs at most max(p,(1−p)(k−1)).
If there is a high reply, descending U incurs no excess. In the random
order, the first high appears no later in expectation than the position
of one specified high rival, (k+1)/2. Thus worst expected excess is at
most p.

For a matching lower bound use a distribution over fixed worlds. With
probability p set every teacher to its lower endpoint. Otherwise set t
to its upper endpoint and leave all W low if M=k−1. When M>k−1 put
one uniformly chosen W at its upper endpoint instead. A deterministic
policy asking t before finishing W on the all-low path overpays by at
least one poll there. If it never asks t on that path it pays for all
k rivals. In the high-t world it then overpays by at least k−1 when
all W are low, or at least the mean position (k+1)/2 of the single
high teacher because t becomes necessary. Both cases give expected
excess at least p. The same inequality holds averaging deterministic
policies, so some fixed world forces expected excess at least p for
any randomized policy. An adversary that can see the random draw can
still force the deterministic worst case of one.
