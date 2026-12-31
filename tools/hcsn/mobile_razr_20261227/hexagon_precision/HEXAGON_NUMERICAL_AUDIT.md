# Hexagon numerical diagnosis: candidate 021

Repository: TrillionniumFoundation/hepta-private-ci.
Pinned commit: 6e9f04f982ded2696281fae86627946d45a00d6f.
Scope: tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_qnn_fp16_r5.

## Outcome

The observed failure cannot be corrected by switching the two existing tensor
I/O profiles. Every observed FP32-I/O dense output lies exactly on the binary16
lattice. All paired dense input/output and event-result payloads are identical
between FP32_IO_FP16_MATH and FP16_IO_FP16_MATH.

The exact oracle contains outputs for which **no binary16 value** satisfies the
unchanged error gate. This is a representation lower bound, independent of
internal accumulation accuracy. It does not identify every source of the
remaining state/feature errors.

No conversion or matrix-layout defect was identified in this focused source
review. The half converter matched independent NumPy IEEE conversions for all
63,488 finite half encodings and 996,090 deterministic random finite binary32
inputs (seed 20261231). This is not a full correctness proof for all code.

No weights, gate, active source, device configuration or production backend
were changed. The new analysis is CPU-only over retained evidence. It does not
claim any new device execution.

## Unchanged numerical gate

abs(actual-reference) <= 3e-5 + 3e-5 * abs(reference).

## Exact inputs

| File | Bytes | SHA256 |
| --- | ---: | --- |
| sequences-f64.bin | 4854762 | 2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac |
| phone-reference-f64.bin | 301200 | e0bd1c5a0c24baf881408a2e6ae26f3bc1c6cf02a894f7cf7002492eac439a5e |
| FP32-I/O TRAJECTORY.jsonl | 65110507 | 4f6b570f3d7e304a740569f4205ae1063d4f149e110840b85b6bb35d944cc4dd |
| FP16-I/O TRAJECTORY.jsonl | 65110507 | 840187440650e9a2b335d0eed1d1742f89a7500537bba9bbbdd6f1aa3ed783a7 |

Fixture/reference hashes were verified before analysis.

## Measured retained-evidence results

| Metric | Result |
| --- | ---: |
| Compared dense calls | 14784 |
| Compared output scalars | 849408 |
| FP32-I/O outputs outside binary16 lattice | 0 |
| Dense payload differences | 0 |
| Event-result payload differences | 0 |
| Original output scalars necessarily failing any single-half output | 13050 / 37632 |
| Phone output scalars necessarily failing any single-half output | 1476 / 37632 |

Original oracle example: 0.5022002398827349. Nearest half: 0.50244140625.
Minimum error: 0.00024116636726512208; allowable:
0.00004506600719648205. The best possible half output is already 5.3514 times
outside the gate.

Phone oracle example: -1.0434612624670119. Nearest half: -1.0439453125.
Minimum error: 0.0004840500329881259; allowable:
0.00006130383787401036 (7.8959 times outside the gate).

The historical device result remains 1344 events and 14784 hardware receipts
per profile, with 88790 aggregate original state/feature/output violations and
2574 phone-output violations. The new lower-bound counts concern final outputs
only and must not replace those aggregate counts.

## Source interpretation

lsq_qnn_bank.c changes tensor storage but implements both profiles with the same
standard QNN FullyConnected operation and documented FP16 HTP math contract.
FP16 conversion in lsq_half.h is consistent with the independent check.
lsq_model.c keeps nonlinear recurrence, slow memory and exact receipts in F64
on the CPU; all eleven affine operations are delegated. Thus the present design
is CPU-state plus HTP-dense, not an entirely NPU-executed model.

## Concrete next route

Keep the separately qualified GLES FP32 route for the current model and the
unchanged gate. A new Hexagon precision candidate should use a custom V79 HVX
FP32 dense operation, with strict IEEE compilation and true FP32 tensor
boundaries, rather than relabelling default QNN FullyConnected as FP32.

This is an architectural implementation route, not a compiled or qualified
candidate. The known ai395 PATH has no hexagon-clang or qnn-op-package-generator.
The inspected QAIRT 2.37 subset contains public API headers; those alone do not
establish a custom-op toolchain. A compatible Hexagon SDK/compiler/op-package
build and on-target ABI validation remain required.

Accurately label a successful custom implementation as Hexagon HVX FP32, with
its measured cost; do not inherit HMX FP16 speed/power claims. If the custom-op
boundary still coerces values to half, reject that candidate. Preserve the
current F64 nonlinear recurrence during the first comparison.

A concrete vectorization layout assigns independent output rows to HVX lanes
and loops over columns in reference order, with exact static weight
transposition for contiguous loads. This does not edit or refit model weights.

## Required tests

1. Use a non-half-representable arithmetic discriminator, e.g. exact FP32
   output 1 + 2^-12; retain raw values and custom-op/device-execution identity.
2. Compare all dense slots using unchanged weights and real retained inputs,
   including cancellation and bias; specify accumulation/FMA behavior.
3. Run the complete 1344-event fixture and all four error groups at unchanged
   atol/rtol, with the independent phone reference.
4. Verify ordinary APK UID execution separately from shell UID 2000.
5. Measure full-event latency and sustained thermal/memory behavior. These
   small graphs can be dominated by dispatch overhead.
6. Only after numeric qualification, validate app lifecycle and virtual-display
   tasks. No silent CPU dense fallback.

## Reproduction

- lattice_analysis.py / lattice_analysis.json: ai395 read-only CPU job
  1a2cb47f491-13a23-2b4f.
- trace_analysis.py / trace_analysis.json: ai395 read-only CPU job
  1a2cb486adb-13a23-2b59.
- half_validation.c and half_conversion_validation.json: local host conversion
  comparison against NumPy; no QNN or device calls.

## Primary technical references

Standard nonquantized HTP precision:
https://docs.qualcomm.com/bundle/publicresource/topics/80-62010-1/qnn-faqs.html

V79 HVX revision history, including IEEE-compliant FP changes and qf32 multiply:
https://docs.qualcomm.com/bundle/publicresource/topics/80-N2040-61/hvx-revision.html

QNN custom-op package generation and implementation:
https://docs.qualcomm.com/bundle/publicresource/topics/80-63442-10/op_package_gen_example.html
