# Can neighboring Cells save paid work while preserving the query law?

Use direct_cancel_dual's public one-status decisions, same forecast
and exact four prices, fixed account and opposite flight panels.
Do not couple across training panels, prices or batches. Assign each
simulated account to one of eight fixed Cells by a stable separate
hash. Order requests by another deterministic hash independent of
answers. Compare batches of 1, 32 and the entire panel, including
requests that do not buy in the batch size. These are alternative
synchrony assumptions. No real arrivals, cache lifetime, permissions
or transferable rewards are inferred.

Compare independent draw with only within-Cell deduplication, identical
draw with global deduplication, a shared random ordering with global
deduplication and disjoint coupled pairs between Cells 0..3 and 4..7.
Select pairs by maximum sum of pair collision gains, no labels.
Compute actual total after deduplication across all requests,
including other pairs. Derive exact expected distinct calls for the
three global rules, maximum two-request overlap, a general lower
bound, and a minimal example where the bound is unattainable.
Include zero-overlap and competition examples. Price marginal work
relative to already deduplicated independent calls.

Use local byte encoders and decoders to count required application
traffic for queries, grouping, responses, shared randomness where
needed and acknowledgments. No customer identifiers or simulated
keys published. Assume established dedicated channels to one of the
eight Cells and a synchronous batch barrier. Separate costs of
providing shared order from a hypothetical pre-existing order.
State which rules reveal unqueried keys. Execute read-only simulator
calls after grouping one fixed draw per batch. Report actual removals,
equal marginal means in the ideal random law, joint score variance,
simultaneous loss risk and break-even byte prices. Preserve both
charged work and communication cost. A shared draw can increase
aggregate risk despite correct marginals.

Freeze decisions before auditing complete outcomes. No real-user
joining or transmission, no write operations. A user outside the
simulated consent assumption must fall back to local processing.
This is a stable public-status snapshot, never shared account data.
