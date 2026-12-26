# One switch with the deployment positions hidden

## Service and counterfactual

Each of n independent deployments opens at a two-unit cost. The m
mandatory double attempts cost 11 apiece and succeed with probability
one half each under every law. Exactly k of these have a follow-up
candidate. Only a successful first response on one of the k exposes a
decision. The legal choice is to stop or pay 11 before seeing a second
answer. Starting service allocation 30 covers the two attempts even
with no credit for success. Cold loading and any extra communication
are separate expenses. No billing service or user data is involved.

Within deployment i the binary law is either independent (0) or
persistent (1). With an open decision the paid answer succeeds with
probability 1/2 or 1 respectively. The law is selected over the n
deployment indices with at most one change, before the independent
uniform order draw. Thus there are 2n distinct laws. The comparator
knows this law but no actual responses. All potential paid singleton
savings y are in [12,15], so it declines at 0 and buys at 1.
Regret at an open opportunity is 11−y/2 for buying at 0, y−11 for
declining at 1 and zero otherwise.

Let x be the total gross potential of all doubles and Y the total for
all k follow-ups. Expected common net is x/2−11m−2n. At a law with h
persistent deployments the comparator adds h(Y−11k)/(2n). These
expectations do not require double and follow-up savings to be
independent. Trial policy decisions do not use money amounts, even
after the purchase. No history reveals the order of the k amounts.
Conditionally on opportunity positions and every outcome bit, the k
amounts remain exchangeable, so use their mean Y/k at each candidate
by linearity. For k=0 there is no decision. This sufficiency would fail
with price-aware histories or amount-dependent outcome probabilities.

## Removing unknown order exactly

Use p=k for the hidden policy. Its only updates occur on an eligible
opportunity. Use p=m for the paid-count policy. Here an earlier paid
double without any eligible opportunity contributes a fourth history
symbol, regardless of whether it succeeded. In particular this extra
symbol never uses a future response. Both endpoints must know whether
the opportunity was exposed by the end of a deployment. If this is
private, the paid comparison needs extra signaling. There is no input
for the index among all n deployments.

Under a uniform order, p positions are a uniform subset of n. For a law
switching after t deployments, the probability of j pre-switch positions
is C(t,j) C(n−t,p−j)/C(n,p). All p positions keep relative order. Among
them the k candidates form a uniform subset independent of these
positions. Any *specific* mask with s open opportunities has probability
C(p−s,k−s)/(C(p,k) 2^k) by counting compatible subsets and the k gate
coins. In hidden mode the other p−s positions are invisible and have no
effect on the state. All k were latent positions for analysis only.

The tree stores both possible local expected losses in every observed
history, summed over masks and latent paid outcomes compatible with
that history. A decline has one successor. Buying has two with weights
(1−z)/2 and (1+z)/2 for failure and success at projected law bit z.
The paid mode also adds its no-opportunity subtree, independent of
the purchase. Its action at that history applies only if an opportunity
is present. Children of distinct actions at an opportunity are disjoint
because the history records even the act of declining. Summing the
cost of the best continuation on each child and minimizing over the
two actions therefore gives a best response to any distribution on
laws by backward induction. These losses use a common integer scale
C(p,k) 4^k max(1,k) before projection. At any open decision at most
k−1 past purchases have halved the initial 2^k weight, so the half-cost
for buying under independence remains exactly representable.

## Two certificates

Each deterministic tree induces a row r of 2n nonnegative regrets after
averaging order. A random tree at the start can implement any randomized
rule with this perfect recall by fixing its entire private random tape.
A mixture's maximum column bounds the optimum above. The cheapest
deterministic response to any law mixture bounds it below. Equality
proves optimality without relying on convergence behavior.

Start with decline. Let D be 2n C(n,p) times the integer scale above.
For generated rows form integral A=(1+r)D. Maximize the sum of
nonnegative row weights subject to A-transpose times the weights at
most one in every column. The dual minimizes the sum of nonnegative
column weights subject to A times those weights at least one in every
row. For common objective T, normalization gives policy and law
probabilities with restricted game value 1/(DT)−1. Each restricted
value and both mixtures are checked directly against all its rows.

The incremental simplex retains the slack columns, the inverse basis
scaled by a positive integer U. To add a policy, multiply that block by
the new column and subtract U for its unit objective coefficient.
For pivot entry P the pivot row stays fixed, each other scaled row R
with entry c becomes (P R−c pivot_row)/U, and the new scale is P.
The same formula updates the objective. This is ordinary exact
elimination with row normalization deferred. Every division is checked,
as are Bland tie breaks by variable order through the chosen index.
Any gap adds the new best response. The 256-offer limit returns the
interval at the last restricted solve. Independent monetary replay sums
over all candidate subsets and ternary outcomes, including the outcome
of a declined purchase without exposing it to the controller. Tests
also enumerate a small case over every complete deployment permutation
and physical coin string.

## No distribution-free profit

All observable paths with positive probability under any allowed law
also have positive probability under all-independent outcomes, including
the same private draw. Any policy purchasing with positive probability
anywhere must therefore buy with positive probability there. Each such
paid decision loses at least 7/2 in conditional expectation there. No
nontrivial policy weakly dominates always stopping on every law.
Consequently the worst full net can never exceed the common component.
This obstruction holds even if a strategy bank could be installed for
free. Lower worst regret and a positive lower bound on income are
different conditions.

## Installation accounting

A tree with b=3 or 4 and depth p has L=(b^p−1)/(b−1) internal nodes.
Child indices are b i+1 for decline, +2 for failure, +3 for success and
+4 in paid mode for no opportunity. Zero-extended bits force decline
outside the installed depth. A frame uses three bytes for p, mode and
table number, then ceil(L/8) little-endian bitmap bytes and one echoed
ordinal byte. Witness ordinal 0 is for verification only. Store the
positive-weight bank, or send one chosen tree anew each batch. A
separate pair of writes adds 16 cost units. The origin holds the exact
sampling weights locally and draws a new table independently each
batch. No synchronization of a random generator is assumed.

With B trees, an extra selector plus echo is two bytes for B>1 and zero
for a singleton. A dedicated pair costs 18 for B>1. Under prior
agreement on the installed bank it can instead share the two existing
opening fields with a spending bit. For d states, encode the ordinal and
bit in w(d)=ceil(log_256(2d)) bytes per direction. This adds 2(w(B)−1)
initially. For a changing scheduler, a conservative state includes the
ordinal and history index clipped at L. Each later switch costs
2(w(B(L+1))−1) more than ordinary opening, assuming the bank is
already installed at each scheduler. The changing cold case resends
one chosen tree to each of n schedulers and carries the index alone
at each change. This latter formula uses attached writes. Neither is
a minimal automaton claim. No independent writes are silently counted
as attached. No bank need actually be sent for a known always-decline
rule, even though its literal serialized size is retained for comparison.

For a stable target define Δ as best listed fixed rule worst regret
minus transferred policy worst regret, with independent law choice in
each batch. If extra recurring cost is e and cold cost C, strictly
positive improvement over that fixed rule begins at floor(C/(Δ−e))+1
batches when Δ>e, never otherwise. Costs use the simulated conversion
of a byte into one unit. The moving threshold includes only a single
bank installation and requires all other schedulers preloaded. Multiply
C by the number of distinct new installations when this fails. No
threshold converts a regret comparison into a claim about commercial
profit, task completion, external reliability or generalization.
