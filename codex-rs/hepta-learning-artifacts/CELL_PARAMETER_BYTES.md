# Declared Cell parameter byte loading

`load_cell_parameter_bytes_v1` reads the existing `CellParameterBundleV1`'s
three declared byte components as one bounded result. It accepts the original
typed bundle, an independently retained bundle pin, already-open files named
`shared_base`, `adapter` and `head`, and a total logical-payload-byte limit.

This is a byte-loading interface. It does not decode a tensor format or a model
topology from a digest, and it does not add publication, current selection,
activation, model execution or use authority. The existing bundle owner and
its compare-and-swap records are unchanged.

## Operation and result

The loader validates the complete original bundle and matches its external pin.
The bundle's existing validator requires the manifest to contain exactly its
base, adapter and head references, including each reference's identity, content
pin, manifest/compatibility pins and declared byte length. The new loader then
checks every length and their checked sum before any payload read or allocation.
Each component is limited to 64 MiB. The caller may set a lower total limit.
These are logical payload limits; vector capacity, metadata and allocator
overhead are additional.

Each named file is read using the existing `storage::read_bounded` implementation:
regular-file verification, a shared nonblocking file lock, seek to offset zero,
and exact-length checks before and after the read. The complete returned bytes
must match the component's existing content pin. Storage errors keep their
original variants through `CellParameterBytesErrorV1::Storage`.

Only all-three success constructs `LoadedCellParameterBytesV1`. Its fields are
private. It owns the three byte vectors and borrows the same immutable bundle
for the result's lifetime. Its read-only accessors are `bundle`, `shared_base`,
`adapter` and `head`. A later file mutation does not change the already-owned
bytes. No component success callback or partial-result handle is exposed.

File capabilities are consumed. A failure in the final component can follow
successful earlier reads and change shared file offsets. This API does not
promise transactionally invisible reads, interruptible kernel I/O, a wall-time
deadline, future storage availability or freshness of a cached authorization.
The host is responsible for granting file access, retaining the expected pin
independently, maintaining the source discipline and deciding current use.

## Relationship to other contracts

`CellParameterBundleV1` supplies a real inventory of these three artifacts. It
does not itself contain all named tensors, their layout decoder, the complete
model topology or every runtime/environment dependency. Compatibility and
manifest digests remain opaque here. A complete model loader must separately
have the actual model-specific inventory, decoder and composition contract.

The PFT shard manifest and `load_pft_parameter_shards_v1` remain a separate
existing contract. This change neither introduces a second PFT protocol nor
alters its owner/layout or publication behavior. Chain's CTS1/TCD1 dense tensor
snapshot interfaces are likewise unchanged. A transport may supply authorized
file capabilities to the host, but no Chain-to-Hepta production adapter is
installed by this helper.

The retained historical 598-byte canonical JSON affine head is still one small
component. These tests do not fabricate a base/adapter around it, import it as a
current model, or reinterpret it as a complete model release. The prior actual
two-host TCP timeout is a separate retained negative result.

## Actual functional qualification

The first ordinary gate used fixed parent
`d647eb3333f1a248d1e54ed06e41b260165320fa`. The complete artifact crate and
`AGENTS.md` were verified unchanged from interface-review parent
`2145c3dda597d676277f1d20376c342c40ed0254`. It used an independent ROG checkout
and target, with the original sparse selection recorded, under a requested
2-CPU, 16-GiB, 1800-second runtime envelope. There was no model service or
network experiment.

The repository's `just fmt` and `just fix -p codex-hepta-learning-artifacts`
completed before source freezing. The change surface was exactly the new
loader module, its sibling tests and the five-line export/module addition in
`lib.rs`. One `just test` invocation then ran:

```text
just test -p codex-hepta-learning-artifacts --lib --locked \
  -E 'test(cell_parameter_bytes::tests::) | test(cell_parameter_bundle::tests::)' \
  --test-threads 1
```

The native result was 16 passed: seven new real-file byte-loading cases and nine
existing bundle metadata/owner cases. The other 183 tests in the binary were
excluded by the fixed filter. The gate completed with exit code zero; its output
was complete and durable, and it was neither cancelled nor timed out. The
existing unused `imbl` patch warning is retained. This is not a claim of a
warnings-free strict dependency build or full-workspace CI.

The new cases cover complete owned-byte loading, the external pin before reads,
the total limit before reads, the last component's fixed cap before reads,
the final component's length failure without a partial result, a valid new
metadata generation paired with an old head file, and interchanged named
file roles. The version-mixing test also verifies that the metadata owner's
records and head remain unchanged. Its local fixture owner is not a live
Neuron/runtime owner or a deployment authority.

The immutable native receipt, exact source identities, command logs and scope
limits are recorded in
`qualification/cell-parameter-bytes-20261221-518996/native-functional-gate.json`.
No source formatting or test rerun followed the qualified test invocation.
