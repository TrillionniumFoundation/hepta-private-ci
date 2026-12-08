# Colab mathematical reproduction protocol

This run tests the actual managed Colab execution and artifact-return path with a meaningful, already frozen scientific workload. It is a platform reproduction of the regenerative mathematical results, not a new quality benchmark or an additional training-time comparison.

## Frozen workload

Use the complete `theory/regenerative` files from research commit `4660e4a4d2229ae422e7733ff7ee7e2573f31dec`. Verify every file against `TRANSIENT_MANIFEST.json`. Extract the independently written programs in appendices A and B of `INDEPENDENT_REVIEW.md` without changing their source. Execute, in order:

1. The stationary first-passage, bistability, derivative and arithmetic checks.
2. The complete transient response, BVP, derivative and interval-certificate checks.
3. The independent 60-digit Rouché certificates.
4. The independent 80-digit verification of all 77 middle-frequency intervals and the analytic tail bounds.

All four programs must terminate successfully. Preserve each exit status, stdout, stderr and elapsed time. The new JSON outputs and input identities are exported with the logs. A failed check remains in the result bundle; the wrapper does not tune parameters, substitute a different test, or report the platform gate as passed.

## Compute and interpretation

Use the already requested standard CPU resource through the official HeptaRuntime Colab interface, with a 600-second task ceiling. This allocation is separate from the scientific program's stable run identity. Do not change accounts or identities after an uncertain effect; reconcile the same request first.

Set the numerical thread environment to one before importing numerical libraries. Record the actual Python, NumPy, SciPy and mpmath versions. Do not install or silently replace packages inside the workload. Numerical platform reproduction does not require identical elapsed times or identical serialized floating-point output across library versions; the independent checks and numerical tolerances remain fixed.

No training set, test labels, private operational account identifiers or provider credentials are embedded in the scientific payload. The full provider receipts are retained separately from the public scientific artifact. Publish a public projection only after receiving and hashing the actual output archive.

The source wrapper, compressed payload hash and prepared artifact identities are recorded before submission. The complete source must remain within the official per-cell source bound. An allocation or bound kernel alone does not satisfy this protocol; successful execution and an independently retrieved artifact are required.
