# Atomic local receipt consumption under caller exits and concurrent delivery

Build an isolated application database for the 32-byte E6 output bias. No
production policy or reward changes. Use the retained **real local service**
directories from both restart trials. Verify the service identity, frozen
owner binding, exact pending or complete request and lease, successful status
and all five result buffers. Read only, with no replay into the service.
For completed forward and inverse receipts, consume the actual stored bytes
using a conditional versioned update and one durable transition row in the
same transaction. Logical keys are caller-side and stable across duplicate
deliveries. A reversal advances the version even when the bytes repeat.

For every directory require committed prefix length zero, one or two to
match the service. Do not continue across an ambiguous dispatch, irrespective
of buffer availability. With the complete reference also interrupt the
recipient process at mutation, insert and post-commit boundaries in both
directions, then reopen. Separately race eight real local processes on
each direction, first for one shared key and then for eight different keys
competing for the same generation. Reject out-of-order requests, stale
generations even after byte restoration and key reuse with conflicting
content. Preserve all refusals as counts.

Two independent sweeps and finite transition enumeration. Report actual
admissions, terminal versions, observation counts and times separately.
No independent remote ownership, available user data, live reward,
consensus or distributed exactly-once claims. The recipient is a local
research copy with a trusted read-only service archive. This checks
consumption semantics irrespective of utility. M24 remains ineligible.
