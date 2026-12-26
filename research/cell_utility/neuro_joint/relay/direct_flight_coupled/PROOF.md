# Measure loss at the right scope

All profiles debit one launch and the corresponding reply costs
in [the handshake experiment](../direct_flight_duplex/PROOF.md).
A launch pays two units even if inactive. The new conditional
retry is a paper protocol, with one additional standalone byte
costing nine for the root to tell endpoint one whether to repeat.
It has a worst-case debit of thirty and a release of ten if the
first response was accepted immediately. Endpoint one must
wait for the instruction before continuing. Success never cancels
the deferred receipt. Additional assumptions are prompt failure
detection, reliable framing and reliable control traffic.

Four independent Bernoulli(p) bits suffice for two slots of two
potential replies. Each setting with k ones has probability
p^k (1−p)^(4−k). Use both bits at each slot for independent
copies. Reuse the first bit inside a single write for independent
writes. Reuse it for both writes under a common slot shock.
Reuse the deployment's first bit for every slot and every write
under a persistent shock. The process accesses only attempted
outcomes. Summing all hypothetical states marginalizes unsent
bits without giving a decision access to them.

The archive evaluator checks that each deployment can be
reduced to an empty suffix, a single double-price trigger,
or that trigger followed by a singleton. Dropped prefixes of
singleton offers never activate these policies. Reserve enough
before a new attempt, release unused debit and book realized
savings exactly once before the next eligibility decision.

## Exact signs and financial risk

Each polynomial is represented by its five unnormalized sums.
Divide by the binomial coefficients for its degree-four Bernstein
coefficients. Substituting p = z/(1+z) on the unit interval and
multiplying by (1+z)^4 gives a polynomial whose coefficient signs
in ascending powers are the same. No variation implies strict
constant sign in the interior unless identically zero. A single
variation and opposite endpoint signs imply exactly one interior
root by continuity and Descartes' rule. Midpoint subdivision
by repeated adjacent averages yields the two restricted
coefficient lists. Check endpoints separately. Stop with exact
dyadic roots or a unique-root bracket of width at most 2^-40.
Abort when a remaining interval cannot be resolved after 80
levels. Coefficient, endpoint and sign operations are rational.

For portfolio risk, a persistent shock makes each deployment
worth its all-failure or all-success payoff. Independent shocks
give a two-way convolution over net and success count. Counts
for k successes must total binomial(n,k). Conditional on k, each
deployment succeeds with probability k/n. The program verifies
the corresponding exact first moment separately for every k.
A common shock across deployments instead selects their two
extreme aggregate payoffs. Both models have the same expectation
at any p. Their strict loss probabilities can differ. These are
conditional stress scenarios for combining deployment invoices,
without assuming independent new evaluation users.

## Limits and counterexamples

For any two responses with identical marginal availability p,
write a for the probability that the first fails and the second
succeeds. Then 0 <= a <= min(p,1−p), attained by perfectly
correlated copies and maximally disjoint successes respectively.
All intermediate values follow by mixing. The second reply in a
split pair gains aX−10n over the single reply on n triggers with
total potential saving X, under a common coupling and stopping
after the trigger. This interval is also sharp for heterogeneous
couplings at fixed p because every saving is nonnegative.
Conditionally requesting a repeat instead gains aX−(19−10p)n
under that same stopping rule. Different dependence in future
windows can change continuation value.

Independent writes yield a=p(1−p) so the split reply loses at
least one unit per trigger for any single decision. That bound
does not apply to arbitrary sequences under refusal. Consider
two successive triggers with potential saving 36 each and p=1/100.
The single profile can afford both. Split can afford the second
only when the first succeeds. For r=p(2−p) the service returns
are 2(36p−11) and (1+r)(36r−21) respectively. Both lose money,
yet split loses less. A policy refusing both would dominate both.
No measured reliability, market price or communication model
selection cost is inferred.
