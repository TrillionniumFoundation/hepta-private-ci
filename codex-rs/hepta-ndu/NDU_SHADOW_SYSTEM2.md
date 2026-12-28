# NDU shadow System2 controller

`shadow_system2.rs` provides the first owner-local System2 boundary for a
shared Encoder group. It is deliberately a pure fixture controller: it does
not execute a model, mutate runtime state, grant authority, or claim that a
learned critic has emerged.

A caller supplies one `NduShadowRequestV1` containing the input, stem,
Encoder, group-adapter, critic, trajectory, and policy digests. The immutable
`NduShadowPolicyV1` bounds the maximum depth and per-step budget, then applies a
small deterministic rule:

- uncertainty or risk at/above a trigger requests at most one more depth step;
- the step is refused when the depth ceiling or remaining resource budget is
  exhausted;
- if projected risk or uncertainty remains at or above an abstain threshold,
  the suggestion is `Abstain` and retains the original depth and budget;
- an available, triggered step below those thresholds produces `Deepen`;
  otherwise the result is `Hold`;
- every result carries `request_digest`, `policy_digest`, `receipt_digest`, and
  `AuthorityPosture::DENY_ALL`.

Identifiers are bounded ASCII identifiers. Policies admit at most 64 depth
steps and requests at most 10,000,000 budget microseconds; step cost must be
positive. The controller rejects zero generation or input/binding digests,
policy digest mismatch, negative risk/uncertainty, and depth beyond policy.
These are deterministic input checks, not caller authentication.

The receipt is diagnostic input for a later Group NDU policy gate. A future learned
critic can replace the fixture fields offline, but promotion should preserve
the same bounded request/receipt shape and replay checks. The controller keeps
System2 depth, resource use, abstention, and provenance visible at the group
boundary while leaving production runtime execution unchanged.
