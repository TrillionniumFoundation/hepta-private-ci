# Fixed HCSNPD01 parameter partition and native reconstruction

This adapter partitions the existing 10,664-byte HCSNPD01 PenDigits model into
one shared component and 24 cell components, reconstructs its exact original
image, and invokes the unchanged native decoder. Its first native qualification
passed 19 selected tests: eight new partition tests and the 11 unchanged model
and bounded-file-loader tests. All eight original input rows produced identical
direct/reconstructed f32 bit patterns, classes and spike counts.

The source parent is `8f02921ee7593313dc5dadc42171668924626543`. Separate Python
partition research and its single local execution are retained at
`1f15243283b0e26380b466642b73bb41bd0153e0`, on
`research/hcsn-parameter-partition-20261222-518996`. Its four descriptive float64
logit differences above 0.003 remain unchanged. This Rust qualification does not
change that tolerance or treat the Python observer as a native predictor.

## Actual format and API

This is the repository's trained, retained fixed backend for eight-point
PenDigits inputs, with 24 cells and ten classes. Original model SHA256 is
`2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`.
The 500-byte eight-row fixture SHA256 is
`284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10`.
Those files, `HcsnPenPhaseV1::load`, `predict`, their existing tests and the
original Cargo configuration are unchanged.

The shared component retains the magic, normalization fields, phase table and
intercepts (8,264 bytes). Each cell contains two embedding words, a bias, two
gains, ten mean-feature and ten terminal-feature readout words (100 bytes).
The logical total is exactly `8264 + 24 * 100 = 10664`.

The canonical JSON schema is the already executed
`hepta.hcsn-pen-phase.parameter-partition.v1`. It binds one shared component,
24 ordered cells, exact sizes/byte identities and the full model identity.
The actual retained model's 2,682-byte manifest matches the prior Python result:
SHA256 `fbfc90b17cd77db1c8b2c4788ccb60eea4faffb826465a7e08be8702361850f2`.
These pins identify bytes; they grant no model-owner or adoption authority.

- `HcsnPenParameterPartitionV1::from_model` validates through the original
  decoder and returns privately held manifest/component bytes with read-only
  accessors. It creates no storage service.
- `assemble_hcsn_pen_phase_v1` takes independent manifest/model pins, a logical
  byte budget and a caller-provided fetch callback. It returns complete checked
  bytes and fetches each distinct component at most once.
- `HcsnPenPartitionErrorV1::Model` preserves the original native decoder error.
- `HcsnPenPartitionFetchErrorV1<E>::Fetch(E)` preserves the callback's original
  error, without retry or partial success.

`HcsnPenPhaseV1::load_partition` uses the same assembler and original decoder.
The returned model is fully owned, so component storage can be released. The
adapter performs no model arithmetic or parameter averaging. Reconstruction
restores the original field-major image and the original f32 readout order.

## Bounds and failures

Manifest bytes are limited to 8,192. Typed/canonical metadata rejects unknown or
duplicate fields, wrong dimensions/indices, invalid encodings and noncanonical
JSON. Checked logical summation and the caller budget precede every fetch and
the model-buffer allocation. Deduplication never lowers that logical budget.
Every component's exact length and bytes are checked, followed by the independent
whole-model pin. The original decoder continues to reject invalid model fields.
A missing, short, trailing or altered last component returns no partial image.

Accepted cached components total at most 10,664 bytes plus the 10,664-byte output
buffer and bounded metadata. This is not an RSS bound on allocations made inside
the callback. The caller retains responsibility for file/network access,
authorization, locks, deadlines and I/O limits. Earlier callback/cache side
effects are not rolled back by a later error.

## Recorded native qualification

ROG job `1a29d490fdb-d253-979c` completed successfully without cancellation or
timeout, using an isolated checkout/target and the normal 2 CPU / 16 GiB /
1,800-second envelope. Original sparse patterns, shared Git-object dependencies,
Cargo configuration, toolchain and resource observations are retained. No other
task's source object store or target was written or copied.

The sequence was `just fmt`, normal scoped
`just fix -p codex-hepta-neuron --no-deps --locked`, exact three-path source freeze,
then one invocation:

```text
just test -p codex-hepta-neuron --test hcsn_pen_partition --test hcsn_pen_phase --locked --test-threads 1 --success-output immediate
```

All 19 tests passed. No formatter, fixer or test was rerun afterward. The original
unused `imbl` patch warning remains in the logs. Nextest prints successful child
stdout in its own stderr: the eight already-computed bit arrays are therefore in
`19-hcsn-partition-and-original-tests.stderr`. The unchanged original regression
also reports `frozen raw rows=8 scalar max_logit_abs=0`.

New tests cover the independent field-word oracle and every byte exactly once,
Python manifest interoperability, exact reconstruction/owned predictions,
pre-fetch pin/metadata/budget refusal, final-component failures, deduplication
without reducing the budget, whole-model pin enforcement and original decoder
rejection. Synthetic re-pinned negatives are not additional trained versions.

The original archive is
`qualification/hcsn_parameter_partition_native_20261222_518996/native-gate-v1.tar.gz`:
45,283 bytes, SHA256
`6c37f5562dffa22adf490da51e78c4182c7eb172564606dcfaa21e424493bc22`.
It has 55 regular members, including 54 indexed files and all 40 streams from 20
commands, original fixtures, installation bytes and final qualified Rust source.
The adjacent runtime projection omits only the internal launch nonce from its
authoritative status; original private receipts are retained.

## Scope

This qualifies local partition/reassembly and native equivalence for this actual
fixed backend. It does not establish current production ownership, a complete
shared-base/adapter/head bundle, arbitrary Cell topology, a complete LLM, dynamic
adoption, live P2P availability or throughput improvement. Earlier two-host
connection failures and cloud authentication blockers remain separate evidence.
