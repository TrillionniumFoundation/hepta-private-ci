# Native13 Fleet revocation error contract

The native run on `ca590fbf0ae608503f5a5f2bb3df60540cd5a295` passed 100/100
default Fleet tests and 141/142 durable tests, with 11 skips in each
run. The single failure was
`revocation_while_waiting_for_sql_writer_denies_every_actual_mutation`: the
mutation was refused with `Authority(Authority(RevisionMismatch))`, while the
test expected `Revoked`. The recorded durable log SHA-256 is
`967d762ff82a3ef08c1657152a5b60021a0a5cbf1ed65f445d570a92998049ea`.

The existing authority contract is explicit. `AuthorityLeaseRegistry::revoke`
CAS-checks revision 1 and advances the stored lease to revision 2 while retaining
its immutable revocation tombstone. `validate_live` first compares the supplied
revision with the current lease revision, then checks binding and revocation.
An operation that still names revision 1 must therefore return the precise
`RevisionMismatch`. The contract's existing `lease_is_durable_verified_and_cas_revoked`
test checks `Revoked` using the actual post-revoke revision 2.

The corrected Fleet test still holds an actual competing SQLite
`BEGIN IMMEDIATE`, polls the original mutation into a pending state, completes
the durable revoke before releasing that writer lock, and awaits the refused
operation. Every original grant, operation-receipt and local-renewal absence
assertion remains. The four mutation cases and five-second timeouts remain.

Additional checks make the distinction observable instead of broadening an
error match. The test reads the original tombstone and verifies the exact
revision advance and revocation reason. The unchanged revision-1 request must
return exactly `RevisionMismatch`. It then runs the same concrete issue,
renew, revoke, or local-renewal implementation with the revision returned by
the actual revoke receipt and requires exactly `Revoked`. The complete original
state checks run again after this second refusal. A revision check alone cannot
make that second assertion pass.

Only the test fixture's authority-revision input is parameterized; all existing
callers continue using revision 1. No production API, validation order, mutex,
transaction, commit, retry, timeout or acceptance rule changes. The native
rerun of this corrected test and complete durable group remains required.
