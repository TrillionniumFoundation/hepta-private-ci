# Native typed raw arrays: the complete 408-array cold capsule

The new public hepta-neuron API owns every original array byte in a bounded,
immutable bundle. Its index retains each name, dtype, shape, offset, byte count
and raw SHA256. It provides directly consumable typed byte slices. FP64 values
are checked for finiteness but are not cast, quantized, clipped or normalized.
Scalar arrays, little-endian integer ticks and canonical bool bytes are supported.
Sorted unique names, checked shape multiplication, consecutive nonoverlapping
spans, complete payload coverage and a 64 MiB payload ceiling are enforced.

The real input to this stage is the **twelve-context, 408-array cold capsule**
recovered from `cold_dynamics_complete_v1.tar.gz`. Its original arrays.npz digest
is `0d47bd223db9939e63cabd47a655bbf6b3769a6e7ec6ab4343b6cbf08b02e706`.
`export_raw_arrays.py` reads the existing NPZ once and emits original C-order
bytes and a lossless typed index. Independent NumPy reconstruction compared all
408 shapes, dtypes and raw bytes against that same original NPZ. It performed
no continuation, training or new scientific evaluation.

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| Typed INDEX.json | 74,218 | `54ab98e967f3bbd9be9f448d1ff07d46c2e973af9979ec350eec59a237ddfe6f` |
| Complete ARRAYS.bin | 625,792 | `3788d9ea7811e49fa7274d3a91cc4cf4a23b1af102d8a049515d15e1a917ae16` |

After exact-byte transfer, the compiled Rust `raw_array_bridge` consumed this
entire payload, checked every array's declared raw SHA and shape/dtype boundaries,
and returned 408 arrays / 625,792 bytes. Its native bundle digest is
`46b96365f3762f4007ce2210719e6685c869967a1baefeefa80bfdeb90610534`.
The original durable job is `1a254677fd0-e37d-1adc7`.

Validation used `just test -p codex-hepta-neuron`: **447 passed, 0 skipped**,
35.113541876198724 s including build and 11.466 s test execution. The actual
native bridge command exited 0 in 7.878939002053812 s, including Cargo/cache-lock
waits and startup. Then scoped `just fix` passed in 29.434186679078266 s and
joint `just fmt` job `1a2546b9dbb-e37d-1ae14` completed successfully. Final files
were SHA-verified on readback; tests were not repeated after fix/fmt in this phase.
Source pins, test/build receipts and bridge stdout are retained in
`evidence_v1/native_raw_arrays/`.

Raw export and the native raw-array bridge execute **zero research continuation
steps, kernels or fits**. The existing Rust regression suite still runs its
normal mechanism tests; its measured compute time is retained separately.

This stage must not be confused with the earlier eight-context coordinate
adapter's **264 state arrays + 48 readout arrays** and 12-step continuation.
Nor is it the next complete-checkpoint fixture, which selects **one original
32-array HCSN context** without numerical updates. These are different rosters
and different acceptance questions.

The bundle's source digest and a caller-supplied pin prove neither derivation
nor current authority alone. Here derivation is supported by the independent
original-NPZ comparison, exact transfer hashes and retained producer source.
Results remain **UNANCHORED**. The subsequent complete-checkpoint boundary must
also bind the original CONTRACT/NPZ/MANIFEST/ANCHOR, check every raw array against
the contract roster, and retain external source-owner admission. This transport
does not turn failed utility gates into adoption or prove agentd consumption.
