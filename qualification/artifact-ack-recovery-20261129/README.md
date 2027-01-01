# Read-only recovery of authenticated publication acknowledgements

A consumer can lose the response after a publication has already been durably
acknowledged. If the source is revoked before retry, resuming the normal publish
path would be inappropriate. The existing owner exposes only the mutating
`publish` operation for obtaining that historical receipt.

This change adds `acknowledged_publication_receipt(&request)`. It validates the
complete admission, payload, exact operation checkpoint, original signed head,
and original acknowledgement time through the same helpers as terminal publish
retry. Unknown operations and operations that have not reached Acknowledged
return None. It does not resume Prepared work, write CURRENT, update registry
state or counters, change readiness, or return a usable model. The returned
receipt retains `AuthorityPosture::DENY_ALL`.

The existing publish path reuses the extracted validation and authentication
helpers, preserving its behavior. A small `trust_digest()` getter exposes the
already authenticated owner-host trust identity for consumers that pin the
original owner across reloads.

## Validation and exact source

The source base is main `5a56dcd08da438ee17a79e60ba2001e04d3f7db6`.
Both old file preimages were checked byte-for-byte against that source. Local
commit `182b1b8` belongs to an isolated source projection and is not an upstream
ancestor. `SOURCE_IDENTITY.json` contains old and final content identities.

`just test -p codex-hepta-learning-artifacts --lib --offline` completed with
123 passing tests. One pre-existing process-worker case was skipped as an
independent test; the passing kill/reopen matrix invokes that worker. Controls
cover unknown operation, incomplete publication, expired/draining owner,
unchanged durable bytes and status, and rejected payload, head and admission
drift. No original test was removed.

The test run preceded the six-line `trust_digest()` forwarding getter. The final
source, including that getter, subsequently compiled successfully under scoped
`just fix`. No auto-fix changed these source files. Forty existing fixture
`expect` warnings and existing dependency warnings remain; this is not a claim
of warning-free workspace Clippy. Final `just fmt` and whitespace checks passed.
Tests were not rerun after fix/format, following repository instructions.

The validation uses the actual artifact-owner implementation and its source
dependencies in a focused workspace projection. It does not compile the full
Agentd runtime or establish live service integration. The forthcoming consumer
bridge must separately preserve this historical receipt while denying current
source use. This patch grants no learning, selection, inference, payment or
consensus authority and makes no model-quality or speed claim.

`VALIDATION.json` records commands, tool versions, source hashes, scope and exit
statuses. `VALIDATION_LOGS.tar.gz` retains the complete test and Clippy logs and
the exact patch; archive SHA-256: cf60a8d4757d127b7b53d33c1d122738a802d768c5439d577144cfdc8f6ce2db.
