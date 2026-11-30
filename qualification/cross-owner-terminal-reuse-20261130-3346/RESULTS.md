# Cross-owner immutable terminal-cell reuse

## Scope and dependency boundary

This draft adds nine Agentd source files or changes to the exact Memory-layer parent 6d36b5305bcf3afe24b6096cbcc962bbd5575a6e (#7541). That parent includes Ledger current-evidence #7526 and Artifact current-view #7538, and still has the original f01e native owner model implementation.

The new CrossOwnerTerminalPreviewV1 is a distinct read-only type. This draft does not claim that the production native actor has already consumed a cross-owner preview. The separate c3b6289468df220f76e9f46b3b66959f4eacbc09 native model ownership repair was overlaid in an explicitly recorded combination gate, but its three source files are not silently added to this nine-source PR. A later ancestor integration must verify the exact combined source manifest and run its required gate.

Source scope: **9 files, 2844 added / 0 removed lines** by the archived Python diff, including **902 production additions / 0 removals**. **16 evidence files** are counted separately. Actual Git numstat is checked at publication.

The three new production modules are 416, 350 and 122 lines. Existing shared_terminal_cell.rs gains only a crate-visible getter for the complete original dataset receipt. The full test fixture modules at 572 and 550 lines exceed the soft 500-line guide; they retain linked real-owner and sealed-evaluator construction without introducing new public helper APIs. This coherent authorization contract and its real-component controls exceed the soft 800-added-line guide; source and evidence counts remain separate.

## What was missing

The original shared terminal candidate correctly pins its training consumer, workspace, Replay purpose, dataset and source certificate lineage. Directly replacing that original consumer with B would weaken provenance. An independent recipient needs a separate current authorization and evidence relation rather than a modified A receipt.

The new namespaced signed relation preserves A's immutable candidate and training provenance and binds them to B's separately owner-read Replay use, exact published bytes, the actual Artifact owner's storage/trust identity, a sealed product qualification and opaque independent selection.

No source grant, signing key, trust root, evaluator, selector, effect authority, FinalUse token or useful-work settlement is created.

## Authorization and identity checks

The trusted host composition supplies B's expected consumer/workspace, expected selector identity, actual B evaluation Ledger owner, actual A training Ledger owner, existing Replay host and actual Artifact owner. These authorities are separate from the untrusted request. The prepared reuse object retains exact owner Arc identities; a later caller cannot substitute an identically shaped but different owner.

The request retains the original opaque candidate, the complete original DatasetSnapshotReceiptV3, original owner-produced source use, all signed Decision-to-Replay bindings, exact publication request, actual B evaluation dataset, sealed qualification, opaque selection and the new relation's signatures.

Validation covers:

- Complete original training receipt equality, current active dataset projection, exact original decision records/events and distinct decision-support versus Replay-source commitments.
- Original publication ACK, original model bytes and manifest, current same-owner storage/trust/head/eligible manifest, and current training-dataset withdrawal frontier. Historical ACK remains a fact after withdrawal; it does not grant current reuse.
- A separate current B policy revision for the same underlying source support and Replay parameter scope. B's artifact consumer must be B's configured consumer. Revoking A's consumer-specific grant does not automatically erase B's independently authorized grant; revoking B or withdrawing the underlying source does close B's current use.
- Exact candidate/objective/generation/artifact identity across the sealed qualification and opaque selection, and revalidation of the real B evaluation dataset against its current Ledger. A correction closes reuse even while an old selection token by itself remains within its time window.
- Existing A producer, B producer, evaluator and configured selector signatures. Cross-domain producer identity includes principal, key, credential-chain, scope, authority epoch and controller. Independent role separation uses the real B owner verifier.

The relation binds a nonempty FinalUseBinding, including B subject, destination, request, scope and payload commitments. That binding is a future obligation only. Constructing, preparing, loading or predicting never issues FinalUse authority.

## Current-use boundary

All Memory awaits occur before synchronous Ledger writer locks. The two existing owners are acquired in a process-stable total order; using one Arc as both time-domain owners is rejected. No second writer is opened.

The actual host clock is sampled after both writer locks are held. A uses native Unix milliseconds and the existing evaluation owner uses Unix microseconds from the same full-resolution SystemTime sample. The implementation does not floor milliseconds and multiply them back into fabricated microseconds.

After signatures and current-store work, a fresh final sample rechecks original retained source certificates and new relation certificates against the actual current owner verifiers, the current selection, original dataset producer credential windows, observed B grant/source time window, original manifest lifetime, Artifact current head/signer authority and current dataset withdrawal state. The original dataset freeze SignedLearningEvidence object is not present in DatasetSnapshotReceiptV3; this adapter does not claim to revalidate that absent object's original signature window. It does verify the retained full receipt/current dataset projection and producer credentials.

A bounded read-only consumer executes under those same two writer locks. The Artifact owner is borrowed directly and cannot be replaced by a caller-chosen verifier. File reads and payload decoding are followed by another current-use check.

Memory policy revocation is not atomic with a later operation in another database. A revocation between the owner read and the synchronous consume remains an open cross-store fence problem. Repeated reads and real clock sampling do not turn it into a distributed transaction. No Mutex is held across await.

## Payload and cache behavior

The preview loads the actual owner-pinned registry and payload file handles. It verifies complete bytes against the exact original immutable artifact, then decodes using the bound artifact/dataset/objective/profile/generation identities. There is no in-memory candidate payload fallback.

Prediction takes the revalidation cache before the first await. Cancellation or any failed current-use check leaves the preview unavailable; a later call cannot revive it. Successful predictions remain DENY_ALL. The adapter neither dispatches a tool nor adopts an effectful policy.

This path deliberately performs conservative current validation. No concurrent serving throughput, neural-circuit scaling, cross-host scheduling, foundation-model capability or training-speed result is established by these tests.

## Actual qualification epochs

| Epoch | Actual command exit | Actual recorded summary |
|---|---:|---|
| check-v1 | 0 | Compile/launcher result; see original archived log |
| check-v2 | 0 | Compile/launcher result; see original archived log |
| tests-v1 | 101 | error: no such command: `nextest` |
| tests-v2 | 100 | Starting 6 tests across 1 binary (227 tests skipped); Summary [   0.361s] 6 tests run: 0 passed, 6 failed, 227 skipped |
| tests-v3 | 100 | Starting 6 tests across 1 binary (227 tests skipped); Summary [   0.960s] 6 tests run: 0 passed, 6 failed, 227 skipped |
| tests-v4 | 100 | Starting 6 tests across 1 binary (227 tests skipped); Summary [   2.050s] 6 tests run: 0 passed, 6 failed, 227 skipped |
| cross-owner-v5 | 100 | Starting 8 tests across 1 binary (227 tests skipped); Summary [   3.594s] 8 tests run: 0 passed, 8 failed, 227 skipped |
| cross-owner-v6 | 0 | Starting 8 tests across 1 binary (227 tests skipped); Summary [   2.548s] 8 tests run: 8 passed, 227 skipped |
| cross-owner+c3b-v7 | 0 | Starting 16 tests across 1 binary (219 tests skipped); Summary [   2.988s] 16 tests run: 16 passed, 219 skipped |


All unsuccessful phases and their retained inputs/logs remain in the lossless archive. Early fixture failures were not relabeled as success.

The final synthetic evaluation fixture uses a fixed 4096 rows, below the unchanged temporal evaluation cap of 16384. Its balanced synthetic actions and deterministic candidate/baseline probabilities deliberately construct an eligible positive control. The original alpha, importance-weight limit, superiority and safety thresholds are unchanged. The failed 32768-row phase hit the real Temporal(ResourceLimit) gate; it is retained separately.

In the combined v7 run, the real evaluator printed these Q32 intervals for that synthetic control:

| Metric | Raw Q32 lower | Raw Q32 upper | Decimal interval |
|---|---:|---:|---|
| Candidate | 2628153680 | 4888039088 | [0.6119147129356861, 1.1380852870643139] |
| Baseline | -593071792 | 1666813616 | [-0.1380852870643139, 0.3880852870643139] |

The unbounded conservative interval endpoints are preserved as emitted. This is a fixture qualification, not a measured improvement of the trained model and not an independent user's holdout result. Keys, grants, outcomes, timing attestations and rows are explicit synthetic inputs to real implementations.

### Eight cross-owner controls

1. Two actual owners reuse the immutable published model under separate grants; A's old entry still rejects B, A-grant revocation does not revoke B's distinct grant, and actual B revocation closes B use.
2. Valid signatures cannot substitute model, original dataset receipt, publication or evaluation identities.
3. Separate millisecond/microsecond evidence windows, expiry and cross-trust signature substitution fail closed.
4. File-backed pinning rejects changed bytes without candidate fallback.
5. Trusted recipient owner, selector and workspace identities remain pinned, and a failed cache cannot revive.
6. Corrected B evaluation closes reuse even while selection alone remains time-valid.
7. Final synchronous owner checks resample real time after elapsed work.
8. Current training-dataset withdrawal blocks reuse even when B's grant, the independent selection and original historical ACK are still available.

### Native combination and final cleanup

v6 ran the new eight cases on the original f01e native owner context plus the published authorization layers: 8 passed, 227 filtered, exact twenty-source identity unchanged. Scoped just fix exited 0; it removed unused imports in two test files and its two unrelated baseline proposals were preserved and restored. Canonical just fmt exited 0 in the exact nine-source/configuration projection. Tested and formatted hashes are separate.

v7 then overlaid the exact three c3b native owner sources on those frozen nine files and the eleven published authorization dependencies. One real command executed 16 cases (eight cross-owner and eight native): 16 passed, 219 filtered. All twenty-three source identities were unchanged during execution. Original clippy.toml with explicit -D clippy::await_holding_invalid_type also exited 0.

v8 removed only one remaining unused test-only Signer import. The final test file hash is 668b3dd9d74060901c08e82ad9d57e879a39b56cb7e25019cdb3fe63783b9211. Production code and test assertions are unchanged. Actual clippy with both -D clippy::await_holding_invalid_type and -D unused_imports exited 0; canonical just fmt exited 0 with no changes. The sixteen behavioral cases were not rerun after this import-only cleanup. The exact v7 and final twenty-three-source manifests are both retained.

## Remaining work

The next implementation layer must connect this preview to the existing sole runtime owner's bounded messages and opaque model slots, using trusted bootstrap recipient configuration. It must preserve B's provenance in a distinct reply and repeat native admission at the final synchronous consume. It must not create an extra Ledger or Artifact owner.

External trusted compositions still need actual owner-issued Replay grants and already authorized producer/evaluator/selector signatures. No fixture supplies those production permissions. Cross-store instantaneous revocation, independent real-user useful-learning evidence, actual B FinalUse, adoption/effect execution, cross-host transport and chain settlement remain open.
