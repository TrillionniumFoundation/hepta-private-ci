# Leased316 six-group HOST candidate

## Decision

The unchanged leased316 model can obtain its eleven logical dense results from six physical groups. Preserving each row's original FP32 operation order produced zero bit mismatches across 595,392 compared state, feature and head values in 1,344 executed HOST events. This qualifies scheduling and packing on the fixed fixtures. It does not qualify an installed accelerator backend, HMX utilization, or a speedup.

The direct built-in FLOAT16 FullyConnected proposal is rejected for runtime adoption under the existing numerical gate. Every tested lower-precision construction had trajectory violations. A separate output-representation check found 390,767 original dense values for which no single unscaled binary16 output satisfies the original tolerance. This rejects that particular representation; it does not prove that all mixed-precision or integer constructions are impossible.

All work was HOST-only. Frozen 027, production owner/JNI code, phone state and Git refs were unchanged. No cloud training allocation was opened. No model weights were trained or edited here. The evidence identities and raw result lineage are in the accompanying decision file.

## Six causal groups

| Group | Original logical slots | Packed rows | Input columns |
|---|---:|---:|---:|
| 0 | 0 | 64 | 32 |
| 1 | 1, 2, 3 | 192 | 64 |
| 2 | 4 | 64 | 64 |
| 3 | 5, 6, 7 | 192 | 64 |
| 4 | 8 | 64 | 64 |
| 5 | 9, 10 | 56 | 71 |

The three projections in slots 1–3 share the same normalized input. Slots 5–7 do likewise. Both heads share the same 71 features. Slots 4 and 8 follow their respective state-update barriers and remain separate. The candidate packs rows inside these groups; it never batches future time steps or crosses a first-passage/reset barrier.

There are 38,792 multiply-accumulate pairs per event. Grouping reduces eleven submissions to six, or 45.45%, while preserving arithmetic count. That is a submission-count result, not a latency prediction. These are small batch-one matrices; published NPU peak throughput does not establish performance on this workload.

The unchanged `lsq_model.c` is SHA256 `a17a5510e4d108b4374376cb2e1a68244c7feb9392f2ef5b6d5bece79993327d`; its unchanged parameter source is `992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c`. Each strict FP32 packed row starts with positive zero, multiplies and adds in ascending column order, and adds bias last. Rows share no reduction. Thus each successful finite dense result is identical, and the unchanged deterministic state function receives identical arguments at the next causal barrier. Induction over the six barriers gives successful-execution equivalence. The fixed fixture confirms it; neither scheduling time nor asynchronous retirement timing is claimed identical.

First-passage/reset calculations, normalization, 316 F64 state values, physical time, cursor and receipts remain in the original model function. Those operations retain the present CPU implementation; this is not an all-NPU model claim.

`grouped_dense.c` checks increasing event identity, original deadline, logical slot order, a caller-supplied current-owner predicate, finite input/output and bit-identical inputs for cached slices. It rechecks admission after execution and before later slice reads. Refusal retires the candidate. The production registry, thread ownership, artifact pins, drainage and cleanup still require their own integration.

## Executed numerical gate

Six fixture cases contained 1,344 events. Each variant used 8,064 physical group callbacks and returned 14,784 logical slices. Every event compared 316 state values, 71 features and two 28-value heads, totaling 595,392 values. The tolerance is `abs(candidate-reference) <= 3e-5 + 3e-5 * abs(reference)`; cursor, receipt, receipt cursor and physical time are checked exactly.

| Variant | Trajectory violations versus strict FP32 | Maximum absolute error | Phone-head argmax changes |
|---|---:|---:|---:|
| Grouped FP32, original row order | 0; zero bit mismatches | 0 | 0 |
| FP16 weights, other math FP32 | 62,067 | 0.000386924 | 2 |
| FP16 input/weights/bias/output, optimistic FP32 accumulation | 91,340 | 0.000952482 | 1 |
| Static A16W16, exact INT64 accumulation, FP32 output | 25,606 | 0.000566244 | 1 |
| FP32 math followed only by FP16 output rounding | 55,811 | 0.000852114 | 0 |

All variants retained the four exact discrete-state fields on this fixture; this did not repair continuous-state/output violations. Argmax changes are numerical observations, not phone action outcomes. The strict FP32 baseline separately passed all comparisons against the original F64 oracle, with maximum absolute difference `5.6011889526530467e-7`. It is not bit-identical to that differently rounded oracle.

Twenty-one directed refusal assertions passed, covering slot order, changed cached inputs, changed deadlines, nonfinite output, expired admission, premature finish and restart after retirement. These tests do not qualify production authority or lifecycle behavior.

The static A16W16 hypothesis uses conservative group activation bounds, one group weight scale, symmetric signed quantization in [-32767,32767], exact INT64 accumulation and FP32 final output. It is not a QNN hardware emulator. Despite optimistic accumulation, it fails the trajectory gate. For 29,586 same-input rows its accumulator exceeds INT32 range, so an INT32 implementation would need separately qualified overflow handling. No tested input exceeded the chosen bounds.

## FP16 output counterexample

At fixture event 29, slot 7, row 63, the strict result is `-2.0029299259185791`. Its nearest binary16 value is `-2.00390625`, giving minimum error `0.00097632408142089844` against a tolerance of `0.000090087897777557381`: approximately 10.83746 times too large. Better matrix accumulation alone cannot encode this particular result accurately in one unscaled binary16 value. Scaled encodings, residual channels, decomposed integer arithmetic, or a newly trained model would be different kernels/contracts requiring new evidence. None is claimed here.

## Qualcomm SDK and descriptor result

The actual local SDK is QAIRT/QNN 2.37.0.250724, build `v2.37.0.250724175447_124859`. `SDK-SOURCE-MANIFEST.json` records the official header/document identities; proprietary SDK files are excluded from this deliverable.

`QnnOpDef.h` defines built-in `qti.aisw` FullyConnected/MatMul identifiers. `QnnHtpGraph.h` provides an explicit FLOAT16 precision configuration. The local op-package guide describes custom operations. API declarations do not establish backend support for every dtype/shape or internal HMX selection. The local subset lacks complete pinned operator support tables and an x86 vendor runtime suitable for actual host graph compilation.

The pinned Hexagon 19.0.04 HMX intrinsic header exposes half/integer matrix operations; the ComputeV79 QuRT header exposes HMX resource management. Their presence is not execution evidence. Inspection did not identify a direct drop-in HMX equivalent for the existing ordered separate FP32 multiply/add contract; this is not a universal hardware impossibility claim.

Current primary documentation at <https://workbench.aihub.qualcomm.com/docs/hub/api.html> and <https://docs.qualcomm.com/bundle/publicresource/topics/80-62010-1/qnn-faqs.html> provides context for HTP floating-point/quantized paths. It is not substituted for a pinned 2.37 compatibility matrix.

`qnn_fc_descriptor.c` proposes built-in FullyConnected graphs with FLOAT16 input `[1,C]`, weights `[R,C]`, bias `[R]`, and output `[1,R]`, with explicit graph precision. It checks scope around tensor creation, validation and node addition. It contains no vendor loading, graph finalization/execution, production cleanup, or CPU fallback.

The first real header compile failed because C11 `stdbool.h` was missing before the pinned SDK header. The candidate include was corrected without changing SDK files. The follow-up compiled with empty compiler stderr and passed 217 descriptor/failure-propagation checks. Its QNN API callbacks are explicit HOST fakes. Backend dtype/shape support and HMX execution remain unqualified, and the direct FP16 proposal fails the numerical gate.

The successful numerical run preceded this include-only repair. Numerical sources were unchanged and were not rerun merely for descriptor compilation. The original overall failed qualification result is preserved; the successful descriptor-only follow-up has a separate identity. The combined decision records both instead of rewriting history.

## Integration boundary

A useful next increment is a separately named six-group native backend with six physical execute receipts, initially preserving scalar FP32 math until another precision path passes. The existing graph bank, output bounds, JNI protocol and cleanup counters use the eleven-slot ABI; relabeling them is insufficient. A physical profile must never be duplicated into several claimed executions. Cached logical slices require an explicit shared-group receipt schema.

A matrix/HMX successor must independently pass whole-trajectory tolerance, exact discrete state, first-passage/reset boundary cases, finite output, original deadlines, owner/generation/artifact binding, and cleanup. Only a fresh device profile can establish HMX selection and performance. A new dtype, reduction order, scale, quantization bound or set of weights invalidates the corresponding earlier conclusion.

Temporary compiled executables embedding weights were hash-checked and removed. Sources, fixed input identities, numerical output and descriptor evidence remain. Closed: causal grouping proof and header/API construction. Open: actual grouped device execution, speedup, qualified HMX path, training and general foundation-model capability.
