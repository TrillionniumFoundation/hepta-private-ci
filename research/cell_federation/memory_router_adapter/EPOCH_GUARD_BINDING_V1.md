# Input and risk guard bindings for cold-query entry

The input registry is a controlled local authority boundary. Its constructor
accepts at most sixteen configured complete grants, then never adds or renews
them. Each private permit binds its complete endpoint, raw query, actual query
profile, input source and compiled build. Configured grant labels are only lookup
names. Duplicate complete grants are refused. Public records and copied permits
cannot reconstruct exact-object ownership.

All configured permits with the same declared input source, runtime, device and
build share one AuthorityKey. Revoking any of those permits revokes that complete
key, including its other configured queries. This is not an external global
source-revocation service across arbitrary runtimes. The input registry is
distinct from the MemoryBuilder's model registry; the continuing owner must
refuse aliasing them.

RiskContinuity accepts one actual existing RiskLedger, binds the two loaded
source modules to exact files from a73fdef1fe48b88b9affe115d74988acc121c34a,
and can be claimed by one continuing query owner. It invokes only the original
snapshot method. Every successful observation checks the entire previously
observed allocation prefix, plan identity, monotone spent amount and remaining
amount. A changed, shortened, missing or unreadable prefix blocks that observer;
no reset API exists. It retains the previous prefix and failure observation.

The observer has no create, reserve, replay, refund, capital or evaluation call.
A query does not become a statistical trial. Snapshot transactions are separate
read-only observations, not a transaction spanning query dispatch/publication.
External legitimate append-only reservations may occur between observations;
their presence is learned at the next read. Malicious writers, rollback before
the first observation, backup replacement and cross-owner consensus remain
outside the original ledger's guarantee. The local observer does not expand it.

The two exact dependency files are staged under
hcsn-runs/query-risk-source-overlay-v1/source/tools/cell_learning.
BINDING.json records their original repository paths, Git blobs, SHA-256 values
and AST-discovered complete project import closure. Creating that overlay parsed
source only: no imported module, SQLite connection, model or Cell ran.

A future exact runner must put this frozen source directory on its import path
before loading epoch_risk, bind both actual module origins and keep the original
57 executed sources unchanged. Registry events, observer snapshots, source checks
and their costs are part of the new query experiment, never a replacement for
the existing final-holdout or evaluator owners.
