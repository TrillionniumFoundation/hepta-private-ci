# Independent audit of saved reflected-boundary results

Date: 2026-12-21. Outcome: 27,834 audit checks, zero unexpected inconsistencies. The source qualification reports 1,422 unique passing checks; all reported numerical errors were finite and satisfied their stored tolerances. The audit result is [SAVED_RESULTS_AUDIT.json](SAVED_RESULTS_AUDIT.json).

This audit read retained artifacts and performed arithmetic on saved values. It ran no native command, model, training step, moving-law integration, high-precision oracle evaluation, or grid linear solve. All original files in the successful execution directory were hashed before and after and remained unchanged. The audit's own computation took 0.511782060 wall seconds and 0.425099145 CPU seconds, excluding report publication; these times are not experiment or training costs.

## Identity and failed-attempt retention

- Successful result archive: SHA-256 486d98bbe201bde852eed52388190f3ada192add8aa5d7e8bf4d422adb67273c, 239,590 bytes, 52 files. Every archived file was compared byte for byte with the retained execution tree. The reconstructable compiled binary and Python caches are the declared exclusions.
- Successful input archive: SHA-256 5d3f42c3a7b8b7d8eede7f7c316b960a30678d33dc4858c7eef0773369cefa94. Every archived input was checked against the execution copy. Every frozen repository source was also checked against the current file at audit time.
- Native binary: SHA-256 0a79ddd43f0652e19dcb9a564a86dab0b6f4a303e4fb636b78f063801d82fb57, 4,453,960 bytes. Actual bytes matched the executor, owner input-identity receipt, and exclusion receipt.
- Preserved first attempt: [FAILED_BUILD.zip](FAILED_BUILD.zip), SHA-256 b27b33dcb622d4f2f3943adf7e390b3a1cc2e081764fa74ea20c210529a1b38b, 43,875 bytes. Its only execution phase was compilation, exit 1, with an invalid-format-string diagnostic. The archive contains no validation output.
- Comparing the old and corrected qualification source yields exactly one additional escaped closing brace in optional phase JSON output. Both protocols, the two Python oracle/owner files, and the reflected-law implementation are identical across attempts. No arithmetic or acceptance threshold changed.

Source identities and a complete successful archive member manifest are retained in the JSON. The source commit is c3a76689d182b2493959d56ddd082ed3449f7652. The original hcsn_qvi.rs remains at SHA-256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28.

## Independently recomputed checks

| Evidence | Independent saved-data check | Result |
| --- | --- | --- |
| 55 field rows | CSV identity, exact grid, 18 field differences, sign/endpoints, 40 near-zero relative differences | Maximum absolute error 3.552714e-15; relative error 3.330669e-16 |
| Call, hitting, risk equations | Substitute saved values and derivatives into their scalar equations | Maximum residual 1.804113e-16 across the recomputed residuals |
| Three 48-by-48 matrices | All entries, source/destination uniqueness, lower-event and upper-return metadata, reflected rates, reset insertion, FIFO order | 6,912 entries match; column mass error exactly zero |
| Stationary matrix invariance | Multiply saved matrix by saved stationary vector | Maximum residual 1.387779e-17 |
| 18 refinement solutions | Reset partition and derivative, mass, lower flux, age-slot timing, rate denominator, discounted rate, elementary continuous-density integrals | All consistent; maximum reconstructed occupation residual 1.921468e-14 |
| Refinement claims | Recalculate all saved scalar errors and adjacent error ratios | All match; final ratios 3.9994141584 to 4.0000000047 |
| Six constant/upper-edge laws | Raw JSON identity, full final vectors, mass, count, stationary or exact upper-column comparison | All pass; maximum constant stationary rate error 1.387779e-14 |
| Moving law | Raw JSON identity, 4,096-step counts, 96 knot crossings, final mass, tail-rate arithmetic | Consistent; final escape zero |
| Nonzero inherited escape | Saved rejection, unchanged-state flag, zero attempted/successful law calls | Correct explicit rejection |
| Work and costs | All 12 raw command streams, exit/status receipts, known/unknown counters, phase and formatting clocks | 16,531 native law calls; no unknown command counts |

The transition matrices and stationary-generator checks use the column-vector convention. The upper boundary removes killing and has a zero relative forward flux; it is not implemented as a blanket zero density derivative. Lower-hit mass enters the last age slot, age slots shift toward index zero, and the first age slot resets into active mass. The audit reconstructed those transitions explicitly.

The successful native calls consist of three times 4,096 constant steps, three upper-edge steps, three times 48 matrix basis steps, and 4,096 moving steps. Fields and incompatible-escape rejection add zero law calls. Their sum is 16,531; eight cell updates per law call give 132,248. Task-model forward and training-update counts are zero. The original run's 54 grid solves and 4,096 independent moving reference steps are reference computation, not training data or network examples.

## Limits of independent reconstruction

The saved high-precision field references are retained as binary64 numbers. Their differences were recomputed, but the high-precision oracle itself was not called again. Full mean/hitting linear-solve vectors and the independent moving reference trajectory/final vectors were not retained. Their reported residual/error gates can be checked for consistency, but cannot be independently reconstructed solely from the archive. The saved occupation vectors do allow an independent forward-generator residual and lifetime check.

Native pathwise maxima, such as maximum mass error and maximum velocity, are recorded summaries. The archive contains final states rather than every intermediate state; this audit checks those final states and summaries without presenting the full trajectory as independently reproduced. The original qualification's declared independent comparisons remain original-run evidence.

The native implementation in this result uses 40 active and eight age slots. The finer-grid series belongs to the independent oracle. Its empirical refinement behavior does not by itself qualify a separate finer-grid native implementation, establish a nonlinear moving-boundary continuum limit, or validate a coupled-network derivative.

## Cost ledger and interpretation

All costs from the failed compile remain included. Disjoint compile/qualification phases total 19.116450680 wall seconds and 10.691270 CPU seconds. Both executor windows through archive creation total 19.707989897 wall seconds. The four formatting operations, outside those windows, total 10.073331189 seconds. Preparation and transport are not fully timed and are recorded as unknown rather than zero. Native-call and owner clocks are nested within the successful qualification and are not added to its cost.

The successful qualification's owner clock was 7.636120723 wall seconds; its parent-process CPU clock was 3.59140903 seconds. Native child commands separately sum to 0.275396 CPU seconds. The outer phase CPU is 4.095927 seconds and includes process startup and children. These different scopes should remain distinct.

Consistency and the registered scalar/law qualification pass. No trained task metric was produced, so neither accuracy advantage nor quality-matched training speedup is established. The prior nonreflecting kernel, historical experiment failures, and separate training results retain their own meanings. See [RESULT_REPORT.md](RESULT_REPORT.md) for the numerical findings.
