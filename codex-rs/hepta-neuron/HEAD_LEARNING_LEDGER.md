# Native source-indexed head learning ledger

`HeadLearningLedgerV1` represents one bounded numerical learning epoch under one
immutable `HeadLearningContractV1`. It retains exact per-source Q48 sufficient
statistics, the source manifest digest, and a canonical aggregate. An append or
withdrawal proposes a new ledger; the previous value is unchanged, including on
failure. These are numerical proposals, not source authentication or adoption.

Each epoch admits 1–256 source identities and at most 65,536 sample identities
over its lifetime. Withdrawal does not reset either limit. Active and withdrawn
source IDs are disjoint, and a sample ID previously admitted by any source may
not be reintroduced. Changing the feature/encoder/normalization/target/action/
objective/prior/generation contract requires a separately admitted epoch.

The statistics digest binds the full contract, sorted sample IDs and exact Gram
and right-hand-side matrices. Equal moments with different sample identities have
different identities. The ledger digest also binds each source/manifest pair,
withdrawal event and lifetime sample set. Insertion order does not affect it.

## Withdrawal and retained-only equivalence

For retained source set R, withdrawal rebuilds the aggregate as

```text
G_R = sum(G_s for s in R)
H_R = sum(H_s for s in R)
```

Every contribution was constructed by the existing bounded row validator.
Checked integer addition is exact and order independent within its existing
bounds. The rebuilt aggregate, including sample identities, therefore equals a
fresh accumulation of precisely those retained rows under the same contract.
`compile_head_ridge_v1` receives identical inputs and produces the same candidate
as a fresh retained-only fit, including its Q24 parameters. No caller-supplied
negative moments, inverse downdate or previously fitted parameter state is used.
Removing the last active source produces `None`: it does not report a prior-only
head as newly learned data. Native tests exercise this equality through the real
ridge compiler and preserve untrained value/uncertainty channels.

This guarantee requires the frozen encoder and prior to be independently valid
for the retained data. It is not full model unlearning. If the prior differs by
delta W0, the fitted ridge solution differs by

```text
delta W = lambda * delta W0 * inverse(G_R + lambda * I)
```

which is generally nonzero. A prior or encoder influenced by the withdrawn source
must be independently rebuilt or otherwise handled by its owner. This ledger
does not erase that influence. Tombstones also retain provenance metadata; they
are not a claim that every copy of private data has been deleted.

A native counterexample first fits a prior on one observation, x=1 and y=1,
with lambda=1 and a zero original prior. Its active coefficient and intercept are
both 1/3. After removing that observation and retaining only x=0, y=0, a fit using
the contaminated prior still has coefficient 1/3 and intercept 1/6. A fit on the
same retained observation with the independent zero prior has both values zero.
The test computes both stages through the native ridge compiler.

## Currentness and owner boundary

Every transition requires the exact current ledger digest. A fit should carry
its input ledger digest; immediately before adoption the owner calls
`require_current` on its current state under its own concurrency control. Old
snapshots then fail after an append or withdrawal. A clone checked against itself
cannot establish persistent currentness: storage, locking, authenticated source
frontiers and revocation events remain owner responsibilities.

Manifests and withdrawal event digests are bound declarations, not verified
authorization. Source aliases with newly invented sample IDs cannot be recognized
from these statistics alone. Existing deletion rebuild plans, exact generation
successors, source-frontier validation and owner adoption checks remain required.
No publishing, signing, payment or FinalUse permission is created here.

## Cost and limits

Append merges exact sufficient statistics; withdrawal recomputes the aggregate
from retained source contributions. Immutable proposals copy bounded state and
content digests visit retained metadata. This implementation does not claim
constant-time updates or an inverse-downdate speedup. It closes a numerical
source-membership and withdrawal gap, not representation learning, federated
trust, or future-task quality. The epoch limits keep cumulative identity state
bounded even when every source is eventually withdrawn.
