# NEW scoped native parameter writer

This is a new implementation, not recovery of the historical exporter. It writes an independent C/header pair from the existing typed rebinding candidate. The production wrapper and signed-APK gates remain unchanged.

Actual local qualification: 29/29 PASS, exit 0. Raw result: qualification/NEW-SCOPED-WRITER-HOST-QUALIFICATION.json, 56621 B, SHA-256 b0d0857039e1338a9d8435ad179ae1cec307879d54d5129f51c1afb0ce0e6fdf.

Writer: tools/write_scoped_native_parameters.py, 27530 B, SHA-256 511743a970412856b2e892eaf5e7cb406f48b73d4194414dce41eac5763f6d8f. Portable runner: tools/qualify_scoped_native_writer.py, 31601 B, SHA-256 a9aa1a181a684ff43ec63725ffac3a76c94a70b686642ba18dbeeac7ac346a6a.

The writer requires the exact original C, actual R4 header, original validator and constant exporter. Only changed F32 literals in slot10 rows21/22/23 outside columns68/69 and the single phone-head SHA macro may change. Exact inverse checks protect retained source bytes. A new prefix clearly identifies the overlay.

Each invocation compiles the original constants and requires the pinned 158188-byte binding and 7952-byte head. It then compiles the candidate and checks all 158188 bytes against the typed binding, using the existing complete binary delta validator and original stored-F32 L2 budget. Slots0..9, all bias, all36 F64 values, receipt columns and positive-zero bias bits remain protected. The running writer is snapshotted at entry and checked unchanged at completion.

The suite actually runs GCC and the original editor's frozen one-target stdlib branch with synthetic labels. It also tests all207 permitted F32 coefficients, signed zero/subnormal/max-finite encoding, 36 protected F64 words, compiled invalid config/slot0/negative-bias counterexamples, budgets, identity and authority refusal, duplicate JSON, symlinks, and existing-output preservation. Extreme-value fixtures are format tests, not training or model-stability claims. Multi-target NumPy and full APK-wrapper qualification are not executed.

Portable invocation from a checkout:

~~~sh
python -I tools/hcsn/mobile_razr_20261227/candidates/027/host_identity/tools/qualify_scoped_native_writer.py --repo-root /path/to/checkout --output-dir /path/outside/checkout/new-qualification --cc gcc
~~~

Use Python3.12 and GNU GCC with standard C headers/libm. The runner performs no network/package/device operations. The pinned original editor requirements are retained; its one-target fixture does not import NumPy. Full wrapper NumPy2.4.1 requirements remain unchanged.

Run the writer with --help for the required candidate-dir, frozen plan/request SHA, new output directory and explicit provenance label. Inputs are the unchanged wrapper's REBINDING-REQUIRED.json, head, binding and editor report. Caller reports do not attest independent training or held-out ground truth.

Exit0 means HOST_PARAMETER_SOURCE_VERIFIED_NOT_DEPLOYABLE. HOST-COMPLETE binds RESULT SHA while global_pass, QNN graph construction, RuntimeGeneration and business adoption stay false. Changed heads remain incompatible with the old bank. New native graphs, Android identity binding, independent held-out/deadline/cleanup, atomic adoption, deployment rollback and cold-start continuation remain separate gates.

The historical generator source/recipe gap remains recorded. This explicitly new scoped writer removes that missing historical script as a permanent implementation dependency for the supported overlay. All LOCAL-SYNTHETIC evidence is test-only and was not installed or adopted.

After qualification, 37 duplicate temporary C/compiled fixtures were removed: 24834875 logical file bytes. Exact original source, raw results/logs, source index and the single accepted synthetic source pair remain. CLEANUP-PLAN records each removed object's SHA; no other task directory was touched.
