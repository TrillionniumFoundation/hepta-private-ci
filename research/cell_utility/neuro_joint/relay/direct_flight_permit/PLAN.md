# Can one byte synchronize spending without exposing the balance?

Use only the [frozen reserve](../direct_flight_solvent/README.md)
orders, status laws, clocks, policy banks and budget patterns.
Keep one reserve for the full batch, including across placement
resets. No deposits, administrative changes, coin transfers or
price changes during the batch. Each purchase costs exactly 11
and there is no other way to spend or release credits. The root
holds the exact ledger. The recipient starts with one public
permission bit and no balance. It needs to agree on selection,
attempt, refusal and the confirmed status. It has no requirement
to independently verify the balance.

Before sending the next response, require the previous delayed
receipt to have arrived. Encode its success bit and the root's
permission for another purchase at the unchanged price. Pair
these four semantic states with 64 possible active-event residues
in one byte. Compare to publishing the exact amount in one byte
using a multiple-of-three amount grammar and eighteen residues.
The complete ordered session remains necessary. Test all current
values, status erasures, stale contexts within the promised range
and the first possible alias, clock gaps and a counterexample
with an unannounced deposit or price change.

Show that until a dispute, every action and root balance matches
the one-byte exact-credit ledger for every arrival order and
budget, with no gross credit revealed by the permission receipt
beyond its predicate. Use a direction-by-direction process model
with separate state, including missing final receipts, and verify
on every archived budget, stress path and sharp witness. Include
single-step exhaustive synthetic tests. Report trajectory counts,
charged bytes, attempts, misses and the exact preconditions.
Pricing a newly announced initial permission bit or changing
administrative state is separate. This is trusted functionality,
without proof of independent accounting or decentralized payment.
