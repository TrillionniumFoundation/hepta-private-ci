# Leased HCSN QNN 2.37 numerical candidate

This package is an isolated numerical candidate. It is not an Android App backend, an HIA action authority, or a semantic foundation model.

## Fixed material and arithmetic

The unchanged stem contains 37,380 F32 parameters and 30 F64 memory parameters. Its state has 316 F64 values. The separate unchanged phone head contains 1,988 F32 parameters and 28 outputs over 71 features. Only rows 21, 22 and 23 were fitted in the earlier head experiment; protected receipt/unknown columns remain zero.

QNN 2.37 HTP floating-point arithmetic is documented as FP16. The two explicit candidates are:

- FP32_IO_FP16_MATH: F32 tensor storage and documented FP16 arithmetic.
- FP16_IO_FP16_MATH: F16 tensor storage and documented FP16 arithmetic.

An FP32 arithmetic request is rejected. Deprecated graph precision options are not used. No successful API code or profile timing is presented as proof of F32 arithmetic. The hardware_precision_observed flag remains false because the QNN profile does not report arithmetic precision.

The core keeps the original F64 nonlinear recurrence, slow memory, clock and exact receipt frontier on the CPU. All 11 affine/dense operations use the admitted HTP provider. There is no CPU dense fallback. Each actual output element starts as qNaN; missing or partial writes are rejected even if execution and timing appear successful.

## Actual completed HOST verification

The r5 core was compiled with the existing QNN 2.37 headers and NDK r26c. Its original 32,483 HOST numerical assertions and 9,198 explicit synthetic QNN API assertions passed. The two FP16 arithmetic approximations did not meet the unchanged mixed error gate. Their failures are retained. This is not evidence of real HTP rounding.

The separate ARM64 numerical executable was also compiled. Its final entry qualification contains 2,891 HOST contract assertions and 35 Python checks, including actual original-reference decoding, hash interoperability, descriptor identity/replacement rejection, missing SDK refusal, stale/contradictory receipt rejection and cleanup failures. Synthetic handles and receipts are explicitly labelled. These checks load no QNN runtime and perform no phone operations.

The earlier local-only 51-check report could not be recovered after the environment reset. Its count is excluded from the final qualification claim. The original r4 results are preserved as history, not counted as r5 or device success.

## Standalone entry

numeric-probe-r1/build-r2/leased_qnn_numeric_probe is a PIE ARM64 executable for Android API 31+, aligned to 16 KiB. It requires exactly nine named argument pairs:

1. --profile with one of the two explicit names above.
2. --native-dir containing the four pinned ARM64 QNN libraries.
3. --dsp-dir containing the two pinned V79 DSP libraries.
4. --fixture pointing to the unchanged sequences-f64.bin.
5. --phone-reference pointing to the newly derived phone-reference-f64.bin.
6. --deadline-boottime-ns, one already chosen absolute deadline, at most 600 seconds ahead at admission.
7. --nonce, a fresh 32-character lowercase hexadecimal value.
8. --self-sha256, the exact executable SHA from the build manifest.
9. --output-dir, a canonical absolute directory that must not yet exist.

No device commands are embedded in the build recipes. ROOT alone stages and runs the future device attempt. The numerical program never changes App configuration or sends UI input.

All artifact verification, loading, graph creation and events use the same original deadline. Synchronous native calls must actually return before their context/buffers are released. A timeout may take longer to drain; no hard return deadline or hard abort is promised.

The runtime uses 6 original sequences / 1,344 events. Each completed event has 11 individually captured dense receipts, full input and parent state, proposed state, features, original output and separate phone output. The phone-reference sidecar is newly derived by sequential F64 dot products of original independent reference features and the unchanged head. It is not the separate 41-row historical phone fixture, a new training run or a candidate-generated oracle.

The unchanged error criterion is abs(actual - reference) <= 3e-5 + 3e-5 * abs(reference). Tolerance violations are retained while the numerical trajectory continues under its original deadline. They make the final result fail. No diagnostic state grants business/action authority.

OPEN.json, TRAJECTORY.jsonl and RESULT.json are created once. Every result records its explicit scope and precision. The result_gate_ns field is the final receipt-admission sample after cleanup; it is not the process-exit timestamp. A separate operator receipt must observe the actual process exit and hash all output files. No process exit is inferred from EOF alone.

## Limits and next real checks

Neither HTP tensor-I/O profile has been run for this leased stem. The actual device may reject F32 I/O or fail the unchanged numerical threshold. Preserve that failure; do not lower the gate, alter weights, change profile implicitly, or relabel it as F32 HTP math.

The standalone process records its actual UID/PID/TID/boot identity. It does not qualify ordinary App namespace access, an App JNI bridge, the 316-state HIA contract, cancellation during a genuinely active QNN call, or phone business operations. The existing validated GPU route is independent.

## Source of the precision contract

Qualcomm QAIRT release notes state that from SDK 2.35 onward the older relaxed-precision and graph-precision settings no longer alter HTP floating-point math. Qualcomm's QNN FAQ describes nonquantized HTP arithmetic as FP16:

- https://docs.qualcomm.com/doc/KBA-250421151446/KBA-250421151446_REV_1_QAIRT_2_33_0_Partner_Release_Notes.pdf
- https://docs.qualcomm.com/bundle/publicresource/topics/80-62010-1/qnn-faqs.html

SDK runtime extraction is from the already signed 021 APK, verified against its exact payload manifest. There is no second SDK download.
