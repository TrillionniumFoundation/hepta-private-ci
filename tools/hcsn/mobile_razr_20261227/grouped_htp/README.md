# Separate six-group production candidate

This candidate adds an independent native backend, JNI family, typed Java receipt consumer and 316-state numerical model. It does not select an App backend, update an APK, adopt weights, grant HIA authority or send Android input. Arithmetic remains the existing scalar FP32 operation. HMX execution is not established.

## Event and execution contract

The old 11-dense JNI names and Java classes remain available. Their native backend only factors the process-wide ADSP_LIBRARY_PATH lease into one shared implementation. The combined library must be the single loaded owner of both JNI families. Loading it beside an unmodified old library would leave two independent environment leases and is not an admitted configuration.

The grouped schema is hepta.htp-grouped-jni.receipt.v2; the backend is QNN237-HTP-custom-scalar-FP32-six-group. Java diagnostics use hepta.htp-grouped-java-owner.v2. Explicit beginEvent and finishEvent carry an already-admitted event ID plus the unchanged monotonic and elapsed-realtime bounds. TaskScope.requireAdmittedEvent must verify the actual App/HIA admission. It has no default implementation. The candidate's internal event_sequence is separate from admitted_event_id and cannot substitute for it.

| Physical group | Logical slots | Physical rows | Input columns |
| --- | --- | --- | --- |
| 0 | 0 | 64 | 32 |
| 1 | 1, 2, 3 | 192 | 64 |
| 2 | 4 | 64 | 64 |
| 3 | 5, 6, 7 | 192 | 64 |
| 4 | 8 | 64 | 64 |
| 5 | 9, 10 | 56 | 71 |

Each fresh physical execution has one physical receipt and an increasing physical_sequence. A cached call has a new slice receipt referencing that original sequence, physical_receipt=null, and envelope physical_sequence=0. It adds no physical execution or profile count. The affine check has group 6, 32 rows and physical sequence 1 and is counted separately.

The event stays active after logical slot 10. Only explicit finish can increment completed events, after 11 accepted slices and 6 fresh executions. Existing caller, original-deadline, artifact, parameter, output and release checks remain. A failure retires the numerical owner. Cleanup-pending retains the same reachable owner for retry; a deadline does not promise vendor-call return.

## Runtime and App wiring

grouped_runtime.c derives from the captured actual 027 loader, with isolated symbols and exact new custom-package pins. It keeps QNN 2.37 provider/build checks, Android file-descriptor loading, immutable file checks, original task lifetime and ordered release. The new backend owns HgqBank; the old backend continues to own LsqBank.

GroupedStemPhoneModel keeps the fixed parameter parsing and 316-state equations. The grouped factory and stepOwned add external event identity and explicit finish before numerical-result publication. Its distinct runtime profile creates a different model identity; old runtime state must not be relabeled as grouped state.

An actual App integration still must verify and load the combined JNI artifact and grouped packages, retain GroupedStemHtpDense before opening, implement TaskScope against existing live admission, preserve exact native receipt sinks, invoke loadGrouped/stepOwned with the real admitted ID and original bounds, and retain the original slot on cleanup-pending. Independent HIA action authority and business-state publication checks remain required.

## Build and checks

stage_native.py, patch_bridge.py and stage_java.py derive from pinned captured 027 files. BASELINE-INPUTS.json records their identities without private paths. run_host_contracts.py checks the real grouped bridge and JNI signatures with explicitly fake HOST backend/UID/clock callbacks. Typed-ledger tests use synthetic decoded receipts. None qualifies Android or HTP execution.

build_production.py reuses existing QNN/API31 compiler settings, the actual Android SDK jar and the compiled current 027 App jar. Outputs are an additions-only Java 8 jar and an ARM64 combined JNI library with 13 expected JNI exports and 16 KiB load alignment. The script performs no installation, SDK download, Git or device operation.

Production r2 passed full Java 8 compilation, actual JNI header generation, all 18 native C compilation units, ARM64 linking and the exact 13 JNI export gate. The first build stopped at a strictfp redundancy warning promoted by -Werror; that original failure is preserved separately. The successful build excludes only that lint warning and retains strictfp source and all other warning checks.

## Remaining qualification

The old11/grouped6 numerical runners need phone execution under the real App UID, fixed reference/tolerances, actual QNN execute/profile/release receipts, and separate initialization/steady-state timing. HOST callbacks cannot substitute. The production JNI/App path additionally needs end-to-end event admission, deadline, cancellation, finish and cleanup qualification. A standalone runner or compilation alone does not establish App integration.

This candidate claims no HMX, accepted FP16 substitution, speedup, full App usability or main-display isolation.

## This source bundle

The production directory contains the exact r2 compilation inputs. grouped-bank contains its six new bank/scheduler dependencies. OLD11-SHARED-LEASE.patch is the only modification to an existing old11 source file; all grouped interfaces/classes are additions. The original captured 027 baseline, existing Qualcomm SDK, actual Android jar and qualified native build records remain explicit external build inputs recorded by BASELINE-INPUTS.json. No vendor SDK binary is included.

On the final source snapshot, the explicit HOST fake backend/UID/clock bridge test passed 20 cases and 481 assertions; typed Java ledger tests passed 21 cases and 25 assertions. These are HOST-only tests.
