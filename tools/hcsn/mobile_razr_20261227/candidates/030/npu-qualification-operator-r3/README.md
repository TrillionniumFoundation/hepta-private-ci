# Original-owner numeric qualification operator (private HOST r3)

This candidate targets the actual installed production030 APK and the separately signed numeric test APK version3. Root is the only phone operator. This directory contains HOST source; creating and testing it performs no phone action. It was reconstructed from the pinned HOST originals after the cloud temporary workspace disappeared. It does not claim to reproduce the lost temporary draft byte for byte.

## Actual artifacts

- Main030: SHA256 ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e, version568766030.
- Same-owner r6 build: instrumentation-owner-build-r6/RESULT.json, 88929 bytes, SHA256 eb0fe3b3c49e3046d3a72be0303a1d7a85b35574547f68226d2047338ffd19e1.
- Signed test-v3: instrumentation-sign-r3/hepta-npu-qualification-r3.apk, 541276 bytes, SHA256 430a807ad913436c714d6af52b8a59f10882df5258074cc4577f6181e895d1f1.
- Signing result: instrumentation-sign-r3/RESULT.json, 10806 bytes, SHA256 89ba8387c2601f7d22d1b30369c342b07b70937edd69bf76031a42a44ba0cc08.
- Original production/test signing certificate: 202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5.
- Old11 probe DSO: 249384 bytes, SHA256 16da751d17ed40d60cddb6a3c0c3d7413e6447598d599c3d4a21871e26255cf3.
- Grouped6 probe DSO: 256224 bytes, SHA256 8954473d5002031d5f90f7298e9ce9c5a31cd44b3d6a18fdaf74a5b7e95eb8a7.

The 12 existing staged files are unchanged. In particular, old11 uses the actual signed027/028 custom prepare/DSP bytes c50f6714... / 84bcbaad..., not a rebuild presented as the installed baseline. The historical stage record retains its original028 APK identity. Installed030 is proved by its separate actual upgrade receipt and current package hashes.

The shell path remains /data/user/0/org.trillionnium.hepta.local/files/npu-instrumentation031-d1b5-r1. App arguments use the observed canonical /data/data alias. Both paths must identify the same device/inode/UID/mode/link/size and the same 12 SHA256 values. All staged files stay0444, owned by10481; candidate directories stay0700. The original Java canonical checks remain intact.

## Root execution sequence

All commands use the normal HOST Python interpreter with -B and these neighboring modules. Do not use Python -I for the script entrypoints: it would remove the sibling-module import path. The subprocesses used for HOST tests are separate Python processes, never adb.

1. Root supplies a new authority JSON with schema hepta.same-owner-qualification-authority030.v1 and exact main_apk_sha256, main_install_result, latest_release, controller, and guard refs. A ref contains only path, bytes, sha256. latest_release must be the actual current030 fully released helper state after the current business owner is cleaned. The old029 F1 record is deliberately rejected; changing its APK label is prohibited.
2. Run prepare_operator_input.py --authority AUTHORITY --authority-sha256 SHA --out ROOT/INPUT.json --for-install. This is HOST-only. It binds the actual030 installation, original stage, observed dual-root proof, actual r6 build and signed-v3 result.
3. Run install_test_v3.py --input INPUT --input-sha256 SHA --name FRESH --check-host. After root review, use a different fresh name with --install-once. It upgrades only the test APK v2 to v3 using one adb install -t -r --user0 operation. It never reinstalls Hepta or starts native execution. Original lock identity, both-user idle census, installed main/test identity, preferences, staged files, physical state, accessibility settings and actual service Binder are checked.
4. Add the real test_v3_install_result ref to a new authority file. Re-run prepare_operator_input.py without --for-install to produce a new numeric input. Existing inputs are never overwritten.
5. Run run_qualification.py --input INPUT --input-sha256 SHA --name FRESH --mode old11 --events-per-case 2 --check-host. Then use a new name with --preflight-only. This only verifies Java identities/paths; it must not count as numerical qualification.
6. After root review, run the same script with --numeric-once. Sequence: old11 smoke (2 events per case), grouped6 smoke (2), old11 full (0 means full), grouped6 full (0). Every next leg needs the actual preceding successful RESULT.json in a new authority/input predecessor ref. The next leg cannot start on a failed or Java-only result.
7. compare_instrumented_runs.py --old OLD_LEG_DIR --grouped GROUPED_LEG_DIR --build-result ROOT/instrumentation-owner-build-r6/RESULT.json --out FRESH_PAIR.json reads evidence only. Compare the full legs for the full qualification conclusion.

Each phone step requires a new operation directory and one durable launch. No automatic execution retry, install retry, process kill, reboot, namespace or SELinux change is provided. Standard am instrument --user0 -w -r runs in the ordinary target App process. It has no Activity, UI input, new HIA business task, or permission-grant command. Android target Application initialization still occurs.

The default budget is300 seconds and can be explicitly selected between30 and600 when making the input. One device-boottime deadline is computed before the native call and passed unchanged through Java, JNI, QNN events, receipts and cleanup ownership. It is never extended to admit later inference. HOST transport timeout preserves the original detached adb transport and App owner.

## Three independent completion conditions

A passing leg requires the exact numerical suite, positive original-resource cleanup, and all postconditions including actual accessibility binding. Initial runtime/context/affine/warmup costs and steady-state timing remain distinct. The original numerical tolerance is atol=rtol=3e-5. Smoke is12 events /5316 compared scalars; full is1344 /595392. Every event retains11 logical dense slices. Physical executions are11 or6, with affine/warmup counted separately.

The numerical result and all five raw evidence files are collected before the pair comparator can pass. Source identity, actual App UID10481, non-main original worker, ordinary untrusted_app SELinux domain, nonce, mapped DSO, model/fixture identities, original deadline, fresh physical receipts, logical slice associations, profileFree receipts, tensor sizes and binary/JSON coordinates are validated. A passing count alone is insufficient.

If numerical validation or evidence collection fails after positive original cleanup, the finally path still observes original instrumentation completion and restores the original Hepta service when safe. It preserves the numerical failure.

## Unknown cleanup and original owner

Any object at ROOT/INSTRUMENTATION-UNKNOWN-CLEANUP.json, including a broken symlink, blocks every ordinary phone command. Permission or other lstat errors also block. Only FileNotFoundError means absent. Existing latch objects are never overwritten.

Native test-v3 retains the original Java onStart worker and its static native resource objects when cleanup is unknown. Completed release stages are not replayed. It does not call finish until its same-owner native cleanup status is positive. The original failed numeric RESULT stays failed.

Root can use recover_owner.py with the original input, --run-dir ORIGINAL_LEG, --expected-latch-sha256 SHA, a new --name, and --operation status. This route permits only its bounded, explicitly scoped reads under the exact original latch and lock. It binds the original owner journal, boot, nonce, deadline, PID/start ticks/TID/UID, ordinary App domain, actual mapped DSO inode and bytes. Missing owner or inaccessible original process information stays unknown; no alternate privileged route is used.

For one explicit request, use --operation retry-once --request-sequence N, where N is the exact next original Java wait slot. A request requires a retained live original worker, an immutable native state with inflight=false, and an exact matching wait receipt. It publishes one0600 singly linked cleanup request atomically to the original output directory. No context creation, graph execution, new instrumentation, inference retry or deadline update is exposed. Publication is not acceptance or release success. Read a fresh status afterward. At most32 request slots are available.

If a QNN API blocks, the original worker cannot service another request. Its last durable journal may say inflight=true, or no cleanup journal may exist if execution itself has not returned. Status reports this uncertainty and refuses retry. There is no hard API return bound, cancellation claim or process-exit substitute for cleanup.

Recovery never clears the global latch, restores services, promotes the original numeric failure, or starts another leg. Root must review the positive native state, the original completed wrapper, original instrumentation exit and current full idle census before explicitly resolving the global block. If a real pending cleanup occurs, retain all original files/libraries and finish the single-component service restoration from the original before-snapshot only after that verified completion. A new instrumentation instance cannot replace the original resource owner.

## Accessibility observation and recovery

Both-user enabled-component sets and global flags are captured before instrumentation, plus dumpsys accessibility and the actual Hepta ServiceRecord/Binder. Text mentions and stale ConnectionRecords do not qualify as a bound service. Validation requires the actual target UID process, BIND_ACCESSIBILITY_SERVICE, live BinderProxy, requested/received/hasBound and system1000 client.

After positive native cleanup (or explicit Java-only exclusion), the operator first requires the original instrumentation PID to be absent and the original instrumentation record to be gone. Process absence is only a lifecycle condition; it is never QNN cleanup proof. A full current idle/physical/preferences census precedes the one allowed service-setting restoration.

If this test removed the original Hepta component, the operator appends only that component to the then-current user0 list. It preserves all non-Hepta services and the global flag. It refuses to write if any other component, user10 state, global flag or unrelated binding transition changed. It rechecks settings immediately before the write. There is at most one write and six bounded Binder observations. A missing Binder or any mismatch makes the leg fail; there is no second blind settings write.

The forensic originals locate the first observed missing live Hepta ServiceRecord between HOST monotonic51785.831933574 (before the first Java-only test) and51790.641892568 (after). That test did not capture secure settings; the precise enabled-list removal instant is therefore not proved. Later root observation found only Motorola enabled, and root restored Hepta and independently verified its Binder. AOSP standard instrumentation force-stop and accessibility package-force-stop handling describe a compatible mechanism, not a proved byte-identical Motorola implementation. The old preference-only preservation claim is not an accessibility-preservation claim.

## Validation and hardware limits

The r6 C HOST tests cover partial release and no double-free, ownership/deadline/request rejection, actual control-destructor failure and runtime-close failure with synthetic vendor callbacks. They are not phone performance measurements.

The operator adds independent actual-fixture parser/hard-lock checks, original-owner and failure-flow tests, and tests of the real service restoration function with synthetic phone observations/writer. Original failed test records remain preserved. Final counts and source hashes are in the manifest and actual RESULT files.

Current custom HTP math is scalar FP32. hmx_executed remains false. Six physical groups instead of11 does not prove speedup or sufficient use of Hexagon. Positive QNN profile3004 timing proves only the documented accelerator execution observation, not HMX execution or hardware precision.

A native QNN FullyConnected/MatMul or HMX successor needs its own actual V79 operator/precision qualification, real execute/free profiles, unchanged numerical thresholds, and end-to-end initialization plus steady-state measurements. Existing FP16-weight and FP16-output experiments violated the original tolerance; they cannot be relabeled as passing FP32. Any materially different precision/trained weights require a new explicit model/version qualification, not silent replacement of this baseline. A weight edit must bind new weight identities and an actually supported update/rebuild path for installed QAIRT2.37; later SDK features are not evidence for this installed runtime.

No actual old11/grouped6 phone numerical pass, HMX execution, full model capability, or NPU speedup is claimed by this HOST deliverable.


## Source records for the lifecycle finding

Original HOST evidence (all preserved separately; no changed labels):

- test-v2-install029-once-r1/RESULT.json, 166083 bytes, SHA e0d7608edc950b3b6b8450ea70fe29af2ebd4acd93fc49c590c669814c2cc015.
- java-preflight029-old11-once-r1/RESULT.json, 109222 bytes, SHA f31a80530725e1606cd268757222c28f952a52e57d3790fdeac37488feadb5a2.
- java-preflight029-dualroot-old11-once-r1/RESULT.json, 122541 bytes, SHA 5ed796401438fd1923ba353aaddc8ada6e26d2aa7a2174b19cfd1f10deb7a0bb.
- java-preflight029-dualroot-old11-once-r1/JAVA-OBSERVATION.json, 4308 bytes, SHA 970e8621c8566bf3038260b25deda6ca70c4a1e9b38224b58da6f3d78b10e290.
- The actual restored accessibility dump is15244 bytes /1e31f5e7fbf90b284dd4b7c068d38f9fcc42bf69f8577795ffe66808cbd272fd; the actual services dump is35541 bytes /91ae79c9c32618184119c405e01ae9cb715b1402a7a6610fecdb845c0886cdde. Both are copied unchanged into actual-a11y-fixture and used by the HOST parser tests.

Primary framework references:

- https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/am/ActivityManagerService.java
- https://android.googlesource.com/platform/frameworks/base/+/master/services/accessibility/java/com/android/server/accessibility/AccessibilityManagerService.java

These framework branches support the mechanism analysis only. They are not evidence that the Motorola build is byte-identical.

The original dual-root/refusal/accessibility evidence archive has SHA256 06c73f2585bef11b8404790be1ad511f34ee5b49336b392d39e875eb386a3b31 and Library ID libfile_fde3_f-696e46f445008191b151bdb4992bf09f_8da960a3c0b48191a74898256d846263.

## Minimal r3 selector preservation

The installed-test-only v3 installer already captures both-user files/general-app-choice.v1.json dynamically. The r3 numeric runner now uses that same helper before instrumentation, after the original worker exits, and after service restoration. Values are compared to this operation\x27s fresh snapshot; no PhoneManager/Calculator package is hardcoded in runtime admission. R2 and its manifest remain unchanged. JNI, signed APK, math, cleanup protocol, physical guards and test scope are unchanged. Only the existing owner/failure-flow test is repeated for this concrete integration delta; its phone writer remains synthetic.

ExplicitReadOnly uses a separate files/explicit-profile-choice.v2.json store (schema hepta.explicit-profile-preference.v2; capability readonly_home.v1; fields schema, capability, choice_wire, target_wire, target_sha256). It is not covered by the original four prefs and is not General. The final r3 shared selections() captures both this file and files/general-app-choice.v1.json for users0 and10, keyed separately by user and path. Both installer and numeric runner compare fresh current bytes/absence before and after; values are never inferred from prior F1 or a fixed target. ACTUAL030-SELECTION-STORES.json pins the actual consumer and its original source excerpts.
