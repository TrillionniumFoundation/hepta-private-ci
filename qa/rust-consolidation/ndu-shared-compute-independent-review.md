# Independent review of the NDU computation extraction

Reviewed commit: `c43742b9913bbb37e2539088e12511b37b8339d9`.
Review/fix base: `7cf643bd6f1a636e4773b48a3439d5b8c4df874a`.

## Concrete omission fixed

`hepta-neuron/src/shared_encoder_runtime_fence_tests.rs` still accessed
`SharedEncoderOwnerV1::driver` after that private field moved into
`hepta-encoder-core`. The original test module is now outside the field's crate,
so these accesses would fail Rust privacy checking.

The fixture now records the real driver request in a shared test-owned
`Arc<Mutex<Option<SharedEncoderRequestV1>>>`. The owner still owns the driver and
no production accessor or mutable driver exposure is added. All four existing
runtime fence tests and their original assertions are retained: exact driver
request identity, misbound output refusal, changed-coordinate rejection before
dispatch, and acceptance of distinct private Cell state. The expected artifact
identity is taken from the original runtime fixture declaration.

## Extraction findings

The nine extracted files other than `shared_encoder.rs` have identical
implementation bodies after excluding test registration, visibility keywords,
and whitespace. This was checked against the parent of the reviewed commit for
`world_model`, `joint_world_model`, `joint_entropic`, `joint_action_table`,
`work_control`, `f32_q24_input`, `multimodal_stem`,
`multimodal_shared_encoder`, and `multimodal_f32_input`.

The `shared_encoder.rs` diff was reviewed separately. The runtime projection
copies generation, encoder, tokenizer, preprocessor, normalization,
quantization, and input width. The old digest domain, byte ordering, digest
checks, width checks, driver artifact identity and generation fences remain.
The runtime config is projected once before creating the shared owner; the
subsequent digest call receives that data-only value. The original immutable
feature allocation is still shared, with its clone now available through a
read-only public method rather than test access to private fields.

The copied Bellman `push_id` helper preserves the original length prefix and
byte append sequence. WorkControl duration limits, operation budget,
cancellation ordering, and `Instant` deadline checks are unchanged. The pure
outputs retain their original authority posture; no ledger, signer or effect
grant was introduced. Old Neuron and Bellman facades reexport the actual moved
types rather than defining incompatible copies. Original test module paths
remain registered.

Both new core manifests have `codex-hepta-types` as their only normal
dependency, with no build or development dependency. No additional direct
Neuron/Bellman owner import was found in the NDU active source changes.

## Validation

The Cell/Codex boundary checker passed for nine owners. Its sixteen Python
regressions passed. The fix passes `git diff --check`; these results do not
establish Rust compilation success.

The targeted Rust command could not execute on this cloud host because `just`
is absent (exit 127). Run on the capable validation host:

```sh
just test -p codex-hepta-neuron --lib -E 'test(shared_encoder::runtime_fence_tests::)'
```

The combined candidate still requires the original Neuron/Bellman/NDU native
tests, locked Cargo metadata, formatting, Clippy, and Bazel lock verification
already tracked by the integration owner.
