# One actual Encoder batch for a bounded head group

This is a separate `cell-action-head-shared-forward-q24-v1` numerical profile.
The previous single-head profile, canonical binding tuple and call-count
semantics are preserved. Its feature evidence now retains the actual private
batch's immutable Arc instead of allocating another copy; there is no public
constructor for a feature batch and no authority minted from persisted values.

The constructor bounds 32 cold head artifacts, 1 MiB per artifact and 4 MiB in
total before hashing/decoding them. All borrowed specifications are checked
before copying. Every canonical head binding must agree with the actual owner
on feature ABI and generation, with every other member on feature width and
source profile/input width, and have a distinct Cell id. The group digest
commits to the exact execution order, each member's ordered action candidates,
source scope/principal/run, source frontier, projection recipe and the declared
sum-of-products budget. These are consistent host assertions, not authentication
of observations, grants, teacher labels or usefulness.

One execution enters the real owner once and passes its private batch to all
heads. The original group receipt owns that shared cost once. Each member's
receipt references the group request digest and records its own actual head
entry and `d * (a + 2)` product bound. That bound includes value and uncertainty;
an early head failure can execute fewer products. Constructor/validation work,
encoder internals and request replay overhead are not claimed to be free or to
equal this product count. Group elapsed time and member elapsed times are not
additive independent charges. No physical base-forward count is inferred from
the owner-entry count; a concrete driver can itself have a richer protocol.

Exact replay of the last valid request returns the original entire receipt.
Same-id content conflicts, invalid requests and dispatch-fenced requests do not
overwrite it. A retained `Indeterminate` permanently fences this live owner;
its exact key remains readable and a new key performs no owner call. Cold
construction does not prove a previous backend quiescent. The cache has one key,
so historical deduplication and credit attribution require the host ledger.

The existing head evaluator requires head generation equal to feature batch
generation. This stage preserves that condition; it does not separate feature,
parameter and physical-worker revisions or relabel an old batch. For a
deterministic compatible Encoder, separate heads can have equivalent outputs
while the group removes repeated forwards. Arbitrary stochastic or stateful
drivers need not reproduce the outputs of independent calls; the new profile
defines all group members to consume the same actual forward.

Four controls exercise a real bounded projection driver: independent ports
versus shared group and whole-output equality; group/source preflight before
work; encoder and partial-head failure costs; and indeterminate dispatch fencing.
These are numerical execution controls, not Agentd durable admission or reward
integration. They do not prove source independence, generalization, circuit
discovery, global exactly-once work or a new foundation model.

## Qualification status at source checkpoint

Native tests and final scoped fix/fmt are pending for this new stage. Earlier
320-test qualification applies only to the unchanged base. A new independent
source worktree and one scoped Neuron package run are authorized; actual test
counts, source inventories, raw logs and any failures will be retained here.
