# Register the versioned in-memory Fleet resource owner

This is the first controlled module-registration step after the actual durable
authority-fence and exact-replay fixes. It registers four retained modules in
the existing Fleet crate:

| Module | Actual role |
| --- | --- |
| `resource` | Bounded, versioned six-axis resource quantities, compatibility checks and arithmetic. |
| `lease_model` | Exact six-axis host/grant/receipt types and bounded ledger error model. |
| `resource_lease_ledger_v2` | The original six-axis in-memory ledger using its injected owner clock, generation, expiry, capacity and history checks. |
| `durable_authority_port_v2` | Complete six-axis mutation binding and the real kernel-authority dispatch callback around the selected owner mutation. |

The existing `authority_port`, `lease_ledger`, root `FleetAuthorityPort` and
root `FleetAuthorityError` remain unchanged. The new port/error use the existing
historical `DurableFleetAuthorityPortV2` and `DurableFleetAuthorityErrorV2`
names. The versioned ledger namespace retains its original distinct types;
there is no conversion of a three-axis grant into a six-axis authorization.

The complete source chain is now `lib.rs -> durable_authority_port_v2.rs ->
with_binding_dispatch -> original AuthorityLeaseVerifier/dispatch boundary ->
resource_lease_ledger_v2::LeaseLedger::issue`. The complete grant binding is
derived before verification. The real `ledger.issue(grant)` runs inside the
original authority callback and resamples the ledger owner's clock. A returned
serializable witness remains audit evidence, never a substitute for that live
boundary.

This step makes the original eleven tests reachable: three resource mapping /
arithmetic tests, six ledger capacity/generation/expiry/rollback tests, and two
real authority-binding tests. No test bodies or assertions are changed. It adds
no Cargo dependency and does not turn on the SQLite runtime tree or alter the
default executable's owner selection.

Native `just test -p codex-hepta-fleet` is required to validate the newly reachable
code. This review records source ownership and registration only; it does not
claim that compilation or execution has passed. The separate `durable-store`
feature, original retained-launch dependencies, feature-specific native suite,
and Bazel lock verification remain the next controlled integration step.

CALLERS and its independent inventory are deliberately unchanged until the
registered implementation and native test results have been reviewed.
