# Transactional HCSN skill state

The local journal publishes each mutation and its reply in one SQLite transaction. Publication generations start at 1 to match the canonical Hepta Generation contract; request revisions start at 0. Equal request IDs require equal canonical payloads and replay the original committed reply without reapplying the effect. Weight rollback advances publication generation and need not rewind physical state.

Qualification uses independent processes, including forced exit immediately before COMMIT and immediately after COMMIT but before the reply, competing writers at one expected revision, historical exact replay, strict binding errors and corruption detection. The initial six groups passed but independent peer review then reproduced two mutable-alias bugs. The corrected implementation passed seven groups, including both regression cases. Nine invalid requests left state and committed row count unchanged.

Scope strings are local namespaces. This component does not authenticate callers, publish to production CellOwner, or execute external actions. SQLite durability depends on the operating system/filesystem providing its documented sync semantics. Stored SHA256 binds records and detects accidental divergence; it is not protection from an owner who can rewrite the entire database.

Run from repository root: `python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.qualify_journal --output /absolute/new/output`. The result directory must be absent. The fixed test model is deliberately a counter so crash and revision behavior is isolated from numerical HCSN quality. The composed provider is qualified separately.

## Independent peer review and fix

The first implementation passed a mutable reference to current state to the callback, allowing an in-place identity change to alter the comparison baseline. It also reused caller-owned scope while publishing the response. The corrected version deep-copies current state before the callback and captures canonical scope before executing it. Qualification v1 is retained as an incomplete prior check; v2 covers both regressions. The journal records accepted state mutations. Failed or rejected attempts and their execution costs require a separate attempt journal.
