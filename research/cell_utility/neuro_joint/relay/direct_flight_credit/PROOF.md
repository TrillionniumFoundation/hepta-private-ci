# Re-execution, subset cost and credit

For a fixed public inventory, request q and tool action a, the read-only
outcome R(q,a) is deterministic. A table computed in advance by two
calls per request can therefore substitute for the same selected call
in any policy, provided only R(q,a) is revealed after the policy makes
its choice. Replaying the policy with a different set of uploaders must
recompute its subsequent choices. Feeding the old trajectory's response
when a choice differs breaks that induction. Both approaches are
evaluated here, with the latter marked invalid. This argument does not
extend to a changing database or stochastic teacher without additional
assumptions. The simulation tests uploader usefulness, not the marginal
value of adding a new user, request stream or model.

The current table packs the three profile bits for each ordered endpoint
pair into an integer. For the bitwise difference z between two tables,
the number of changed records is the population count of

    (z OR (z >> 1) OR (z >> 2)) AND (1 + 8 + ... + 8^127).

Every endpoint's lowest bit is set exactly if at least one bit of its
profile changed. Downlink body length per peer is twice this count,
capped at 48. An active remote uplink sends a two-byte record for
every changed item of its own cumulative daily evidence. Both directions
cost five more bytes for framing and acknowledgment. For nonempty S,
every peer receives one downlink per round even when it contributes
nothing. The common per-link opening, initialization and closing cost
is 228 bytes from root to peer and 212 from peer to root. Only the
full path has an observed process ledger. For other subsets these are
computed charges under the same frame contract.

Let m_S be minimum-fare successes and b_S the bytes above common setup.
For integer fee k in {0,1,10} per 10,000 units, define

    v(S) = 10000 (m_S − m_empty) − k b_S.

For contributor i, its order-averaged marginal has numerator

    Σ_{S excluding i} |S|! (7−|S|)! [v(S ∪ {i}) − v(S)].

The denominator in success units is 10000 × 8!. Indeed, every ordering
with exactly S before i has one arbitrary ordering on either side of i.
Summing over i telescopes in each ordering, giving v(all) − v(empty).
Cross-check the numerators by independently traversing all 40,320
orders. The unweighted leave-one-out difference corresponds only to
i arriving last. A positive average does not imply nonnegative gains
for every preceding set. Similarly, the pair interaction at a given
set S is the second difference v(S+i+j) − v(S+i) − v(S+j) + v(S).
No transfer, admission decision or general causal attribution to
individual people follows from this offline accounting.
