# Recover K3 metadata from the original completed numerical arrays

The original job 1a2557aff98-e37d-1c146 failed with exit 1 while serializing a
NumPy boolean in RESULTS.json, after all complete NPZ arrays had been written.
The fallback JSON was also truncated at that boolean. Preserve both original
truncated files, both NPZ files, stdout/stderr, request and durable failure receipt.
Do not replace the original failed status and do not rerun any fit.

Pinned ALL_PARAMETERS_AND_RESIDUALS.npz:
3a84c35e67d0441bed3a209701056c4dee833c8462db5de70809fb06f1c569d9.
Pinned FAILURE_COST.json:
756566acd0ec9b9ff23e51902d889584a527eaa9c1e57d2d5168d5b1a6f24d82.
Pinned partial RESULTS.json:
0ce0d3449d05cf17a9a0cfe1275dc442e45758929d6e9fbb04d86df6b0d71e7a.

Parse only the complete leading cost object with JSONDecoder.raw_decode; do not
pretend the whole failed JSON is valid. It records 56/56 solves, 32A+24B accepted,
24 rank-SVD/QR, 0 rejected/numeric stops and all aggregate cost. Those are the
original costs, not measured again by recovery.

Require the exact complete 8-configuration, 7-step, 1656-array roster. Decode the
saved coefficients, parameters, predictions, residuals, solver spectra, augmented
residuals, stationarity and QR transport arrays. No original TRAIN target file,
future file, numerical solver, SVD, QR or recurrent model is opened/executed.

Reconstruct data/mesh/ridge J and the original risk report only from saved
residual arrays and frozen q/output_scale. Charge all label-derived residual
arithmetic; it is not zero supervised work. Reconstruct every strict acceptance
inequality from those original arrays; verify exact final parameter and residual
bytes match the final accepted proposal. Verify fixed block parameter identities
and the actual augmented objective identities. Recomputed numerical rank follows
the original default threshold; distinguish it from originally serialized rank.

The first complete reference object in truncated RESULTS is available and must
match the recovered first reference metrics exactly. Other reconstructed records
are explicitly labelled recovered, not claimed to be original serialized rows.

Original outer elapsed and aggregate per-operation times remain available.
The lost complete per-configuration/most per-step timing and final internal wall
are MISSING; do not guess, divide total by8 or rerun to manufacture them. No
actual H/ordinary wall-equality/net-benefit conclusion can use this phase.

Write recovery to a new directory with its own commit, source pins, job, cost,
full SHA manifest and completed recovery status. A successful recovery does not
turn the original job into succeeded. Preserve all HOLD/UNANCHORED/UNKNOWN and
retention NOT_ASSESSED boundaries. No new future or cohort is allowed.

