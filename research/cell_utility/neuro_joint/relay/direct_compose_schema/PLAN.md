# Exact single-frame structure coding with zero trace history

The trusted receiver must reconstruct each canonical sparse state
without any simulator baseline records or other trajectory input.
Use the same fixed state-ranker requests and earlier metadata,
activations, attached canonical lengths, and control accounting from
direct_compose_patch. Compare independent raw, zlib level 6, zstd
levels 3 and 10, and three lossless transformations. First remove the
redundant string escaping by converting each inner canonical record
to a nested object and encoding compact JSON. Second represent that
same nested object with MessagePack and float64. Third substitute
integer field codes for public schema properties only, then use
MessagePack. Compare each transformation with no further compression,
zlib level 6 and zstd level 3. Count the shortest per-frame choice
separately with a codec byte. The ranking of sizes does not establish
a latency advantage.

Build per-domain field names only from the static public data model
JSON Schema property names. Do not include examples, defaults,
identifier contents or any field learned from trajectories. Unknown
keys stay literal. Deterministic sorted codes and explicit book
bytes allow a receiver without the model code to recover. Report
conditional preinstallation and one-time book installation over
1, 10 and 100 identical batches. Include version mismatch refusal,
missing-book fallback, packet lengths, acknowledgments, largest
frame and expansion frequency. Verify exact reconstruction of every
frame and compare all control totals. Keep the additional dictionary
off the original decision path.

Measure five paired timing rotations of full per-domain request
lists, separately accounting construction, encoding, copying and
full receiver reconstruction. Compare CPU-time and wire-size
tradeoffs under the additive transfer model. Test new rows, nested
objects, lists, unicode, signs of zero, missing and unknown keys,
empty states and malformed frames. Count only aggregate evidence
from fixed public simulation with no live transfer or user input.
