# Bounded BVLS cold verification V1

This new package verifies the preserved 2026-12-25 bounded run. It does not execute the verifier during preparation, rerun Reader/native/BVLS, open E, modify the frozen integration source, reconstruct missing historical originals, select a candidate or claim a complete formal study.

## Inputs and execution boundary

The input is the exact 11080-byte INTEGRATION_RESULT.json with SHA256 135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe. Its original candidate, STEP_RESULT, BASELINE_INPUTS, source90 manifest, original START/config/GO and live-run owner records are followed through their existing pins. The original outer exit.json and exit.witness.json are independently pinned and must agree on job, nonce, protocol and exit SHA. The old generic cost-ledger flags remain unchanged.

The root reviewer freezes SOURCE_MANIFEST.json and runs the checker in a new isolated Python process:

    /usr/bin/python3.14 -I -B /NEW-CHECKER-SOURCE/bounded_bvls_cold_check.py \
      --checker-manifest /NEW-CHECKER-SOURCE/SOURCE_MANIFEST.json \
      --checker-manifest-sha256 REVIEWED_MANIFEST_SHA256 \
      --result /home/qian-qi/hepta-cell-fcf2-bvls-bounded-run-20261225-v1/INTEGRATION_RESULT.json \
      --result-sha256 135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe \
      --output /NEW-ABSENT-COLD-REPORT-ROOT

Use a separately admitted HeptaRuntime job with a hard 180-second wall cap and 2 GiB memory. The script limits CPU to 120 seconds and individual outputs to 8 MiB. It applies access restrictions to its own process only: an audit hook denies process creation, ctypes library loading, network sockets, sealed data reads, old-file writes and mutation operations. It does not chmod/chown old paths or change old metadata. Standard-library imports and frozen pure checkers are permitted; numerical dependency activation is not.

The successful output consists of COLD_CHECK_RESULT.json, NATIVE_ORIGINALS_CHECKED.json, NUMERICAL_BOUNDS.json and ORIGINAL_READ_INVENTORY.json. Absence of a successful cold result is not success; root must retain any checker failure as a separate engineering attempt and inspect the outer exit.

## Original evidence checked

All 256 original native directories must contain exactly the 12 existing originals: INPUT.bin, INPUT_PROVENANCE.json, DISPATCH.json, COMMAND.json, PROCESS_BEGIN.json, ACTUAL_PID.json, STDOUT.log, STDERR.log, PROCESS_RESULT.json, F0_BEGIN.json, F0_RETURN.json and OUTPUT.bin. Missing OUTPUT.bin is rejected, never recreated from a retained hex field.

Every original input/context matches the actual complete parent head and the complete, ordered T1 JSONL role. Dispatch config, GO, source, library, ordinal and unchanged absolute deadline must agree. The real process command, argv, environment, supervisor/child PID linkage and ordered retained timestamps are checked. Successful process exit, raw guarded f0 input/output/workspace bytes and actual STDOUT equality are required. The same native records must appear in BASELINE_INPUTS.

The exact feature rows are recomputed from original source values and retained native weights. This is a host-side formula evaluation over retained evidence, not another HIA call or regeneration of absent originals. The resulting rational pairs and targets must exactly equal the preserved BVLS inputs. The original Fraction-to-binary64 conversion, pure admission arithmetic and one Q24 projection are independently rechecked without calling fit_box.

The method slot, origin, final step and candidate all retain their original bytes and relationships. Query/key/profile/metadata stay identical; only the original returned 25 value/local/bias coordinates may change. All four original cost projections are present. The A2 cost projection is rederived from its full raw facts; the cost ledger is recomputed from the same four rows and must equal the original report. Native timings remain nested diagnostics and are not added to outer tree CPU.

The original dependency-lock pin and before/after dependency observations are preserved and hashed as original receipts. The verifier does not reactivate or rerun NumPy/SciPy or claim a new native-library qualification.

## Exact optimality bounds

For n=256 and lambda=1/1024, define

J(x) = ||Phi x - y||^2 / (2n) + lambda ||x-p||^2 / 2,

with the first 24 coordinates in [-1,1] and bias in [1/4,3/4]. Its Hessian is Phi^T Phi/n + lambda I, so it is lambda-strongly convex and has one continuous minimizer over the box.

Let z be the exact rational box projection of retained binary64 raw.x, g = gradient J(z), and r the minimum normal-cone residual. At a lower boundary r_i=min(g_i,0); at an upper boundary r_i=max(g_i,0); at an interior coordinate r_i=g_i. Exact comparisons are used. Then

    ||z-x*||_2 <= ||r||_2/lambda
    0 <= J(z)-J(x*) <= ||r||_2^2/(2 lambda).

These follow from strong monotonicity and the strong-convexity subgradient inequality for J plus the box indicator. A tiny floating projected-gradient value alone does not establish an exactly zero gradient.

Let q be the actual rounded Q24 head, Q=2^24, and e=q-z. The original tie-to-even projection gives |e_i|<=1/(2Q), ||e||^2<=25/(4Q^2). Box endpoints lie on this grid, so the displacement at an exactly active boundary is zero and the normal-cone component has zero inner product with e. With

L = lambda + mean_i ||phi_i||^2 >= largest_eigenvalue(H),

the verifier computes both the exact displacement identity

    J(q)-J(z) = g dot e + e^T H e / 2

and the uniform upper bound

    J(q)-J(x*) <= ||r||^2/(2 lambda) + ||r||_1/(2Q) + 25L/(8Q^2).

It also reports the tighter upper bound using the actual signed displacement and the squared-distance upper bound 2||r||^2/lambda^2 + 2||e||^2. This proves bounds relative to the continuous box optimum; it does not claim exact integer-grid optimality.

Two separately labeled designs are analyzed: the exact features decoded from native weights, and the exact rational representation of their retained binary64 conversion. A uniform discrepancy bound is also reported. For epsilon_i=sum_j<24 |Phi64_ij-Phi_ij| and B_i=3/4+sum_j<24 |Phi64_ij|, the objective discrepancy over the whole box is bounded by mean_i(B_i epsilon_i + epsilon_i^2/2). Ridge and bias coordinates are represented exactly.

Fractions are emitted as signed hexadecimal numerators and positive hexadecimal denominators; float approximations are explicitly separate display values. This avoids decimal-integer length limits without discarding precision. The original float admission and raw.fun/cost diagnostics remain separate. The 1e-12 augmented-residual consistency tolerance is a diagnostic only, not a floating solver backward-error theorem.

None of these numerical bounds proves improved actual Reader utility, held-out generalization, adoption, next-generation success or RSI.

## Static preparation status

Only AST parsing, source inspection and hashes are allowed in this preparation. The checker and mathematical arithmetic have not been executed by this child agent. Root owns the first bounded real cold verification and any resulting new evidence. Existing V1/V2 integration entry/gate and original run artifacts stay unchanged.
