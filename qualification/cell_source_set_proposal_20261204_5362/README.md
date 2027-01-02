# Multi-source Cell proposals through the existing retention and replay path

Date: 2026-12-04. This component change is based on the published source-set
withdrawal candidate
[`7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4`](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8014),
tree `8055cd69ec177f91fd59db3125b43a9e3996e8ca`.

## Problem and behavior

The existing source-set profile preserves independent source scopes and can fit
their pooled moments. Its only proposal adapter, however, accepted one original
`CellHeadActionOnlyStatisticsV1`. A set with more than one remaining source could
not enter that adapter's cold decode, paired retention or exact-request replay.
Relabeling the set as one source would discard its source-to-row interpretation.

`CellHeadUpdateLearnerV1::new_for_action_only_source_set` now accepts the original
privately constructed set, the common action-head binding, its ordinary parent
artifact, the complete raw training/retention dataset and the existing bounded
plan. A distinct `cell-head-action-only-onehot-source-set-update-v1` domain binds
the set's canonical context and statistics digest into both proposal and dataset
identity. It does not reuse the single-source or per-row proposal domains.

Before any proposal, the adapter checks the exact common parent, consumer scope,
head binding and complete sorted union of original row commitments. Those
commitments contain row ID, source assertion, input, features and targets. A
withdrawn row must be removed from both the statistics and the raw dataset.
Missing or changed rows, consumer drift and a different parent or binding reject.
The set retains each original source scope and row assignment; equivalent
reordering or resharding keeps its canonical identity. Reassigning equal numeric
data to a different source changes that identity even when fitted weights match.

The adapter calls the original source-set fitter, then uses the existing dense
proposal path without relaxing its parameter mask, generation check, ordinary
artifact decoder, paired retention, output limits or exact-request replay.
Action-only value, uncertainty and abstention parameters stay frozen. Candidate
authority remains `DENY_ALL`. A failed admitted numerical attempt retains its
original result, so changing the request after a failure cannot refit that
admission. A preflight rejection does not consume a numerical attempt.

The existing maximum of 16 source contexts, 256 training rows, 64 non-bias
features and the proposal's scalar-parameter limit are unchanged. The internal
`Option<UpdateStatistics>` distinguishes single-source and source-set inputs;
the original `None` and single-source branches keep their existing identities
and arithmetic. No dependency, wire format, cold journal decoder or authority
interface was changed.

## Composition with the existing failed-attempt repair

Two Rust files from
[`5a8aed26cdc7ccb720f7dd92c5cd54f808e2278a`](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8013)
are also present byte-for-byte in this tested source:

| File | Original Git blob |
| --- | --- |
| `cell_readout_learner.rs` | `450559c9ead1e68a17ba9f0e23ad6af66e5c6696` |
| `cell_readout_tests.rs` | `aa24c9d16edb291de272c6fd4d7b701dbdf3c88f` |

That earlier diagonal-readout repair is not a new result of this change. It is
included to verify composition of the two previously separate candidates with
the new multi-source path. The new dense source-set profile remains a different
model family from that diagonal readout.

## Numerical and resource interpretation

For common frozen features and parent, each source retains exact Q48 moments
`S_i = sum(z z^T)` and `T_i = sum(y z^T)`. The existing source-set fitter solves
the same sum objective using `S = sum S_i` and `T = sum T_i`; it adds the common
parent prior once. This change selects that fitter instead of reaccumulating the
raw rows. It does not average separately fitted models or add the prior once per
source.

Proposal steps cover the existing moments solver and both heads' actual affine
retention products. Earlier capture, encoding, accumulation, pooling, constructor
validation/hashing and the enclosing owner are outside that count. The borrowed
raw dataset and source set are outside the internal owned-payload bound. Their
cost has not disappeared. In the regression fixture, 85 solve terms plus 32
retention products give 117 counted terms; the per-row path additionally counts
60 previously unperformed accumulation terms. This arithmetic is not a measured
end-to-end training-speed advantage.

## Validation

The native worker first reconstructed the complete published baseline tree and
required exact equality with `8055cd69ec177f91fd59db3125b43a9e3996e8ca` before
applying the ten-file source overlay. It used the unchanged Cargo graph,
lockfile and original repository test recipe:

```text
just test -p codex-hepta-neuron --locked --offline --test-threads 2
```

**388 tests passed, zero failed and zero skipped.** The baseline had 380 tests;
the already published readout repair adds one and this change adds seven. The
new tests exercise actual source-set and learner code, including genuine
`SharedFeatureBatchV1` objects produced by the existing encoder owner with a
declared fixture projection. Labels, scopes and tasks are explicit fixtures,
not real external users or independently collected agent trajectories.

The seven new tests cover:

1. A two-source proposal, unchanged frozen channels, exact source-set fit bytes,
   paired retention, actual cold action-head execution and exact-request replay.
2. Missing rows, altered targets/source assertions/features, different consumer
   scope, different head binding and different parent.
3. Partial withdrawal that leaves two source contexts: the stale raw dataset
   rejects; the matching remainder proposes and matches direct fitting.
4. Canonical sharding identity, source reassignment identity and separation from
   the single-source proposal domain despite identical numeric results.
5. Retention rejection for a row ID or input from the second original source
   contribution, without treating that contribution as a new holdout.
6. Retention failure, preserved failure receipt, no candidate and rejection of a
   conflicting retry after that admitted failure.
7. Exact moments-solver and request-budget boundaries before numerical admission.

The worker used a one-CPU quota, 4 GiB memory limit and two compiler/test workers.
An independent ordinary-file copy of the 118,287,451-byte existing target cache
was made while holding its original Cargo lock; it used no hard links and did
not alter the cache source. No GPU, teacher or model-training campaign was run.

| Gate | Wall seconds | Child CPU seconds | Source unchanged |
| --- | ---: | ---: | --- |
| Original package test, including compile | 51.949 | 41.640 | Yes |
| Scoped `just fix -p codex-hepta-neuron --locked --offline` | 22.585 | 22.296 | Yes |
| Final `just fmt --base HEAD` | 0.504 | 0.495 | Yes |

Native test execution itself took 17.945 seconds. Every gate retained source
inventories over 11,708 entries. Candidate hashes were identical in the test,
scoped fix and final formatter receipts; the formatter did not change the
tested source. Tests were not rerun after fix or final format. The preexisting
unused `imbl` patch warning was retained; dependencies were not altered to hide
it. This is a scoped native Linux package result, not a full workspace, Bazel,
other-platform or hosted-CI qualification.

The reconstructed `native_evidence.tar.xz` contains the complete test log, gate receipts, original
runner and input packet, the ten tested source files, and complete inventories
from before testing, after testing and after final formatting. Independent local
readback compared all 11,708 entries in those three inventories and all candidate
hashes. All 30 manifested data members were checked after transfer. The archive
is 528,712 bytes, SHA256
`b9713e4ed5809509db9a3e55f05210041f4012f3cdd6f461673ada9dd2fc764c`.

The repository's unchanged blob limit is 500 KiB (512,000 bytes). The archive is
stored as three parts of at most 256 KiB, described by `archive_parts.json`.
Their concatenation is byte-for-byte identical to the original archive; this is
a packaging correction with no source, test result or tar-member changes. To
reconstruct into a fresh path outside the checkout:

```text
python qualification/cell_source_set_proposal_20261204_5362/rebuild_evidence.py --output /tmp/hepta-source-set-proposal-native_evidence.tar.xz
```

The helper checks every part and the final archive before a create-only write.

The original remote archive launch returned an unknown outcome, and readback
found neither its job directory nor its output file. That mutation was not
retried. Instead, existing immutable native evidence was read with version-bound
chunks and packed locally. This collection issue did not change or rerun the
already confirmed successful test/fix/format operations. The exact observations
and retained-versus-remote inventory coverage are recorded in `receipt.json`.

## Remaining system boundaries

This completes a numerical proposal connection. It does not admit a real user's
source permission or authorize a model update. Source scope and receipt digests
remain content assertions; every original source still needs its actual current
owner and provenance checks. A union-level digest must not be substituted for
those separate permissions.

The learner's replay is in memory. The older single-source training journal is
not part of this candidate, and its decoder was not made to accept source sets.
Durable multi-source admission/recovery requires its own explicit profile and
actual owner adapter. The legacy `propose_cell_update` definition wrapper still
does not accept an independent action-head training context merely because this
constructor succeeds.

Retention protects the declared paired samples and originally correct action
choices. Its aggregate loss threshold can still conceal a loss increase for a
particular source whose previously correct choices remain correct. It is not a
per-user guarantee or a proof of unknown-task retention. Cross-user benefit,
source withdrawal propagation through descendants, historical unlearning,
ordinary adoption, FinalUse, actual useful-work rewards and autonomous Circuit
formation remain separate unclosed gates.

## Local recovery of retained evidence

The original archive manifest and every part's identity remain unchanged.
If every part is present beside this script, the existing command still works
without Git. A corrupt existing part is an error; recovery never replaces it.

For a genuinely missing part, the script can read its original bytes from the
local Git commit pinned in `retained_git.json`.
It verifies the original manifest, exact tree path and Git object, length and
SHA256 for each part, then the existing ordered whole-archive check before the
exclusive output creation. It does not fetch objects or execute archive members.

A shallow clone, partial clone without the retained objects, or source ZIP may
not have that history. They are not automatically equivalent to a complete
checkout. Supply one of these explicit local inputs:

```text
python rebuild_evidence.py --output /tmp/restored-evidence.tar.xz --source-repository /path/to/complete/local/repository
python rebuild_evidence.py --output /tmp/restored-evidence.tar.xz --parts-dir /path/to/original/verified/parts
```

The source repository may be bare. It must already contain the pinned commit
and original objects; no remote access is attempted. The part directory must
contain every part missing locally, with exactly the original names and bytes.
`--parts-dir` also works without Git. The local Git path requires a Git version
supporting `--no-lazy-fetch`; an older Git fails rather than fetching implicitly.
Missing history, incomplete parts, wrong bytes and an existing output all fail.
The original successful and failed run evidence is recovered unchanged; this
storage change is not a new test result or a rerun of the native qualification.
