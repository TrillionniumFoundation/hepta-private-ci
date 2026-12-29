# Frozen learned gate executed in HIA, then native MEMORY

This stage closes one concrete execution gap in the existing learned-memory experiment. The unchanged three-input learned write gate now executes as a typed HIA Core program compiled to an actual x86-64 ELF export. Each actual gate return selects the existing native HOLD/WRITE operation; every next memory input takes the previous actual native memory return.

## Measured result

| Saved profile | Events per episode | Gate event calls | MEMORY calls | HOLD / WRITE / RESET | Correct selected query payloads |
| --- | ---: | ---: | ---: | --- | --- |
| fresh_overwrite_schedule | 8,258 | 33,032 | 33,036 | 33,007 / 25 / 4 | 4 / 4 |
| fresh_dense_interference | 2,146 | 8,584 | 8,588 | 8,534 / 50 / 4 | 4 / 4 |
| fresh_marker_corruption_negative_control | 2,114 | 8,456 | 8,460 | 8,412 / 44 / 4 | 2 / 4 |

The same 12 archived episodes supply 50,072 gate event calls and 50,084 memory calls. Another 173 separately labelled gate engineering calls cover the declared grid, integer threshold neighbors, and illegal-domain boundaries: 161 accepted and 12 rejected. Six additional invalid Python ABI tuples were rejected before native entry. Total actual native calls: **100,329**, with zero implementation/reference mismatches. All three complete MEMORY request/return byte streams have exactly the same SHA256 as the previous native-memory replay.

The corruption failure is preserved. A write-like corrupted marker can cause this fixed learned gate to overwrite memory incorrectly; a correct native storage implementation does not repair that scientific failure. These are existing selected observations, not a new test population or fresh evidence of statistical generalization.

## Fixed model and complete input contract

Original model SHA256:
`501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4`.

The F32 weights and bias are converted exactly to integers with common denominator 2^23:
W = (26702118, -26718810, 23670186), B = -13607653.
The host converts each raw F32 feature to signed Q24 by exact rational nearest-even rounding. The native gate returns 1 iff
`W0*q0 + W1*q1 + W2*q2 + B*2^24 >= 0`.
Out-of-domain i64 inputs return UINT64_MAX before arithmetic.

Every product/partial sum on |q_i| <= 2^24 has absolute value <= 1521672804892672 < 2^63-1. The input-quantization contribution to real logit error is bounded globally by 38545557/140737488355328, approximately 2.739e-7. The exact rational box proof gives minimum native classification margins of 3.170221316 (write), 5.285856170 (hold), and 3.649772733 (query).

There is no whole-domain equivalence claim to rounded F32 sigmoid >= 0.5. Near zero that floating sigmoid can round to 0.5. Box-wide affine sign preservation is proved, and actual original F32 sigmoid decisions are checked against every archived and native event. [THEORY.md](THEORY.md) contains the derivation and its IEEE assumptions.

## Seals and executable bytes

| Artifact | SHA256 |
| --- | --- |
| Preexecution source/input freeze | 368b17d46ff4da548e070cd29871721d734dc591ad43b8cb9b7ed76d70ee5d19 |
| Exact rational proof | 5b2fa5ebddfb3cbb827432205fdb0434de71b44ff342e9a607495bbef7166bf8 |
| 48-byte input snapshot manifest | 2ceab5b9b7a86ed9a0f0138e80d0b0759dd27d3e2f57b2c3310acd21043804fc |
| Original RESULT.json | 34303d399bbe727798d64131abfb3b94787d13c68ed9188df0ad7a77e0eed2d3 |
| GATE.so, 13,728 bytes | fad0ead3a978233991058f13e99e0a2f3ea939b86dc81ffeca9b30672165e1ba |
| Existing MEMORY.so, 13,720 bytes | 9e81caf14af12cf3666e624ea54d3f936d8f065d1e88ba8cdc6ec18c032052aa |

The fixed compiler is clean commit `321daf28ef230a532f0f382469a9f6fc4f4fa249`, implementation SHA256 `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`. Its source pins, emitted canonical Core, object, text and ELF are included. No independent whole-program machine-refinement theorem is inferred from the mathematical source proof or finite native qualification.

## Costs and attempt accounting

| Phase | Worker wall seconds | Wrapper wall seconds | Child CPU user + system seconds | Maximum RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| Same-stream reconstruction, ROG NumPy 2.1.3 | 1.715348750 | 1.868986523 | 1.795944 | 279,344 |
| Fixed HIA compilation, x230 | 0.338815760 | 0.473668008 | 0.436599 | 22,248 |
| Journaled native qualification, x230 | 5.066031446 | 5.182309568 | 5.124502 | 20,936 |

These times include their recorded host work and are not kernel-only throughput estimates. Recovery transfer and public packaging are separate receipts. There was one prepare, one compile and one qualification attempt, all successful; no automatic retry, new runtime acquisition, package installation, model fitting, or new scientific stream selection occurred. A projection-helper regex correction made before the freeze is retained under `development_drafts/`, together with its correction record. An earlier local execution-host disconnect caused recovery through existing authorized H services and exact published Git blobs; it did not produce an unreported native attempt.

## Public package and restoration

[PUBLIC_FILES.txt](PUBLIC_FILES.txt) is the complete publication list. [public/PUBLIC_MANIFEST.json](public/PUBLIC_MANIFEST.json) maps 50 original evidence files to bounded public pieces. For each logical file, concatenate its `parts` in listed order and apply `gzip.decompress` only when `encoding == "gzip"`. Verify `public.bytes` and `public.sha256`; restore the logical path beneath this evidence directory.

Raw inputs, numeric results, Core, ELF and request/return journals preserve their original bytes. Four process/build JSON receipts project private task/account paths; the manifest records both original and public hashes and exact projection categories. All physical pieces are at most 384,000 bytes, below the 512,000-byte policy. The original numerical RESULT and all frozen input files are directly reproducible from public pieces. The prior learned-memory stage remains immutable, including its historical `native_gate_prediction=false`.

Native code now covers the frozen learned affine threshold and numeric MEMORY update. The host still performs feature decoding/quantization, address and Q12 payload decoding, explicit RESET admission, readout and identity/lineage controls. This stage does not implement a full encoder, native learning, ordinary Agentd integration, general robust memory, or RSI.
