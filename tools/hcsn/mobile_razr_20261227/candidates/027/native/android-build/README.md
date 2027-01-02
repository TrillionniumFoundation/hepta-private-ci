# 027 fixed-baseline Android JNI build entry

## Current qualification

The complete build entry is `build_android_jni.py`. It is a HOST-side recipe for compiling the reviewed 027 dense JNI bridge with the existing authorized Android NDK and QNN headers. It does not contact or operate a device, download a toolchain, rebuild the two custom-op libraries, or execute its AArch64 output.

The HOST preflight/parser/refusal suite actually ran once against the pinned production inputs: **43 tests passed, zero failures/errors**. Its original result and both output streams are under `qualification-a1/`. These tests used synthetic ELF metadata solely to exercise the parser and blocked subprocess creation within each test. They did not compile Android code or load QNN.

| Qualification | State |
| --- | --- |
| Complete Python source parsed and materialized with exact Git identity | PASS |
| Frozen 20-input source preflight and refusal/parser tests | PASS, 43/43 |
| Original inputs unchanged after the suite | PASS |
| Capture of the current existing AI MAX NDK/QNN snapshot | NOT_EXECUTED |
| Actual Android AArch64 compiler/linker run | NOT_EXECUTED |
| APK packaging, App UID admission, QNN execution in the App | NOT_EXECUTED |
| Same-observation 1500 ms candidate window | NOT_QUALIFIED |
| Device operations by this recipe or suite | 0 |

A valid future build requires a newly observed input descriptor, the actual build output, and its completion marker. This source package contains no generated ARM library or placeholder binary hash.

## Fixed source and model boundary

The entry accepts the canonical 027 native directory:

```text
native/
  source/          # six pinned htpa production files
  derived-r4/      # four separately derived R4 bank/runtime files
  drafts/htpa_jni.draft.c
  android-build/  # this recipe and its HOST tests
```

The JNI filename remains `libhepta_leased316_htp.so`. Its sole JNI class is `org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpNative`. The final ELF must export exactly Allocate, Open, BeginEvent, Dense, Retire and Close through the six fixed JNI symbol names. The actual native Java declaration is separately SHA-pinned.

The source gate verifies six production files, four derived R4 files, the JNI source, seven frozen R4 helper/header files, the original parameter source and the Java declaration. The frozen helpers come from `research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/scalar/adapter/`. The parameter source is the original 910429-byte input with SHA256 `992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c`.

The head is fixed to `936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929`; the stem is `101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6`. The separate scoped parameter writer and its edited candidates are not accepted by this entry. A future head change requires a separately reviewed build identity and qualification.

Only the dense bridge is compiled. Java StrictMath F64 state/recurrence is preserved by the integration design. This build list contains neither the standalone probe nor the C recurrence implementation, synthetic backend, UID wrapper, or CPU dense fallback.

## Existing SDK snapshot

Create a local locations JSON with exactly four top-level fields:

- `schema`: `hepta.htp316.android-build-locations.v1`
- `paths`: the roles in the table below, each mapped to an existing absolute path
- `runtime`: the eight exact library filenames below, each mapped to an existing absolute path
- `historical_inputs`: the existing original `NATIVE_INPUTS_018.json` whose Git blob is `1b4b567a764b750344ae93598736f7be1e14967a`

| Path role | Existing input |
| --- | --- |
| android_clang | Original Android NDK r26c clang-17 executable |
| android_ld | Original ld.lld path; preserve the ld.lld invocation name |
| android_sysroot | Existing AArch64 Android sysroot |
| android_resource | Existing matching clang resource directory |
| qnn_headers | Existing QNN include root containing QnnSdkBuildId.h |
| jni_header | Actual historical Android build JNI header, SHA256 5df9074457c041b372f2c68ff646d6e8600cd673a223885e8df21c44c94ec667 |
| java | Real Java executable with jdk.compiler and jdk.jdeps modules |
| readelf | Real host ELF reader executable |
| nm | Real host dynamic-symbol reader executable |
| jni_md_header | Optional real platform header if the pinned jni.h requires it |

The runtime keys are `libQnnHtp.so`, `libQnnHtpPrepare.so`, `libQnnHtpV79Stub.so`, `libQnnSystem.so`, `libQnnHtpV79.so`, `libQnnHtpV79Skel.so`, `libHeptaFp32Prepare.so`, and `libHeptaFp32Htp.so`. Their byte lengths and SHA256 identities are fixed in the recipe and agree with the original R4/App artifact pins. They are verified as existing inputs; their bytes are neither rebuilt nor replaced.

The existing NDK clang, lld, API21 startup objects, historical JNI header and 28 known QNN headers are checked against the original 018 manifest. The exact SDK build ID is `v2.37.0.250724175447_124859`.

A complete historical SDK inventory was not available. Capture therefore records a **new observation** of all regular files and internal symlinks in the existing sysroot, clang-resource and QNN-header trees. It explicitly sets `historical_complete_inventory_claimed=false`. Missing prior full-tree inventory does not prevent a new verified snapshot. External symlinks, special files, changed known pins, added/changed snapshot files and duplicate JSON keys are refused.

Keep the descriptor and build output in new isolated locations outside the protected SDK/source trees. Capture performs no compiler invocation:

```sh
python3 /absolute/native/android-build/build_android_jni.py capture \
  --locations /absolute/audit/locations.json \
  --out /absolute/audit-observation/INPUTS.json
```

The returned descriptor identity is an observation, not Android build success. Review the exact descriptor and retain its actual SHA256 for the build command. No SDK headers or vendor binaries need to be committed with this source recipe.

## Actual build, when the existing inputs are reachable

Use real absolute paths and a new output directory. The following is command syntax, not an executed build:

```sh
python3 /absolute/native/android-build/build_android_jni.py build \
  --descriptor /absolute/audit-observation/INPUTS.json \
  --descriptor-sha256 ACTUAL_DESCRIPTOR_SHA256 \
  --native-root /absolute/checkout/tools/hcsn/mobile_razr_20261227/candidates/027/native \
  --r4-source /absolute/checkout/research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/scalar/adapter \
  --parameters /absolute/frozen/lsq_parameters.c \
  --native-java /absolute/LeasedStemHtpNative.java \
  --out /absolute/isolated-build-output
```

The entry verifies the complete descriptor and every fixed source before starting tools. Its own source bytes and identity are captured at build entry, before scanning the SDK. If that source changes during scanning, the build refuses before any compiler starts; the saved source is the original entry snapshot. Output protection includes the eight runtime-file parent directories and the historical input-manifest parent, as well as the SDK and source trees. It generates a real header using the actual Java compiler module with `-h -Xlint:all -Werror`, checks actual javap descriptors and the NativeDense constructor, and compiles the implementation against that generated header. It uses the original pinned Android clang and linker, target `aarch64-none-linux-android21`, the recorded sysroot/resource tree, strict floating-point flags and real QNN headers.

Eleven C translation units are compiled. Compiler dependency files are inspected so an undeclared consumed header is refused. Source snapshots, original source files and the full SDK descriptor are checked again before success is published.

The actual linker uses the fixed SONAME, an exact six-symbol export map, no undefined references, RELRO, immediate binding, a non-executable stack, and 16384-byte maximum/common page size. Both a direct ELF parser and actual readelf/nm output must confirm the result. The new JNI must be an AArch64 shared library with executable code, no executable entry point or interpreter, no writable-executable LOAD, 16 KiB-compatible LOAD alignment/congruence and exactly the six JNI exports. Its direct DT_NEEDED entries are restricted to Android libc/libdl/libm; QNN and HeptaFp32 are loaded by the pinned runtime code, not direct dependencies of this new DSO.

This gate covers the **new JNI**. It does not assert 16 KiB compatibility of unchanged vendor libraries, App admission, SDK graph execution, hardware arithmetic precision, or compliance with the original business deadline.

## Output and failure handling

A successful actual build produces:

| File | Meaning |
| --- | --- |
| libhepta_leased316_htp.so | Actual newly linked ARM64 JNI bytes |
| NATIVE-SOURCE-MANIFEST.json | Actual source snapshots, generated JNI header, observed header dependencies and fixed model identity |
| BUILD-MANIFEST.json | Actual JNI byte/SHA identity, exports, ELF evidence, source-manifest hash and eight runtime inputs |
| BUILD-RESULT.json | Actual command argv, status, timings, output-stream identities and result |
| BUILD-COMPLETE.json | Final binding of result, artifact manifest and JNI identity |

The artifact schema is `hepta.htp316.android-native-build.v1`. Packaging must require `BUILD-COMPLETE.json` and verify its referenced identities; an isolated passed field or an earlier partially written output is insufficient. `jni.source_manifest_sha256` binds the source manifest for the separate APK packaging step.

The runner records stdout/stderr and exit status for each process. A timeout kills only the process group it started and keeps the logs. Failures are retained with `passed=false`; original inputs and libraries are never cleaned by this recipe. SDK capture and ELF observations are not relabeled as runtime execution. App, QNN and device qualification fields remain false even after a successful ARM link.

## Reproduce the HOST refusal suite

The test runner requires the exact reviewed builder Git identity and the same fixed source inputs:

```sh
python3 /absolute/native/android-build/test_android_build_refusals.py \
  --builder /absolute/native/android-build/build_android_jni.py \
  --native-root /absolute/checkout/tools/hcsn/mobile_razr_20261227/candidates/027/native \
  --r4-source /absolute/checkout/research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/scalar/adapter \
  --parameters /absolute/frozen/lsq_parameters.c \
  --native-java /absolute/LeasedStemHtpNative.java \
  --out /absolute/new-HOST-RESULT.json
```

The suite checks actual pinned source preflight, parameter/head/Java mutations, full-tree inventory changes and symlink escapes, output overlap and existing-output preservation, malformed ELF layout/dependencies, and JNI descriptor mutations. Four added regression cases exercise all eight runtime parents, the historical-manifest parent, source mutation during a mocked descriptor scan, and preservation of the entry snapshot. Descriptor data in those isolated tests is synthetic; no SDK is loaded. The ELF fixture is data-only, is never executed or deployed and is not used as a build result.

The checked execution's result records the exact builder/runner Git and SHA256 identities and every frozen input hash. The original 43-test stderr lists every case. The entry is ready for review and later execution against the existing authorized toolchain; no Android build has occurred in this package.
