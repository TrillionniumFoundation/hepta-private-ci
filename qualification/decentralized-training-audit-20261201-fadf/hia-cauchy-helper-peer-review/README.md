# Independent readback of the existing Cauchy helper artifact

The reader in this directory only inspects original bytes and receipts from
[evidence PR 7806](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7806).
It does not import or run the scientific wrapper, the model, a training operation,
or the consumed final evaluation.

The original 4,124,017-byte ZIP has SHA-256
`071ca1b185bae337155517d0984624d6c103babfcfdaafa467615ced59ec934d`.
All 811 original covered members are verified. A 634-byte Cargo configuration,
omitted by the original artifact uploader, is verified separately against exact
Git blob `8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44`; it is not inserted into the
original ZIP or described as originally archived.

The reader verifies 335 actual source pins, ten paired observations, 763 positive
forwards and ten traps per arm, and the original 239 crate passes with zero skips.
The ten observations are one authored schedule, not ten independent replications.
The helper's batch-64 FFI timing is distinct from outer process wall time. The
direct Rust driver has a different validation boundary and is faster in this
record. This provides no training acceleration, general BP replacement,
statistical speedup, or full physical cost conclusion.

The safe reader is Git blob `7c96ea0ff9e8e8d91f439c181f5a592885e36eaf`. It refuses
`python -O` and creates its optional output exclusively. Its preparation receipt
records an actual read-only success and optimized-mode refusal with no output
created. The original readback result remains unchanged. Root also executed the
same artifact-only reader independently and obtained exit 0 without model or
source-wrapper execution.
