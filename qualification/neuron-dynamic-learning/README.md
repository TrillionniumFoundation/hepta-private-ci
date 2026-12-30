# Neuron dynamic Stem / Organ / Cell qualification

**Research / shadow only.** Nothing in this directory is a signed inference
receipt, durable model authorization, independent NDU result or production
rollout. No weights, datasets, or real target host are bundled. Numerical
library APIs do not replace the current signed owner or durable effect path.

## P0 — physical Encoder (partial, no target-weight execution)

`offline_stem.py` loads *actual* local Hugging Face `AutoModel` weights from
an offline snapshot only after verifying **every file** against a complete
SHA-256 manifest and a 40-character model revision. Its allowlist is
`jhu-clsp/mmBERT-small` and `answerdotai/ModernBERT-base` (not Jina
remote-code models). It encodes the complete joint question/options/state,
rejects silent token/feature truncation, does **one physical forward** over
distinct compatible inputs, and fans out per-Cell Q24 results within the exact
Scope/Principal/Purpose/Generation/Epoch/input group.

`model_worker_stem_shadow.rs` is an **owner-private, test-only research bridge**: Rust
checks the script and manifest hashes, calls the reviewed local script with
stdin JSON, and revalidates every row, identity, Q24 value and exact Rust
content digest. It reports, but cannot cryptographically prove, the backend's
forward count and timing. It is not wired to normal production dispatch, nor
does it authorize any Cell use. It launches a subprocess per batch: this is
**not** the final long-lived/fused production Rust Encoder kernel.

Example (only after manually provisioning/reviewing a local model snapshot):

```sh
python3 qualification/neuron-dynamic-learning/offline_stem.py \
  --manifest /approved/local/manifest.json \
  --requests /approved/local/frozen_cell_requests.json
```

No automatic download, `trust_remote_code`, floating model revision, fake
fallback or unapproved wide feature projection is provided. Jina v5 must use
its distinct reviewed official `encode_query/encode_document` contract before
an equivalent bridge could be approved.

## P1 — true trainable input-dependent Cell Head (implemented in shadow)

`model_worker_dynamic_gate.rs` defines a checked, digest-sealed V3 Q24
low-rank hard-sigmoid gate. Its gate depends on the current input; it cannot
be absorbed into a fixed linear projection. All Cell state/weights remain
private and immutable after selected Worker load. The old V1 request lacks a
Cell principal, so it cannot invoke dynamic Heads; only the scope-fenced
owner-private V2 reference path can pass a Cell identity.

`cell_learning.py` performs real local NumPy gradient updates (not
placeholder predictions), creates exactly same-initialization frozen controls,
and exports Q24 Head tensors in the Rust field order. Exact Python/Rust
SHA-256 artifact and joint-input golden tests are pinned. The primary
preregistered Head tiers are **2K, 8K, 16K**; 64K/262K remain capacity
ablations in the separate original research harness. SGD training output is
not a signed CAS state commit. Grouped future data and real production
no-change predictions are mandatory for any future effect claim.

## P2 — four Organ transfer ablations (shadow)

`organ_transfer.py` fits a frozen Organ direction from earlier source-task
labels, then gives each independent Cell the same initialization, Head
capacity, update count and temporal target split *with/without* that Organ.
Roles: MemoryRead, Predictor, Decision, Value. The source / train / future
groups are disjoint; future labels cannot enter Organ fitting or Head updates.
Negative transfer and transformation cost are explicitly reported. Synthetic
unit tests **do not** qualify positive future utility.

## P3 — production boundary (DENY ALL, incomplete)

Current native snapshots bind Scope, Principal, Purpose, Generation,
Authority Epoch, encoder, tokenizer, preprocessing, normalizer, quantization,
source frontier and complete input digest. Preprocessing and source-frontier
identities are explicit independent fields; they are never inferred from
normalizer, model or input digests. Cross-Scope aliases are rejected. Cache
hashes and unsigned worker observations **never** grant final-use.

Shadow staging uses the bounded `insert_batch_atomic` API. Failure leaves all
cache fields, monotone fences and external-reader charges unchanged. The
private transaction retains the original map until commit, so peak capacity
includes old and new values. An expired replacement that fits a single-entry
insertion can therefore fail an atomic batch. Explicit expiry purging remains
a separate operation, and the batch never silently clears a reader or fence.
The pure dynamic numerical API is public; the reference CPU driver and offline
process bridge remain test-only. Public backend traits are extension contracts,
not permission to invoke managed execution. Outstanding before
any production activation:

* independently signed Artifact CAS load and Head generation migration
* authenticated final-use and effective revocation revalidation
* independently observed signed feature/execution receipts and NDU selection
* durable WAL/checkpoint, restart, fault cuts and CNS generation cutover

These owners exist elsewhere in Hepta; this PR does not silently replace
them or claim that the full loop is integrated.

## P4 — bounded numerical scale probe (not end-to-end)

`scale_probe.py` measures actual CPU *NumPy Head operations* across
64/256/1024/4096 logical Cells × 5/25/100% active × 0/50/90% repeated
synthetic features. It reports observed process RSS, p50/p95/p99,
Head throughput and exact logical tensor bytes. Physical Encoder,
native microbatch, real request queue, WAL/recovery, target CPU/GPU and
cold-wake/full-resident comparison remain **UNMEASURED**.

```sh
python3 -m pip install 'numpy==2.2.6'
python3 -m unittest discover -v -s qualification/neuron-dynamic-learning -p 'test_*.py'
python3 qualification/neuron-dynamic-learning/scale_probe.py --full
```

## Promotion gate

Freeze and retain (1) actual no-change predictions, (2) identical-initialized
untrained Head predictions and (3) trained Head predictions before looking at
future outcomes. Only independent held-out temporal/group/OOD evaluation,
negative transfer, reliability (Brier/ECE), real NDU future utility and
target-host process CPU/RSS/p99/throughput/recovery can select a new Cell.
Evaluator, Selector, Executor and final-use owners must remain separate.
Every artifact in this directory has `DENY_ALL` production authority.

## Source and execution qualification

The current focused workflow retains the original numerical and scoped-reference
selectors and the serde_json/preserve_order joint-input golden. It uses the
repository's original just test command, real codex runtime-helper builder and
source-bound execution recorder. Each native test invocation retains its own
log and fresh JUnit artifact. No original nextest timeout or ignore rule changes.

The static source guard is adapted to the current contract: managed V1/V2
execution stays private, the reference drivers are test-only, and production
batch execution continues through signed final-use admission. The historical
assertion requiring public unsigned V1 calls is not reinstated. Existing
production request digests and signed owner interfaces remain unchanged.

Architecture prospective-merge qualification and the complete platform CI
remain separate requirements on the exact tested source. A focused source-head
result does not qualify a prospective merge, another source, Windows execution,
or a model. These files supply neither pretrained weights nor future outcomes.
Target-native end-to-end CPU/RSS/latency/recovery measurements and independently
validated production ownership are still required before activation.
