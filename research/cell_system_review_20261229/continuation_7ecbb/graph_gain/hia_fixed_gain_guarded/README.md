# Guard-dominated arithmetic attempt: retained unknown result

This version preserves the six-word fixed-gain ABI, all ten checked-subtraction
guards and all 512 cases. Eleven checked additions become wrapping additions
only after the guards establish that their complete-domain exact sums fit u64.
The transformation and independent arithmetic checks are documented in
`../../HIA_FIXED_GAIN_GUARDED_METHOD.md`.

HIA direct emission, Core admission, reflexive Core identity and encoding
reemission completed. Independent lowering refinement returned **unknown** at
the final all-input return/abort/caller-byte query. Compared with the prior linear
candidate, modeled Core terminal paths decreased from 22 to 11 and machine
terminal paths from 399 to 138. The final query nevertheless timed out within
the unchanged 60-second validation deadline. These model counts are neither
measured runtime speedups nor an accepted proof.

The ordinary evaluate call rejected the candidate with `E_HIA_CLAIM_REQUIRED`.
**Zero native workload cases executed; no adoption occurred.** All required
claims, workload, objective, cost policy and resource request values stayed
unchanged. This directory retains the failed attempt and exact machine bytes.
