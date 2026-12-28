# Recoverable sequential risk reservations, V1

## Scope and existing owner

This adds a local admission ledger for the exact `risk_share(alpha_total, j)` already implemented in `tools/cell_learning/sequential_utility.py`. It does not alter that statistical comparison, its stakes, cost normalization, or hypotheses.

The repository already has `BudgetedFinalHoldoutCasStoreV1` in `codex-rs/hepta-intelligence-eval/src/risk_budget.rs`: an integer-ppm budget around the original final-holdout CAS journal. That owner intentionally rejects no-op consumption so a provider cannot release holdout data again. The present ledger has a different contract: exact rational, automatically numbered reservations for the Python sequential comparator. It does not replace, invoke, or relax that release owner; retrieving a reservation never grants another evaluation, adoption, or reward.

## Frozen local contract

One trusted owner creates one authoritative local SQLite file with a frozen `RiskPlan`: bounded plan identity, frozen protocol SHA-256 identity, exact global alpha in (0,1), and maximum trial count in 1..4096. These fields and the V1 schema are immutable. `open` requires the existing file; it never initializes a missing, foreign, or incomplete ledger. `create` is exclusive and never replaces an existing path.

A reservation binds a bounded trial identity and the digest of the complete frozen statistical contract excluding alpha. Alpha is assigned by the ledger, not supplied per request. A canonical `contract_digest` helper validates the existing `Contract`, normalizes its exact rational fields, and binds all non-alpha fields. The caller freezes its plan before exposing any validation outcomes, reserves the identity, and constructs the original `Contract` with the returned alpha. A guarded replay verifies both the digest and exact allocated alpha before delegating to the original comparator.

Each new request executes `BEGIN IMMEDIATE`, validates the complete committed prefix, checks an existing identity or reserves the next ordinal, inserts once, and commits before returning. Unique trial and ordinal constraints supplement the transaction. Identical retries return the original immutable allocation, even at the count limit. A conflicting digest refuses. Committed allocations are never deleted, refunded, renumbered, or recycled after a failed evaluation.

The assigned value is exactly alpha_total / [j(j+1)]. All stored numerators and denominators use canonical decimal strings. The existing 128-bit rational-input limit remains in force; an unrepresentable allocation refuses without consuming a number. Every read validates the schema, frozen plan, canonical contiguous sequence, digests, exact shares, and cumulative budget. No floating-point conversion, rounding, or ppm approximation is used.

For n committed allocations, exact arithmetic gives spent = alpha_total*n/(n+1), with remaining = alpha_total/(n+1). The fixed count bound makes all record scans finite. An existing-record retry does not change n. SQLite write serialization therefore prevents two cooperating processes on this database from assigning the same ordinal to different requests.

## Persistence and uncertain outcomes

Use a real file, explicit transactions, DELETE journal mode, synchronous=EXTRA, and a finite lock timeout. Verify the selected PRAGMA values. Avoid `executescript`, which can implicitly commit in the Python interface. SQL values are bound parameters.

Before-commit failures roll back on close. An exception at commit is indeterminate: the caller must reopen and reconcile the same trial identity, not treat the result as a refund or permission to reveal again. A process exiting after commit but before its response leaves the allocation recoverable. Tests exercise both commit boundaries with real SQLite connections and real child-process exits; they do not substitute an in-memory database or a fabricated commit result.

The durability argument relies on SQLite, its VFS, filesystem locking, and functioning synchronization. Tests establish application-process crash behavior on the recorded host, not physical power-loss behavior. Copies, restored older backups, deleted databases, malicious local writers, network filesystems, independent partitions, and several unrelated owner databases are outside the uniqueness guarantee. This file is not distributed consensus or an anti-rollback anchor. Real source independence, prospective ordering and data rights remain separate obligations.

## Frozen validation before implementation

`LEDGER_PROTOCOL_V1.json` records the source base and bounded controls before code or tests run. Required controls cover exact cumulative arithmetic; same-id retry and conflicting retry; finite count and rational bounds; two distinct processes racing for distinct and identical requests; an actually held SQLite write lock; pre-commit process exit; post-commit response loss; a post-commit exception reported as indeterminate; missing/foreign/corrupt or rebound state; and guarded replay with changed alpha or candidate identity. Raw commands, stderr/stdout, child exit codes, frozen source digests, and retained SQLite files are recorded under the private task evidence directory. Existing model experiments and their results are not rerun or replaced.

All outputs remain diagnostic with evaluation-execution, production-adoption, and reward authority false.

## Primary implementation references

- [SQLite transaction control](https://www.sqlite.org/lang_transaction.html): IMMEDIATE write transactions and SQLITE_BUSY behavior.
- [SQLite synchronous](https://www.sqlite.org/pragma.html#pragma_synchronous): EXTRA includes directory synchronization for DELETE-mode commit; storage assumptions still apply.
- [Python sqlite3 transaction control](https://docs.python.org/3.10/library/sqlite3.html#transaction-control): explicit transactions with isolation_level=None and the executescript commit behavior. Implementation remains compatible with the repository's Python 3.10 syntax baseline.
