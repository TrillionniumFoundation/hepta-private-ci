# Reuse a validated immutable router group

`CellCircuitRouterGroupV1::new(policies)` consumes 1–32 route policies. It checks
complete router equality once and stores the policies in a private owned boxed
slice. `evaluate(&batch)` performs one new native router evaluation and creates
every original policy decision in input order. `policy_count()` reports the
number of policies. `evaluate_selected(index, &decision, &batch)` checks the
index and delegates to that policy's existing selected-child binding checks.

There is no mutable accessor, caller-supplied output interface, deserialization
constructor or default empty group. All group methods take `&self`; the heads
and their shared parameter arrays are immutable. Retaining or changing a
caller-owned clone therefore cannot invalidate the group's equality proof.
Policy changes require a new group. The group can be reused concurrently.

The one-shot `CellCircuitRoutePolicyV1::evaluate_routes_shared_router` remains
available and retains its validation on each invocation. Both APIs share the
same private numerical helper and original decision builder. The group does
not cache outputs or weaken native batch validation. Request, feature, input,
roster, schema, policy, candidate, margin and selected-edge bindings retain
their previous behavior, including strict-margin and native abstention.

The host still must durably record decisions before selected-child execution
and independently authorize effects, currentness and topology adoption.
Construction creates a numerical invariant, not an authority grant.

This removes repeated policy-count/router-equality validation from group
evaluation. It does not remove decision construction, roster hashing, native
router execution, or selected-child work. In cloned-router workloads, Rust's
`Arc` equality can use pointer equality for parameter arrays, so the removed
work can be small. Performance must include construction and complete process
costs; an immutable group alone does not establish a wall-time improvement.
