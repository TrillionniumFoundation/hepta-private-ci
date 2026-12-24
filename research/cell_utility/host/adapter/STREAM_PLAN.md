# Narrow live observation of a host-approved SDK run

Retain the [pinned adapter contract](PROTOCOL.md), explicit grant per
purpose, agent identity, local-only output and host-confirmed success.
Support a single host-approved user input, zero or more complete function
rounds (including up to 16 calls per round), then one assistant reply.
Try grouping accepted run items incrementally: consecutive function calls
end at their first result, no next call before all current results arrive.
Maintain no references to input events or their content, parameters or
outputs. Compare compact structural commitments to both the accepted SDK
run's new items and its per-turn model output inventory at the end. Reject
disagreement, omissions, hidden item kinds, interruptions, cancelled runs,
transfers and revoked grants. Only then allow the learning transaction.
Provisional shadow suggestions remain private to the trusted host and must
not invoke tools. Business approval never inferred from SDK completeness.

Use the existing 0.28.0 offline Runner with two functions in parallel, an
additional round, final message, and synthetic no-effect tools. Verify
results, withdrawal and early cancellation without credentials or external
inference. Also use hostile synthetic shapes with unreadable content, raw
response mismatch, changed roster, truncation, and switched agent. No global
hook, interception or implicit consent. Describe any SDK mismatch and limits.
