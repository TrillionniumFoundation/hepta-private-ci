# Cell and current main qualified together

This candidate integrates the complete Neuron dependency closure from Cell
PR 7997 (`8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22`) on published recovery
PR 7998 (`da959a4f229bf042310cef10e2827edfb453464a`, tree
`b38409ebf683aed571c8d469803f6d0c631b8438`). PR 7998's parent is main
`494689d10dde0883f9140b9ed6c42f1c97833fac`.

The original Cell stack and main diverge at
`66fc246b774c2caf1c120c1f5757eb42b1274b32`. Complete tree comparison found
345 changed Cell-side paths, 546 changed main-side paths and nine different
paths changed on both sides. A read-only three-way merge found only two
content-conflicted files in Neuron. GitHub's 300-file compare response was
not used as a complete inventory.

## Integration and invariants

The candidate brings 78 existing Cell source/test modules, eight existing
examples, four changes to existing Neuron modules and one new test module.
The resulting 91-file source overlay preserves all 18 Neuron paths that were
present only on main and all seven previously qualified recovery files.
The Cell branch's older Agentd, workspace and research-workflow changes are
outside this overlay. No dependency, Cargo.lock or Bazel macro was changed.

The two library declaration/export conflicts are resolved by retaining both
sets. The encoder conflict retains main's exact request ID and generation
validation together with Cell's raw driver artifact identity, output width and
static feature-space validation. Twenty concrete driver constructors now
return the request ID and generation of their actual input request. Their
feature calculation is unchanged; driver results are not rewritten afterwards.

`SharedEncoderOwnerV1::from_runtime_config` now exposes the complete static
feature-space digest to batches and heads while its driver still receives the
raw Encoder artifact digest. `new` retains its explicit opaque-identity
behavior. Artifacts bound to an old raw identity must be requalified under the
new runtime feature interpretation. A full-source search of the published
base and the materialized candidate found no Rust caller or constructor using
these APIs outside Neuron; the raw matches and their hashes are retained.

The two new composition tests verify exact identity propagation across the
feature-space/driver boundary and reject wrong request, generation, artifact
and feature-width outputs before sharing a batch.

## Fresh native qualification

| Check | Observed result |
|---|---|
| Complete base materialization | Git tree exactly equals published PR 7998 tree |
| `just test -p codex-hepta-neuron --locked --offline --test-threads 2` | 375 passed, zero failed/skipped |
| Native package test execution | 10.234 seconds |
| Test runner including build and post-command source hashing | 45.488 seconds |
| Scoped `just fix -p codex-hepta-neuron --locked --offline` | Exit zero, 20.366 seconds, no source changes |
| `just fmt --base HEAD` | Exit zero, 3.856 seconds, no source changes |
| Complete source inventory across test/fix/format | All 11,669 entries unchanged |
| Final whitespace and preservation checks | Passed |

The process limits were one CPU, 4 GiB RAM and two compiler/test workers
inside that quota. An independent copy of the idle 104,114,313-byte Neuron
target reused existing artifacts; no hard links or writes to the original
cache were used. Rust 1.96.0 and cargo-nextest 0.9.137 are recorded explicitly.
No tests were rerun after fix/format. Final source remains byte-identical to
the passing test input. Unchanged Automation tests were not repeated.

An initial source download timed out and retried on a slow connection. That
download-only job was cancelled and its terminal state confirmed before any
new preparation. The complete previously verified main archive was then
combined with the exact 11 published PR 7998 blobs and the entire resulting
tree independently verified. This preparation took 19.878 seconds. Its local
snapshot commit is documented as a formatter baseline, not published history.

`SOURCE.json` records imports, conflict resolutions, adapted constructors,
preserved files and hashes. The two diff files make the compatibility edits
reviewable. `native_summary.json` contains exact native receipts; `summary.json`
records counts, source search and the cancelled download. The full archive
retains raw native logs, complete source inventories, final source and input
packet. Its SHA256 is
`24626083a46dfec7dc92623c1ee61bedd7c59fb1b894d87b2b9e4ded4f63ea0f`.
The already published base's binary evidence is referenced by commit/hash
instead of duplicated in this child archive.

## Remaining boundary

This closes a source-composition and native-regression gate. The new capture
entry point must still be combined and qualified on the same final head.
Durable source admission, training-attempt ownership, ordinary dense-artifact
adoption and independent cross-user benefit remain separate work. This change
does not establish training speedup, learned topology, useful-work payment
eligibility or a new foundation model. No whole-workspace, Bazel or
post-publication CI success is claimed here.
