# RN64 integer HIA primitives — completed qualification

The emitted program supplies finite binary64 round-nearest-ties-even addition, multiplication, and a fixed 53-coordinate ordered multiply/add reduction. The byte interfaces preserve the entire output buffer on refusal. Every product and sum is rounded separately; there is no fused multiply-add.

The independent reference uses exact rational arithmetic and a finite-word lattice search. Its arithmetic does not use the native shift/jam implementation, NumPy, BLAS or Torch.

| Work | Actual count |
| --- | ---: |
| Fixed cases / independent reference calls | 480 |
| Addition / multiplication / dot53 cases | 203 / 202 / 75 |
| Core observations | 960 |
| Native observations | 960 |
| Reference internal dot multiplications / additions | 3,608 / 3,600 |
| Model forwards / backward / owned slots | 0 / 0 / 0 |

The complete original job succeeded with durable output. Every case's status and full input/output buffer metadata agreed in two Core and two native observations. Wall time was 23.372447005007416 seconds, coordinator CPU 3.870200371 seconds, reference construction 0.38754920405335724 seconds, and cleanup 0.0034173252061009407 seconds. These are qualification costs, not a training speed benchmark.

Sources, oracle, workload, native image, observations, cost ledger, journals and execution metadata are retained in a 95-member private archive: 1,828,777 bytes, SHA256 176d7755d768e690af9f187c0e4d37bcb9bea44d60844579d9899619611472c3. The archive contains 92 original files totaling 15,824,770 bytes plus three delivery evidence files. Collection performed no new arithmetic evaluations.

The original result is 2,729 bytes, SHA256 09ae7e0c91270caee44759556b102fb9e25b6a44c6369eb760565f54704c4a1d. The emitted native image is 34,712 bytes, SHA256 edc63728bf4b11434f3fd8c39a4ae2eca8bd9f81a41685ca1f98907cc54a54fa.

PROTOCOL.public.json is a documented private-path projection. It is not the executed protocol. Source files with no private paths retain their original bytes. PREPARATION and STATIC_REVIEW documents describe the earlier preparation state; PUBLIC_RESULT.json records the subsequent completed execution.

The proof concerns arithmetic under the declared checked-integer and byte-buffer semantics. The finite workload does not establish universal compiler refinement, arbitrary buffer aliasing, equivalence to a host framework's reduction order, a complete native optimizer, or model-quality improvement. Native division is being developed separately and is not part of this completed 480-case result.
