# Explicit multi-source action-only statistics

This change continues Cell history PR #7994 at
`5af865af1a06c86159de3e5573f68dc0c78bedd7`, tree
`56c4a768b0f313fdb1c0c3125fcea119ee8587b2`. It is a bounded numerical
primitive, not an online training service or a source-admission protocol.

## Problem and implementation

The existing `CellHeadActionOnlyStatisticsV1::merge` correctly requires the
complete source and consumer interpretation to match. Its source scope includes
the run and principal. It therefore cannot combine two distinct declared source
scopes. Relabeling both scopes as one source would erase the provenance needed
by a multi-user system. The existing strict merge is unchanged.

`CellHeadActionOnlySourceSetV1::from_contributions` is a separate API and
profile. It accepts only privately constructed original statistics, checks the
common full parent, feature/action binding, consumer scope, route, action
semantics and target recipe, and retains each original source object. It allows
at most 16 source contexts and 256 total rows, rejects repeated row identities
across all sources, and validates these borrowed bounds before cloning moments.

Shards from the same source are normalized with the original strict merge.
Sorting by source context makes input order and equivalent re-sharding
irrelevant. The source-set context commits to each normalized source context
and its complete statistics digest. Reassigning a row to another declared
source or changing its run changes the commitment even when the numerical
moments happen to be equal. Original source contexts and normalized
contributions are available through immutable accessors.

For a common fixed parent and feature law, this implements exactly the
unit-weight SUM objective

\[
J(W)=\sum_s\sum_{r\in s}\|Wz_r-y_r\|^2+
\lambda\|W-W_0\|_F^2.
\]

The integer Q48 Gram/RHS moments add exactly under the existing checked bounds;
the parent's prior is added once. The existing FP64 solve and final Q24
rounding remain numerical steps. Value, uncertainty and abstention parameters
stay frozen. A distinct fit/receipt type and profile keep this source-set result
separate from single-source qualification. Held-out evaluation excludes row
identities and effective inputs from every contributing source.

## Native verification

The remote build source was downloaded for the exact parent commit, completely
materialized, added to a new Git index, and checked against the parent's full
tree before the eight-file overlay was applied. Each old and new overlay file
was checked by SHA-256. No existing source directory or build target was changed.

| Check | Observed result |
| --- | --- |
| `just test --locked --offline -p codex-hepta-neuron --test-threads 2` | 345 passed, 0 failed, 0 skipped |
| Package test runner | 11.392 seconds |
| Build plus package tests | 61.819 wall seconds; 50.278 child user CPU seconds and 8.085 child system CPU seconds |
| Toolchain | Rust 1.96.0, as pinned by this parent |
| Resource cap | One CPU quota, 4 GiB memory; two compiler/test workers inside that quota |
| Scoped `just fix`, then `just fmt` | Both succeeded |
| Final scoped `just fix`, then `just fmt` | Both succeeded after a private enum-variant name cleanup |

The seven added native tests exercise distinct source scopes without relabeling,
canonical re-sharding, byte-identical pooled numerical output, cold artifact
load and prediction, all-source held-out exclusion, source-assignment binding,
incompatible interpretations, duplicate events, both cardinality bounds,
wrong-parent rejection, exact solver-budget boundaries, and minority-source
regression despite a valid pooled fit.

The initial Clippy run found an enum naming warning introduced by the third
private objective variant. Renaming only that private variant to
`SourceSetOneHot` removed the warning; no public profile, digest domain or
algorithm changed. The final check retains the parent's unrelated
`runtime_bound_tests.rs` type-complexity warning and unused `imbl` patch warning.
The test execution preceded formatting and this private identifier-only
cleanup. Final source was compiled by the scoped Clippy command. Tests were not
repeated after formatting. `SOURCE.json` records both tested and final file
hashes; raw logs are preserved losslessly in gzip files.

A copy-on-write cache clone was attempted but the filesystem rejected reflinks.
The build proceeded in its own target directory; no ordinary full-cache copy or
mutation of the earlier target was used. These are software validation timings,
not a model-training speedup. There were no teacher calls or GPU jobs.

## What this does not establish

The source objects carry validated content bindings, not authenticated users,
consent, label truth, independent events or Sybil resistance. Re-identifying an
underlying event with entirely different identifiers cannot be detected here.
Aggregation and feature-production costs precede the reported fit budget.
There is no serialization format, durable statistics owner, multi-source
admission owner, revocation propagation or ordinary runtime adoption in this
change. All numerical fit receipts continue to carry `DENY_ALL`.

Correct pooling is also not a proof of positive transfer. With one common
feature, two one-hot actions, zero parent and ridge coefficient one, 100 rows
from A targeting `(1, 0)` and one row from B targeting `(0, 1)` give
`W* = (100/102, 1/102)`. The SUM-ridge objective falls from 101 to 301/102 while
B's prediction loss rises from 1 to 20201/10404. Equal-user weighting is a
different objective and cannot be silently substituted. Real usefulness still
requires independently sampled target-user benefit and old-user retention.

The existing single-source update learner is not implicitly reinterpreted as a
multi-source learner. A subsequent host integration must authorize every
source, bind the complete admitted row set to these exact private contributions,
persist source withdrawal and artifact lineage, and validate the same artifact
through ordinary cold-load/adoption/final use. Different encoder generations
or action meanings require an explicit mapping and requalification; equal
vector dimensions are insufficient.

## Evidence files

- [Source and evidence hashes](SOURCE.json)
- [Exact parent materialization](prepared.json)
- [Native test command and timing](test-v1.json), [complete test log](test-v1.log.gz)
- [Initial lint/format results](fixfmt-v1.json), [lint log](fix-v1.log.gz), [format log](fmt-v1.log.gz)
- [Private identifier cleanup and final checks](fixfmt-v2.json), [final lint log](fix-v2.log.gz), [final format log](fmt-v2.log.gz)
