# Masked selection attempt: retained unknown result

The 57-operation version replaces the two mode-select expressions using a
full-width u64 mask. All ten checked guards, six argument words, return/abort
domain and 512 frozen cases remain unchanged. The mask subtraction intentionally
wraps when mode is one; the complete identity is documented in
`../../HIA_FIXED_GAIN_MASKED_METHOD.md` and independently reviewed in
`../../HIA_SAFE_CORE_SELECTION_AUDIT.md`.

Core admission, reflexive canonical Core identity, direct machine emission and
encoding reemission completed. Independent lowering refinement returned
**unknown** at the final all-input return/abort/caller-byte query after
60.151441 seconds. Compared with the guarded candidate, machine terminal paths
fell from 138 to 74; Core terminal paths stayed at 11. The first four
obligations completed; the final query timed out. These model counts do not
measure native speed and do not establish the missing proof.

The ordinary evaluate call rejected the artifact with `E_HIA_CLAIM_REQUIRED`.
**Zero native workload cases executed; no adoption occurred.** Workload,
objective, cost policy, resource requests and all four required claims were
preserved. Exact canonical Core, object, final ELF and build bytes were read
back from retained artifacts and checked against their recorded SHA-256.
