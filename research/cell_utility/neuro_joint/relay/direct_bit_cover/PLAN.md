# Exact purchase count for an entire frozen decision stream

Use the [weighted bit certificates](../direct_needed_bits/PLAN.md)
and the existing no-refund, per-domain limit six, training priors,
fixed five delay conditions and teacher order. This is an offline
minimum against the realized sequence of returned identities.
No unselected response label may appear in the oracle. Every
purchased selected bit can be used repeatedly after its receipt,
including across tasks. It cannot be used earlier. Certify the
full sequence against all remaining unknown binary labels.

Derive nonnegative integer covering constraints for the chosen action
at every dispatch while override capacity remains. Solve the minimum
number of selected bits purchased over the entire stream. Verify the
proposed subset exactly by replaying every forced action and checking
the integer constraints. Generate a dual lower bound using integer
arithmetic plus an exact branch proof if the relaxed problem leaves
a gap. Check the proof independently of solver status. Include a
resource cap of 2048 proof nodes per replay and report an open gap
with computable lower and upper bounds if the search exceeds it.
For a second check, without keys, prove earliest receipt dominance
for any fixed number of each teacher and label type. Recompute by
enumerating type counts when the search is small. Use complete
subset enumeration for synthetic weighted inputs.

Count every receipt, including late and missing attempts separately.
Compare the certified clairvoyant disclosure count to the previous
causal oldest-first and newest-first queries, local one-dispatch
lower bounds and pivotal labels. Include a causal ambiguity-reduction
rule based on the visible interval widths, never the hidden labels.
Freeze its actual choices before using complete returned labels for
the retrospective certificate. Report all teacher actions and
sufficient decisions through aggregate counts or digests alone.

Distinguish the number of content bits required from the transport
cost of a ready signal. A hindsight proof cannot drive an online
strategy without extra information. Aggregate honestly over both
domains. A subsequent protocol experiment will measure actual
application bytes and expose timing assumptions independently.
