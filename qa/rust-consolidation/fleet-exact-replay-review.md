# Verify the complete original Fleet mutation on replay

The permanent mutation receipt key contains kind, allocation ID, and next lease
generation. Those fields alone do not distinguish two renewal requests with
different target expiries, resource vectors, principals, or host bindings.
The original receipt already persists a witness binding the complete mutation.

This increment reuses that exact binding. The existing contracts function
`authority_lease_binding_witness_sha256` becomes a public read-only calculation;
its body, domain bytes, serialization and hash format are unchanged. It creates
no token, performs no dispatch, and cannot grant authority. A source comparison
confirmed the original and current function bodies are identical.

Before accepting an existing receipt, Fleet validates the input grant and the
original witness's structure, authority family, dispatch boundary, operation
metadata, semantic digest, and complete request-binding digest. The request
includes all six resource axes, principal, request/host/failure-domain identity,
generation, authority epoch, previous expiry, target expiry and disposition.
The original non-revoked input-state constraint is enforced by `validate_grant`;
it is not silently inferred from a matching operation ID.

An exact retry returns the original receipt and witness unchanged. It does not
require a new live lease, a still-active grant, or the current generation to
equal the historical generation. The original owner-time/frontier checks still
run. Readback rolls back incidental clock/expiry work prepared in its SQLite
transaction, so returning an old receipt cannot commit a new unrelated mutation.
No stored schema or receipt bytes are rewritten.

Two native regressions are added beneath the original durable-store suite.
They exercise a real renewal followed by another generation and authority
revocation, and a real revoke followed by grant retirement. Exact readback must
still return the complete original receipt; altered expiry, fourteen original
grant fields/resource axes, revoked-input state, and a substituted revoke scope
must reject while preserving both old receipts and current state. All original
tests remain unchanged.

The code was parsed/formatted by the native formatter through stdin and passed
`git diff --check`. Rust execution remains pending controlled module/feature
registration. This closes the known replay-binding source defect, not the
remaining native durable-host activation and test gates.
