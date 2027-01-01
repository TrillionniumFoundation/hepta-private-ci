# One-owner shared Stem data plane: release integration gate

## Consolidation note (2026-12-28)

This design note comes from `feature/stem-canonical-borrowed-view-20261014`,
source commit `1df926462c5b5d0c23567ec3beae0001fcfaa320`. The C0–C7 statuses,
linked proposals and external measurements below record that source revision.

The integrated Rust implementation retains the immutable shared buffer,
borrowed view, access checks, owned conversion and all 15 source tests. It also
retains the current `NeuronFeatureRequestViewV1` representation and explicit
feature-width validation. Tests live in `stem_feature_binding_tests.rs`.
The source review establishes preservation of these behaviors; validation of
the complete integration belongs to the checks for its actual commit.

## Source design

**Status: implementation-only research; NOT an operator acceptance or production authority.**

## Ownership decision

Reuse the existing `StemFeatureRefV1` / `StemAccessContextV1` from
`hepta-infer-core/src/stem_feature_binding.rs` as the canonical typed
feature identity. That contract explicitly carries Principal, Scope, Stem
generation, authority epoch, lease expiration, revocation claim, input digest,
model/tokenizer/preprocessor/projection digests and selected Head requirements.

The `SharedStemQ24BufferV1` in the source revision is only an immutable
`Arc<[i64]>` *storage vehicle*. It does not install a cache service,
authorize a request, register a new final-use owner or supersede the
existing signed authority pipeline. Its constructor checks bounded Q24
content against the source descriptor; the descriptor itself remains
unverified until authenticated independently.

Do **not** deploy the simplified independent Snapshot authority tuple in
#1918 as a second source of access permissions. The borrow/view storage
optimization must eventually converge into this single, richer contract.

## Hot path and exact efficiency hypothesis

1. Independently authenticated Encoder owner resolves source and weights.
2. Q24 vector (1–512 dimensions) is checked exactly once against the source
   feature digest when constructing the immutable buffer. The frozen Encoder
   pipeline digest and source FeatureRef identity digest are also computed once
   and retained privately alongside the Arc. The safe Rust API does not expose
   mutable access to the source descriptor or feature allocation.
3. Multiple compatible Cell Heads call `borrow_for_head`, each with freshly
   resolved owner claims. Principal, Scope, epoch, generation, lease expiry,
   revocation and selected Head compatibility remain checked on *each call*.
4. Only the immutable-buffer path may skip rehashing Q24 contents and
   rebuilding the frozen Pipeline/FeatureRef identity digests, because all
   three were checked or derived at construction from the same private source.
   The ordinary `borrow_stem_feature_request_v1` path for potentially mutable
   borrowed slices **always** hashes actual Q24 bytes and recomputes source
   identities on each use.
5. The immutable buffer's `materialize_owned_for_head` revalidates the
   supplied current Principal/Scope/Epoch/Lease/Revocation/Head claims and
   then allocates the **one Vec required** by existing V1 serialization,
   without rehashing its immutable bytes. For an arbitrary caller-held
   borrowed view, `materialize_owned_after_refresh` independently rehashes
   before producing owned V1. Both retain identical V1 request/digest bytes.
   No end-to-end zero-copy or latency claim follows.
6. A separate independently signed Final-use / Worker / runtime dispatch
   receipt is required at the actual execution boundary. An Arc, feature
   digest, or caller-supplied `StemAccessContextV1` is not evidence of
   issuer custody, revocation freshness or permission to execute.

For `C` Cell Heads seeing one identical `D`-dimensional frozen feature,
when each Head uses the immutable-buffer borrow or owned-materialization
path, the expected input-content hashing work changes from approximately
`O(C * D)` in repeated direct slice validation to `O(D)` for the single
immutable-buffer construction. The Pipeline and FeatureRef digests are also
computed once rather than C times. Source/Head compatibility checks remain
mandatory per Cell. **This is an algorithmic cost claim only**:
the implementation still performs `O(C)` authorization-claim/Head checks,
digest construction, selected Head work and downstream execution. Actual
p95/p99 throughput and RSS savings have NOT been measured.

## Explicit integration and acceptance sequence

| Gate | Required receipt | Status in source revision |
| --- | --- | --- |
| C0 | Same SHA rustfmt, Cargo check/test, strict Clippy for core and reverse consumers | OPEN |
| C1 | Compile and compare owned V1 replay/digest against borrowed view for bounded 1/384/512D features and all terminal statuses | OPEN |
| C2 | Independent trust owner attests Principal/Scope/Epoch/Lease/Generation/Revocation and signed final-use on dispatch | OPEN |
| C3 | Reconcile #1918 buffer into the single Stem API; **do not combine two authorizers** | OPEN |
| C4 | Rebase isolated #1958 Worker Vec-move onto the more mature Worker Bridge/Artifact CAS implementation, retaining all other security checks | OPEN |
| C5 | Count actual Encoder forward calls/rows, feature hashing passes, Vec allocations, Q24 checkpoint/WAL costs and backend microbatch execution | OPEN |
| C6 | Target-host 64/256/1024/4096 Cell p50/p95/p99, CPU/GPU/RSS and restart/lease/revoke/CAS/CNS fault-recovery | OPEN |
| C7 | Real frozen 421M/No-change vs mmBERT-small/Granite/ModernBERT on identical approved tasks, training compute and future NDU | OPEN |

Suggested Rust gate commands, run at the **exact candidate source commit**
with the repository's locked toolchain and verified dependencies:

```sh
just test --locked -p codex-hepta-infer-core
just test --locked -p codex-hepta-infer-worker-host
cargo clippy --locked --manifest-path codex-rs/Cargo.toml \
  -p codex-hepta-infer-core -p codex-hepta-infer-worker-host \
  --all-targets -- -D warnings
cargo fmt --manifest-path codex-rs/Cargo.toml --all -- --check
```

CI success for another branch/commit cannot be carried over to this
commit. No synthetic fixture or self-reported digest upgrades these gates.

## Reproducibility note: logical Cell count is not real load

The additional 4,096-Head unit test in the source revision checks only repeated
borrowed references against one immutable Q24 buffer, a stable FeatureRef
digest and DENY_ALL. It deliberately does **not** start 4,096 processes,
run 4,096 encoders, authenticate 4,096 grants, use a production worker or
measure tail latency. Actual resource and failure-recovery evidence is
still required for all E4 load points.

## External evidence boundary

The completed public mmBERT-small GitHub study from run
`38546717991` (source `4133d6ac5bd3f8d4200c56fffb09e6aba004a084`)
is useful for confirming that an actual pretrained Encoder and multiple
trainable Heads have been run on public AG News records. Its 32-case local
parent_no_change control scored 26/32, versus the gated Head's 22/32.
These remain public **research** measurements, not a deployed no-change
or matched-compute causal experiment and not a production admission.
