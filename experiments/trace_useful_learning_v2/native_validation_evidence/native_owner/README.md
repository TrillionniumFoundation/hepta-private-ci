# Native ridge adapter and standard artifact owner

This stage connects the existing bounded head fitter to the existing Cell update
and signed learning-artifact owners. It produces a versioned candidate, persists
it through the real owner transaction, and decodes the owner's actual payload
after restart. It does not install a model or grant FinalUse, reward, capture,
evaluation, or independent-usefulness authority.

## Concrete path

1. `CellHeadRidgeLearnerV1::new` captures the actual prior head, immutable numerical
   sufficient statistics, exact Cell definition, normalization, action semantics,
   encoder identity, training objective and prior identity.
2. Existing `propose_cell_update` compares a learner's prepared definition digest
   with the definition currently held by the real `CellPartitionOwnerV1`, then
   invokes the ordinary `CellUpdatePortV1` contract.
3. The native learner solves the existing regularized action-head objective,
   preserves value/uncertainty rows and thresholds, and emits the exact successor
   generation or `NoUpdate`. The returned candidate has `DENY_ALL` authority.
4. `CellRidgeArtifactV1::from_learner` retains the completed candidate and a
   complete canonical V2 parent manifest. The caller prepares an ordinary signed
   `LearningArtifactPublishRequestV1`; this adapter does not create a signer or
   fabricate admission evidence.
5. `publish_cell_ridge_artifact_v1` checks the actual owner's registered parent,
   complete inherited source set and current withdrawal state, then calls the
   existing `LearningArtifactOwnerService::publish` transaction.
6. After reopening the owner, `load_cell_ridge_artifact_v1` opens the real registry
   snapshot and payload descriptors, uses the existing pinned-candidate loader,
   and decodes the actual canonical head bytes. Every `with_head` use checks the
   current signed owner, parent, manifest windows and all declared source
   withdrawals. Any failed check permanently closes that consumer object.

Implementation: `codex-rs/hepta-neuron/src/cell_ridge_update.rs`,
`cell_update.rs`, `head_payload.rs`, and
`codex-rs/hepta-intelligence/src/cell_ridge_artifact.rs`. Tests use the actual
partition, artifact host, signed registry and durable files, rather than a
parallel mock publication service.

## Frozen numerical meaning and resource scope

The fitted objective is the existing sum loss

\[
\sum_i\|Cz_i-y_i\|_2^2+\lambda\|C-C_0\|_F^2,
\]

where the feature vector includes a bias coordinate. The prior is added exactly
once after merging integer moments. The existing fitter uses bounded Cholesky
and Q24 rounding; this stage introduces no backward pass and no new optimizer.
It is a fixed-feature action-head update, not a full-model learning result.
`HeadRidgeFitV1` keeps its original source-generation training contract; the
published successor is a separate head with generation exactly one greater.

The numerical snapshot digest streams the pre-existing canonical moment layout:
contract, sample count, sorted sample identities, Gram matrix and right-hand side.
It avoids allocating a second complete serialized sample-ID array. An independent
fixed-fixture golden checks both the 453-byte canonical length and SHA-256
`a48dfca084c48c2c02ef6ec4b6e1cc149191d9da4acc147d1d57f2fdd8af8d16`.
This digest identifies numerical solver input. It does not prove raw trajectory
origin, Memory Replay permission, honest targets or useful work.

The adapter reports one numerical solve and reserves 1 MiB for bounded numerical
backing storage. This reservation excludes caller-owned statistics, constructor
and input preparation, allocator overhead and process RSS. Hosts requiring an
OS memory or CPU quota must supply one separately. The elapsed interval measures
the fit and candidate construction. It rounds elapsed nanoseconds upward to
microseconds and discards late results. It does not preempt a synchronous solve.

After a validated attempt starts, either the exact outcome or terminal error is
retained in one immutable in-memory slot. Exact retries return that result;
changed requests conflict. Invalid preflight input does not consume a slot.
Dropping the learner drops this in-memory record. Durable retries begin at the
existing artifact-owner transaction, whose checkpoint and acknowledgement
semantics remain authoritative.

## Exact payload, parent and provenance checks

The head payload is the existing `canonical_cell_head_digest_v1` byte preimage.
No JSON wrapper changes its identity: hashing actual payload bytes produces the
head digest. The decoder checks the expected digest, bounded lengths, exact
shape and absence of trailing bytes before constructing a head. The independent
codec fixture pins 181 bytes and SHA-256
`94efe47bfd1fa4324907967f9bb50e0b7c258d86d3b0e6b33fb56b2a89e8346d`.

A parent hash or self-declared provenance is insufficient. The parent V2 manifest
is revalidated, and its canonical manifest digest must equal the actual registry
parent's `support_digest`. Artifact ID, generation, parameter kind, actual prior
payload digest and encoded size must agree. A different canonical manifest
claiming `DatasetIndependent` cannot replace a registered derived parent.
Legacy seeds without this verifiable V2 commitment are rejected.

The child source set is exactly the sorted, deduplicated union of the parent's
declared datasets and the current numerical snapshot. Callers cannot omit prior
sources or append arbitrary extras through this helper. The compatibility pin
binds that union, the parent V2 commitment, the complete update scope and budget,
the exact definition and normalization, and both head identities. The existing
registry requires a stable objective class across parent and child, so the child
inherits the actual parent's objective class. The generation-specific numerical
training contract remains separately bound in the compatibility digest.

The existing V2 limit is **64 distinct dataset inputs**. A 65th distinct inherited
source is rejected by the existing lineage limit. This stage therefore makes no
claim of unbounded online generations. In addition, an eligible registered
parent is not proof that the parent is currently selected or executing; that
requires the separate model-selection and installation owners.

## History, recovery and current use

An exact terminal publication retry returns the historical acknowledgement even
after a later source withdrawal. It does not return a usable model capability.
Fresh publication, cold loading and existing `with_head` use still check the
current withdrawal owner. The tests withdraw an ancestor dataset from an actual
derived parent, block both new cold loading and an existing consumer, and retain
the exact historical acknowledgement.

For an interrupted `Prepared` transaction, the owner has no consumable current
registry view. The helper checks the static parent in the owner's recovery view
and delegates the exact pending operation to the existing authenticated recovery
path. A changed payload is rejected without clearing the recovery fence. This
does not elevate the recovered registry into a current-use capability.

Both parent and child manifest validity windows are checked on current use.
This is a conservative restriction: an expired parent requires an explicitly
admitted lineage transition, even if child bytes remain on disk.

## Validation evidence

`initial_debug_junit.xml` preserves the first full scoped run: UUID
`65710e22-084d-4109-94b3-fbfc11ca4df4`, 435 tests, 434 passed and one existing
frozen HCSN parity test timed out at the repository's unchanged 60-second limit.
The run took 205.824 seconds after compilation. `initial_debug_partial.log`
retains the available live-output tail; the complete testcase inventory is in
the JUnit file. The original failure is not removed by a later control run.

The new owner controls (4), native adapter controls (6), codec controls (2) and
the separately authored native context-filter controls (6) all passed in that
run. Owner controls cover actual successor bytes, signed publication, exact
retry, restart, `Prepared` recovery, parent generation/payload/provenance
rejection, full inherited-source withdrawal, current readback, and historical
acknowledgement after withdrawal. Adapter controls cover a known analytic head,
unchanged non-action parameters, no-update and bias-only outcomes, exact action
semantics, different definitions sharing a bundle, resource rejection, late
completion, terminal numerical errors and immutable retry behavior.

`frozen_source_sha256.json` records the 162 source/configuration files for final
validation on the updated Serde 1.0.230 graph. The source-manifest SHA-256 is
`b3c3b571f70194c0f8095df824672633dc4bf55d3193a1dc5e141b994b4cc09f`.
The final scoped cloud run and separate identical-binary desktop parity control
are recorded independently:

| Execution | Actual result | Retained evidence |
| --- | --- | --- |
| Current cloud suite, excluding the separately measured parity binary | 434 passed in 63.470 s; one binary excluded by explicit filter | `current_cloud_junit.xml`, `current_cloud_test.log` |
| Current cloud parity alone, default local profile | Both attempts reached the unchanged 60 s ceiling; no completed test pass | `current_cloud_parity_junit.xml`, `current_cloud_parity.log` |
| Same current binary on desktop | One complete pass in 19.5113 s, first attempt, no ignored or filtered tests | `desktop_parity_control.json` |

The current binary is SHA-256
`c894702ff920dafba90d476a19f93029a7b7098e16a379994ff24b7cda593960`.
The transfer and remote runner verify the complete compressed image, executable
and every chunk; authoritative process status confirms exit 0 and durable logs.
One initial transfer launch became indeterminate. A separate actual-file check
found that chunk absent; an exact-content exclusive-create reconciliation
restored it before the complete binary check and test. The evidence records
this transport issue separately from numerical test results.

Both models preserve all 1,495 examples and all original numerical assertions.
On desktop, raw and anchored inference took 9.7959 s and 9.7112 s respectively,
with zero argmax disagreements. The cloud's completed raw-model iteration took
55.8226 s. The same-byte comparison demonstrates an execution-environment timing
difference; it does not identify CPU competition as the sole cause and does not
turn the cloud timeout into a pass.

`remote_runner.py` retains the 60-second ceiling and at most two attempts. It
runs the exact test binary directly, not a replacement test implementation or
the complete nextest matrix. The two current cloud commands, under Rust 1.96.0,
the locked graph and unoptimized Cargo test profile, are:

```sh
just test -p codex-hepta-neuron -p codex-hepta-intelligence --locked --test-threads 2 -E 'not binary(=hcsn_qvi_trained_predictions)'
just test -p codex-hepta-neuron -p codex-hepta-intelligence --locked --test-threads 1 -E 'binary(=hcsn_qvi_trained_predictions)' --success-output immediate
```

The evidence supports 434 cloud passes plus one unchanged-binary desktop pass.
It does not support a claim that all 435 tests passed in the cloud runner.

The final command
`just fix -p codex-hepta-neuron -p codex-hepta-intelligence --locked -- -D warnings`
completed with exit 0 in 5 m 23 s; its complete output is `current_fix.log`.
Clippy applied one automatic change to the artifact test file. Every production
source file remains byte-identical to the frozen test input, including the full
parent V2/source-withdrawal path and native context filter. The final 162-file
manifest is `final_source_sha256.json` (SHA-256
`2b8f3278b370a1dfa6e9d5d48ca2084666ea19a6dc545d211e91698130b8593e`).
`just fmt` and `git diff --check` also completed with exit 0. Tests were not
repeated after fix/format, following the repository's explicit instructions.
`validation.json` records commands, results, source identities and evidence
checksums without treating the retained cloud timeout as a pass.

## Remaining end-to-end boundaries

The complete user trajectory-to-live-model chain is still open. The repository
has a real native observed-turn capability and purpose-bound Memory Replay
grants, but this numerical adapter does not establish their binding to every
training row. A numeric snapshot is not a raw-source Replay grant. The existing
objective replay input alone cannot supply per-turn contextual features.

The audited production path still needs an actual text encoder, an admitted
feature/target construction path, independent efficacy qualification, selection
and installation, and source-aware withdrawal handling across those stages.
This adapter neither changes that assessment nor turns a statistical receipt
into activation authority. Neural-state caches must also bind head/encoder
generations and reset or replay after a model change; an old posterior is not
generally a sufficient statistic for new heads.
