# Planner execution source restoration and validation

The coordinator from donor `bb27055be5e4ee6f69f8940b9f142cd0f1b78805`
is restored on the current signed, pinned-checkpoint PlannerStore. The older
donor store and envelope types are not substituted for the current store.

Execution intent is durable before authority admission, and a grant is durable
before calling the effect port. A restarted request cannot be blindly dispatched
again. Read-only reconciliation remains available after request expiry or local
revocation, but validates exact durable ancestry, stage and grant uniqueness.
The final dispatch clock check also revalidates the pinned checkpoint and local
revocation before calling an external effect port. Trusted production adapters
remain responsible for authenticating signing identity, body, scope and revocation;
digest equality alone is not signature verification.

Native Linux validation first reproduced two reconciliation failures and one
lost-anchor dispatch failure. All three targeted cases passed after the fix.
The entire package then passed 228 tests across two binaries, with zero skipped.
Scoped Clippy and formatting passed and produced no diff: the final source tree
is exactly the tested green tree. The first setup failure, every red retry and
all final stdout/stderr streams are preserved, rather than replaced by summaries.

`history.pack.b64` preserves the red and green native source objects relative to
base `7773c4d2094ea73de12116c8238030ceace744cc`. Decode then import with
`git index-pack --strict --stdin` in a repository containing the base objects.
`complete-evidence.tar.gz.b64` contains the 64 original native files plus source
verification, download/launch-retirement receipts, validation and an SHA-256
manifest. Decode and compare every member against `MANIFEST.json`.

The remote packaging launch was unobserved and fenced against a future original
launch; its historical execution remains unknown. This archive was constructed
locally from independently read and hash-verified files. No replay or duplicate
remote packaging launch was used. This evidence does not claim Windows execution,
production effect dispatch, repository-wide CI success or whole-donor ancestry
integration.
