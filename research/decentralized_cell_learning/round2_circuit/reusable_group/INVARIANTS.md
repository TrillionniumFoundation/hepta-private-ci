# Reusable router group: inspected invariants

The current one-shot `evaluate_routes_shared_router` checks the policy count and
complete `CellHeadV1` equality on every request. This is actual repeated work,
but its cost must not be overstated: the research fixture clones a common
router, and its `Arc<[i64]>` weights and biases share their allocations. Rust
1.96's `ArcEqIdent` implementation uses pointer equality for equality types.
Consequently this panel generally repeats metadata and pointer comparisons,
not a scan of all 441 router parameters. Independently allocated routers are
needed only for a constructor correctness test, not as an inflated timing case.

The proposed `CellCircuitRouterGroupV1` consumes a vector of policies, checks
the existing 1..=32 bound and complete router equality once, and owns the
policies in a private boxed slice. There is no mutable accessor, raw-parts
constructor, `Default`, or deserialization implementation. `CellHeadV1` has
private immutable fields; sharing its `Arc<[i64]>` parameters provides no
interior mutability. Caller-owned policy clones therefore cannot mutate the
group's values. A policy change requires constructing a new group.

The constructor establishes nonempty equal-router policies. Every public
method preserves this invariant because it takes only `&self`. Repeated
evaluation can therefore use the same private evaluated-policy helper as the
one-shot API without repeating equality checks. It still evaluates the native
router against each new batch. It never accepts logits, caches a prior batch's
output, or skips the original per-policy decision construction. Candidate,
policy, request, input, feature, roster, selected edge, and decision bindings
remain the original ones.

Selected-child evaluation takes a checked policy index and delegates to that
immutable policy's existing `evaluate_selected`. Out-of-range indices return
`DecisionBinding`. This adds no effect, currentness, model adoption, journal,
or graph authority. The host still must durably record route decisions before
dispatch and authorize any later effect separately.

These are API and ownership invariants, not a measured speedup claim. Tests
must compare complete decisions and selected outputs, exercise repeated and
concurrent use, reject changed bindings and unequal routers, and retain the
unselected-poisoned-child control.
