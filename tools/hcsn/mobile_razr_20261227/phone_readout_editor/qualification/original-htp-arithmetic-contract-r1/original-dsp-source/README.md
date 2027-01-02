# Hepta Dense316 scalar FP32 candidate (R4: BASIC profiling)

This source-only tree reproduces the Hexagon V79 scalar candidate and its ARM prepare metadata, Android numerical adapter, and HOST qualification. It contains no Qualcomm or Android SDK binaries, no model parameter bytes, no private fixture originals, and no phone staging or control scripts.

## Status

A1 registered both packages but failed the first graph finalize with QNN error 1002: the optimizer selected PlainFloat_TCM inputs and the package only registered DDR inputs. R2 repaired all 16 independent DDR/TCM combinations and explicit flat layouts; all 12 device graphs then finalized successfully.

R2's first affine execution returned 6006, with zero successful execution receipts or positive hardware-profile events. The official QNN error namespace maps 6006 to QNN_GRAPH_ERROR_SET_PROFILE. The forwarding log's DMA wording does not establish a tensor-DMA root cause.

R4 changes exactly one adapter token: QNN_PROFILE_LEVEL_DETAILED becomes QNN_PROFILE_LEVEL_BASIC. Both op packages, tensor memory policy, FP32 arithmetic, model data and all other adapter code remain identical to R2. QnnHtpProfile.h documents accelerator microseconds event 3004 for both levels. The adapter still requires a complete bounded profile tree and a positive actual 3004 event for every accepted execute; no null profile or synthetic event is used in the real adapter.

R4 HOST full fixtures passed 1344 events, 14784 model dense calls and 595392 scalar comparisons with zero violations at atol = rtol = 3e-5. Its BASIC-specific HOST graph test passed 3434 assertions. These tests load no QNN runtime. **R4 actual device execution, numerical/profile gate and timing/cleanup qualification remain pending.** No HVX, HMX or NPU performance benefit is claimed for this scalar candidate.

## External inputs

Use the matching licensed toolchains and exact authorized private inputs listed in private_input_identities.json:

- QAIRT / QNN 2.37.0.250724 headers and matching ARM64 runtime libraries.
- Hexagon SDK 6.4.0.2 and official Tools 19.0.04. The compiler binary hash is enforced by build.py.
- Android NDK r26c (26.2.11394342), including its clang 17, ld.lld, complete sysroot and clang resource directory.
- The original exported lsq_parameters.c and both private F64 fixtures.

The QNN 2.37 V79 example makefile recommends Tools 8.8.02. This candidate uses official 19.0.04 and records that version difference. Successful compilation does not establish all runtime compatibility.

The official source locations used to obtain selected SDK members are documented below; this tree never downloads them or bypasses login/licensing requirements:

- https://softwarecenter.qualcomm.com/api/download/software/sdks/Hexagon_SDK/Linux/Debian/6.4.0.2/Hexagon_SDK_lnx.zip
- https://softwarecenter.qualcomm.com/api/download/software/sdks/Qualcomm_AI_Runtime_Community/All/2.37.0.250724/v2.37.0.250724.zip
- https://dl.google.com/android/repository/android-ndk-r26c-linux.zip

## Build

Run python3 build.py --help for the argument list. A build uses the build action plus --out, --qairt, --parameters-c, --hexagon-sdk, --hexagon-tools, --android-clang, --android-ld, --android-sysroot, --android-resource and --qnn-native. Point --android-ld at the ld.lld entry, preserving that filename. The generic lld filename does not select the ELF linker driver correctly.

Output must be outside this release tree. The builder refuses an output directory inside it so that copied private parameter bytes cannot enter this source-only tree. It writes all arguments and return codes to REPRODUCE.json in that output directory. No shell command strings are evaluated.

The builder compiles DSP and ARM packages, verifies all 32 concrete DSP/ARM type registrations and the scalar FP32 / nonexecuting ARM machine code, regenerates both custom-package pins, and compiles the AArch64 standalone adapter. The six original SDK dependency pins remain fixed in the adapter. A new build may have different binary hashes because source paths enter compiler metadata; generated pins bind the actual rebuilt bytes. Do not reuse an adapter generated for different custom packages.

## HOST qualification

Use the qualify action with --out, --qairt, --parameters-c, --fixture and --phone-reference. It verifies all authorized private-input sizes/hashes and runs the complete original 316-state numerical fixture and graph failure tests. No Qualcomm runtime is loaded and no device is touched.

The graph test uses a synthetic QNN function table and labels its profile data synthetic. It checks tensor sizes/order, missing outputs/profiles, negative FP16/FMA probes, original absolute-deadline behavior and partial-construction cleanup. It cannot establish DSP execution or VTCM placement on a phone.

## Runtime contract

See RUNTIME_CONTRACT.md. The adapter accepts exactly nine named argument pairs and requires an original CLOCK_BOOTTIME deadline supplied by its owning test session. It neither grants App/HIA authority nor creates a new business-session deadline. The source-only builder does not stage or execute on a phone.

## Files

scalar/dsp and scalar/prepare contain the custom packages. scalar/adapter contains the numerical adapter without parameters or generated pins. tests contains the HOST test sources. evidence contains small source/ELF/test summaries and frozen artifact identities. MANIFEST.json identifies every public source file; private source locations remain outside this tree.
