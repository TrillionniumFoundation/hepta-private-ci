# Native HIA coupled-credit qualification results

The frozen native kernel passed the complete 384-trajectory qualification. It advances both state coordinates and all four smooth-model sensitivity coordinates in one checked buffer operation. All 38,016 trajectory-coordinate errors satisfied the declared rounding bound, and every native byte matched the independent one-step Fraction/RNE oracle.

This establishes a finite native arithmetic qualification for the coupled recurrence. **S remains an approximation to the smooth real-valued model sensitivity, not a derivative of the rounded program.** There is no native loss/optimizer, BPTT implementation, production state-owner adoption, or RSI claim in this result.

## Frozen identity and retained attempts

The protocol and source were reviewed and pushed at `b72645f0eefb5da67fbb4cedd7aa65ae7f0c0453` before the full run. The unchanged `FREEZE.json` SHA256 is `353d38c215a5064aa4f369834e8d43c17f486574345de240ef21a430935bb83a`. The runner checked those source files against both the working copy and that commit.

| Attempt | Result | Native calls | Exposure |
| --- | --- | ---: | --- |
| development_01 | Passed the two disclosed cases | 4 | Same coupled second step and final-field rejection |
| development_02 | Passed with strengthened harness checks | 4 | The same two cases; native source and ELF unchanged |
| formal_01 | Environment failure | 0 | Original compiler checkout had disappeared; no case or build executed |
| formal_02 | Environment failure | 0 | Recovered sparse checkout lacked an ABI documentation resource needed by compiler identity; no native case executed |
| formal_03 | Passed the complete frozen grid | 12,984 | 156 numeric/rejection cases and 6,336 trajectory steps |

The development harness strengthening added exact rejection-status checks, explicit accumulator/smooth-state bounds, and pinned Git-blob verification for every loaded compiler source module, including the package initializer. No additional development input cases were introduced. The final frozen harness matches development_02. Both development attempts and both failed formal attempts are retained.

The environmental recovery changed neither the frozen source nor any input, threshold, or evaluation rule. The compiler was restored from the external **TrillionniumFoundation/Hepta** repository into an isolated checkout at exact commit `1f42d962952a9ab76ac9d09be453d074e587b7fb`, tree `fe56f64dd1d523972b01d9b50fc0983384d296e7`. After the sparse-checkout failure, all 3,335 tracked blobs, totaling 89,190,017 bytes, were materialized and individually verified against that Git tree. There were no missing/mismatched blobs or gitlinks. `COMPILER_RECOVERY_INDEX.json` identifies the external repository, commit, and three unchanged recovery-record members inside `EVIDENCE.tar.gz`. The archived compiler snapshot preserves each external blob identity and SHA256; the two archived environment-recovery records preserve the failed-attempt hashes and recovery history. Their tracked paths belong to that external repository, not to hepta-private-ci.

There was one complete frozen native sweep, with two preceding zero-call environmental failures. Across every attempt, the package records 12,992 native calls, including all development replay calls.

## Full finite coverage

| Check or workload | Observed result |
| --- | --- |
| Input families × lengths × parameter pairs | 4 × 32 × 3 = 384 trajectories |
| Native trajectory steps | 6,336 |
| State/sensitivity coordinate comparisons against the frozen smooth Fraction reference | 38,016, all within bound |
| Additional numeric and rejection cases | 156 |
| Accepted cases/steps | 6,444 |
| Core rejections | 47, each with exact status 1 |
| ABI oversized-buffer rejection | 1, with exact status 4294967296 |
| Repeated native calls | Two per case/step; all statuses and output bytes identical |
| Rejected-buffer preservation | Every byte unchanged, including all final-field rejection cases |
| Loaded compiler source modules | 39, individually matched to pinned commit blobs before native calls and again at completion |

The 156 non-trajectory cases include 96 signed-rounding cases across every input state/sensitivity coordinate, seven complete-cancellation cases, four closed-boundary cases, zero, malformed lengths/headers, and invalid values at every numeric position. Every accepted output preserved the header/parameter/input bytes and matched all six expected state words.

These are finite arithmetic cases, not independent efficacy samples or an exhaustive enumeration of all accepted buffers. No statistical confidence interval or agent-performance conclusion follows from their count.

## Numerical error and bounds

With `Q=2^24`, the native kernel accumulates each entire coordinate in Q48 before one round-to-nearest, ties-to-even operation. The observed maximum absolute accumulator was exactly `2^51`, the permitted analytical bound. The largest observed local rounding error was exactly `1/(2Q)`, including signed half-way cases.

For each state coordinate and each sensitivity column, the smooth-reference error obeys

\[
E_{t+1}\le\frac78E_t+\frac1{2Q},\qquad
E_t\le\frac4Q(1-(7/8)^t),\qquad E_0=0.
\]

All 38,016 coordinate comparisons satisfied their own time-indexed bound. The largest observed cumulative error was

\[
\frac{620396686609067693}{576460752303423488}\text{ Q24 units}
\approx1.07621669668\text{ Q24 units}
\approx6.41475139069\times10^{-8}.
\]

Its first occurrence was the second state coordinate at step 31 in a constant-opposed-input trajectory. Across the entire grid, the largest ratio of observed error to that coordinate's own analytical bound was approximately `0.2734099341`. Both quantized and smooth state/sensitivity entries stayed within absolute value 8.

A separate readback recomputed errors directly from the native output bytes and retained smooth values, recomputed every time-indexed bound, checked the complete trajectory/step sequence, exact statuses, rejection preservation, replay equality, and both raw/compressed hashes. `READBACK.json` records this verification. It did not execute another native sweep.

The full run took 14.048451246 wall seconds and 10.8086197 process CPU seconds. The exact reference performed 6,336 prefix evaluations comprising 71,808 reference transitions. These measurements cover this local execution; they are not a project-wide cost ledger or a GPU/native performance comparison.

## Fresh artifacts and archive

The complete run freshly emitted Core, a native object, and a shared ELF from the frozen HIA source. Their bytes matched the independently built development artifacts after compiler recovery:

| Artifact | SHA256 |
| --- | --- |
| Core | `4b6ce3fb65a564a3590099a7fb24c065b60bcc3643bf2e5a4d3f07a5bffc44a0` |
| Object | `90a983f2a2e17832b70e375ba9d75428c70e6c8e3d4d2286d8907e7ad9920dae` |
| Shared ELF | `587340d7ee1640fef8462fa68b15382d40560246b7dc3739376a4d2cdf5f470f` |

The formal JSONL contains 6,492 records and 11,696,562 uncompressed bytes. Its SHA256 is `5f893be933677233abff620d57e2a9c270503f9ecbdb493dc9651bc4c28e1411`. The deterministic gzip is 994,205 bytes, SHA256 `992c8bdfcc2e7975e7344e2914d4d699ed4476d33ecf183aaf6d4f9088c6d495`.

`EVIDENCE.tar.gz` includes all five frozen files, both development runs, both failed formal runs, the complete formal run, compiler-recovery manifests, and independent readback. It has 27 members and is 921,996 bytes, below the requested 8 MB limit. Its SHA256 is `fc2d502ddd958281f68bcc16f03603b5c2e168d999c37db7553e639e132faaf0`. `EVIDENCE_MANIFEST.json` records each member's byte length and SHA256; every archived member was read back and checked. Extracting it into this package recreates the original relative paths.

## What is now implemented, and what still follows

The earlier coupled-credit result had an exact Python reference and a counterexample to diagonal traces. This increment provides an actual native HIA step retaining both directed cross-cell paths, with bounded quantization error and complete state/sensitivity publication within the checked call.

The six stores still require a real owner to bind them to a committed trajectory and model/topology generation; they are not themselves a durable transaction. A native loss derivative and optimizer remain to be implemented and qualified. In particular, the earlier exact-gradient descent guarantee cannot automatically be transferred to an approximate quantized gradient: downstream error propagation and near-zero update decisions need their own numerical contract.
