# Explicit Android API31 native recipe correction

This isolated entry corrects a target-level mismatch in the original 027 recipe. It does not replace the frozen original recipe or historical input manifest, and does not change model parameters, QNN headers, the eight runtime identities, JNI methods, ELF checks, floating-point flags or output isolation.

The restored original 018 producer is `tools/hcsn/mobile_razr_20261227/native/qnn/build_arm64.py`, Git blob `4e483e19d6c316926c587d6b7540e446c478fbf7`. Its actual target is `aarch64-linux-android31`; it selects the frozen shared startup objects through an explicit `--crt-dir` and `-B` override. The historical `NATIVE_INPUTS_018.json` does not label those startup objects as API21. The original 027 recipe nevertheless checked these hashes under `usr/lib/aarch64-linux-android/21`, and the real first capture refused that mismatch before any compiler ran.

## Exactly scoped correction

`API31-ONLY.diff` contains five text replacements:

- Target becomes `aarch64-none-linux-android31`.
- Startup objects are read from `usr/lib/aarch64-linux-android/31`.
- The startup refusal label says API31.
- The generated C guard requires `__ANDROID_API__ == 31`.
- The guard diagnostic says API31.

Every other producer byte is unchanged. The original 018 startup hashes remain mandatory. An API31 file with an unrecognized hash is rejected; missing API31 files do not fall back to API21 or to a different target. An old API21 descriptor cannot be reused.

## Actual build prerequisites

Root must independently observe the following real API31 files before starting this recipe:

| File | Bytes | Original SHA256 |
| --- | ---: | --- |
| `crtbegin_so.o` | 3688 | `17ff905ff94f31c0e51c6975b6111064e2655bba5c29a514a0734e757141ee81` |
| `crtend_so.o` | 840 | `60ac71634f21a7b2ba70e0c60deaaeee2058f4aa06b7000dc63677771a87c3b6` |

The same sysroot must also provide the actual API31 `libc.so`, `libdl.so` and `libm.so` linker inputs and its normal common-ABI files. The existing NDK clang resource directory and its AArch64 builtins remain required. Capture records the complete current trees. Copying API31 startup objects into an API21 directory is not an allowed recovery procedure.

The R4 numerical adapter was compiled as an API21 PIE. Its mathematical source and runtime-library identities can remain inputs to this new JNI build, but the earlier PIE build does not establish the identity or compatibility of the new shared-library startup objects. The new build must run all actual Java/NDK/link/readelf checks itself.

Run a new `capture` with this entry and a fresh output. Then pass that exact new descriptor and its actual SHA256 to `build`. All ordinary arguments are unchanged from the original entry. Do not overwrite or relabel the refused API21 attempt.

## Producer and APK boundaries

The schema families and completion-marker binding remain unchanged; the descriptor, native source manifest and build manifest now explicitly identify `aarch64-none-linux-android31`. The APK packager must pin this exact new producer, require that exact target and continue rejecting scoped model-candidate build schemas. If an earlier APK advertises a minimum Android API below 31, the new package must explicitly raise that minimum to 31 and use the corresponding D8 minimum, or refuse packaging. Other manifest permissions and components remain frozen.

The final JNI still has the exact six native exports and the original stem/head identities. A successful build is not evidence of actual App UID loading, QNN graph execution, HIA admission or business operation success.

## Focused validation

`test_api31_crt.py` executes only 12 checks specific to this correction. It verifies exact patch scope, rejects an old API21 descriptor, exercises API31 selection and unchanged size/hash refusals with synthetic SDK identity routing, and invokes the actual HOST preprocessor to accept Android/AArch64/API31 and reject API21, API30, a non-AArch64 target and a non-Android target.

The five preprocessor commands remove only the two unavailable JNI include directives to test the target preprocessor branch; they do not compile or qualify a JNI ABI. Actual JNI headers and the ARM64 compiler remain mandatory in the real build. The original 43 HOST cases were not repeated. This focused qualification performs no Android compiler invocation, QNN call or phone operation.

The original stdout, stderr and exact execution command are retained in `qualification-a1.stdout`, `qualification-a1.stderr` and `qualification-a1.EXEC.json`; per-command preprocessor streams are under `qualification-a1/`.
