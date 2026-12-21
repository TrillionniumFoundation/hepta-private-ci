# Existing-cohort compatibility before external acquisition

The qualification compares the new shared-payload exporter and scorer against
all retained development outputs: 360 inputs, three frozen model seeds and nine
fixed policies. The old full-run manifest is pinned by SHA256. No external
archive or new input has been read when these checks are executed.

Version 1, published in `15339f5932f78c2ddb673665345fc8b52daddad0`, exited 1.
Its first failure was a probability-weighted MAC difference of
`3.637978807091713e-12` on `blind_greedy`, where the expected cost is about 9568.
It incorrectly used the same absolute `1e-12` threshold for raw MAC units and
unit-scale quality/probabilities. The original stdout, stderr, start/end receipt
and failure report remain under `v1/`.

Version 2 compares expected MAC in units of the fixed 18000-MAC budget while
retaining the same `1e-12` dimensionless tolerance. Leaf MACs, identifiers,
tokens and observed pixels still require exact equality. It retains every
compared field's maximum error in both original and comparison units, including
partial results on a comparison failure. The model, metrics, data, policies
and ten-source external evaluation freeze are unchanged. This source change
precedes external acquisition and is not a change in model quality or a claim
of bitwise equality for floating-point expectations.
