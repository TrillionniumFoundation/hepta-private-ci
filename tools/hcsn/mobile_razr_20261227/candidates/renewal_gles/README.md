> Device update: the standalone Adreno 830 numeric probe has now passed. See [DEVICE-NUMERIC-ACCEPTANCE.md](DEVICE-NUMERIC-ACCEPTANCE.md) and the exact original [DEVICE-NUMERIC-RESULT.json](DEVICE-NUMERIC-RESULT.json). The HOST freeze and interface files retain their original pre-device state. App policy integration is still pending.

# HCSN renewal stem: isolated Adreno dense / F64-state candidate

This is an uninstalled numerical backend for the existing 2×64 research stem. It is not a trained language model or an Android UI policy. The available checkpoint contains 37,380 F32 parameters and 30 F64 parameters, with numeric32 inputs, 316 continuous state values, 71 readout features and 28 numeric outputs. No weights were changed or trained here.

The exact exported model is 151,768 bytes, SHA256 `101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6`. Its source checkpoint is the existing leased-stem research model. The source encoder is `explicit-numeric32-box-v1`; the contract is `typed-receipt-memory-v1;other-six-families-numeric-v1`. These names do not establish compatibility with the current phone agent's feature32 or action-head meanings.

## Computation and identity

All ten matrix operations in one event use the Adreno GLES 3.1 FP32 compute kernel: input projection; drive, time, gate and output projection for each of two layers; and readout. The dense matrices remain resident in one SSBO. Inputs and each dense result cross an explicit F32 boundary.

Normalization, HCSN nonlinear updates, both 128-value boundary/ready arrays, 60 slow-memory values, memory rates/weights, receipt frontier and physical clock stay in Java strict F64. The HOST source gate verifies the original F64 state/reader/validation blocks and the entire step body after inverting only the six source-level dense call sites. The old CPU matrix implementation is removed from production. The internal mock kernel exists only in tests and has an explicit HOST-only identity.

The mixed runtime/core identity includes the numerical contract, shader SHA, observed GL vendor/renderer/version/shading language and capacities, explicit EGL lease mode, Java runtime and architecture. It uses separate identity domains from the F64 reference and Python/HIA source. A readout-only edit changes model identity while preserving the same mixed runtime/core; a core edit, shader/driver/runtime profile change or different precision contract produces a different core identity. It cannot relabel a reference F64 state as a mixed state.

GLSL high-precision arithmetic permits implementation differences in rounding and multiplication/addition. Separate-rounding and FMA HOST simulations are tests, not a guarantee about a specific Adreno driver. The actual device must pass the fixed numerical comparison before any proposed adoption.

## Explicit EGL ownership

`loadShared(payload, sha, boundLegacyGpuClass, originalDeadlineNanos)` resolves and checks the exact passed legacy class/loader, then borrows the unchanged `HcsnGpuForward.acquireDisplay/releaseDisplay` lease. Method/loader mismatch or reflection failure rejects initialization. It does not silently initialize an independent display.

`loadStandalone(payload, sha, originalDeadlineNanos)` is a separate explicit mode. It requires shell UID 2000, a process name matching `hepta-renewal-gles-[0-9a-f]{32}`, and a classpath without the legacy GPU class. Missing a class alone never authorizes this mode. Multiple new instances in that isolated process share their own lease.

Construction, each dense call and cleanup bind the owned context and restore the prior context/API. Cleanup deletes only the owned GL objects, pbuffer and context, then returns its exact display lease. The new backend never calls `eglReleaseThread`, which could detach another client's context. It does not modify the old production GPU class.

These claims cover the explicitly bound legacy/new lease protocol. The independent candidate is not an App-wide replacement for ownership of arbitrary unrelated EGL clients.

## Original deadline and retirement

The caller supplies one absolute event deadline. Every one of the ten dense operations receives that exact value; no layer, readback or failure creates a new deadline. The numerical probe uses one original deadline for construction and all fixture events.

A request to retire changes an atomic lifecycle flag without freeing an in-flight GPU object. The original owner drains the existing GL call; a result arriving after retirement or the original deadline is discarded, and owner-thread cleanup follows. Return acceptance linearizes at the RUNNING→IDLE CAS. This is a numerical return boundary, not HIA/Cell adoption authority.

A blocked driver is not an interruptible hard timeout. This implementation does not claim that the Java deadline can preempt a stuck `glFinish`. Invalid inputs, invalid state, failed kernels, late readbacks and retirement have no CPU matrix fallback.

## Completed HOST checks

| Scope | Actual result |
| --- | --- |
| Production Java 8 and Android bootclasspath compilation | Passed |
| Original F64 equations/state/reader preservation | 20 source invariants passed |
| Two HOST FP32 dense simulations against all 1,344 original synthetic events | Passed; 557,760 scalar comparisons per profile |
| Worst absolute state / feature / output errors across those profiles | 8.56e-8 / 4.85e-7 / 4.05e-7 |
| Receipt frontier and F64 physical clock | Exact comparisons passed |
| Wrong core/runtime, readout-only edit, malformed payload/state/input, deadline, concurrent retirement and cleanup failures | Passed in the actual mixed class with explicitly injected HOST kernels |
| Actual new GL producer plus actual unchanged 019 legacy lease class under mock EGL/GLES | 107 lifecycle checks passed |
| Complete standalone entry under HOST mock EGL/GLES | 1,344 events / 13,440 mock dispatches / cleanup passed |
| Actual Adreno or phone execution | Not run |

The many per-coordinate and per-dispatch assertions are not counted as Android business tests. The mock entry's raw report identifies HOST MOCK in the runtime profile and must not be reused as device evidence.

## Build artifacts and DEX

The standalone DEX contains the new core and numerical main, with no old GPU, model, SDK or test/mock binaries. Existing qualified core class bytes are unchanged in the probe class JAR.

Canonical D8 at min API 28 emits one `AtomicReference.compareAndSet` backport class. Its exact single method, flags, register counts and 16 DEX code units (10 instructions) are checked, including its original CAS/get/identity-retry behavior and six corrupted variants. It contains no matrix or GL work. The first inventory gate failure and the next checker-name typo failure remain recorded; the final check does not permit arbitrary generated classes.

Build and test recipes use only the canonical 013 JDK/Android/D8 dependencies. They do not download libraries or package third-party SDK binaries. All files and prerequisites are pinned in the manifests.

## Minimal device probe interface — not executed

The operator stages exactly the three artifacts named in `PROBE-INTERFACE.json`: the standalone DEX JAR, the pinned model payload and the pinned F64 synthetic reference. The staged DEX should be read-only before loading. The entry is:

```text
CLASSPATH=<staged numeric DEX JAR>
/system/bin/app_process /system/bin --nice-name=hepta-renewal-gles-<32 lowercase hex>
  org.trillionnium.hepta.hcsn.renewal.LeasedStemGlesProbe
  <model path> <model SHA256> <reference path> <reference SHA256>
  <one original budget in milliseconds> <portable core SHA256>
```

The six main arguments and budget range are exact. The command is an interface description, not an executed phone command. It creates only an offscreen EGL pbuffer in a dedicated numeric process. It does not create an Android virtual display, launch an app, access accessibility, inject input, use an external model, select a business provider or write model weights.

A successful standalone run would establish only device numerical agreement and cleanup for this explicit process/driver profile. App UID/shared-context execution, current phone feature semantics, the action-head ABI, Cell/HIA/owner adoption, learned UI/text encoding and business workflows remain separate requirements.

## External technical references

- Khronos EGL 1.4, initialization/termination: https://registry.khronos.org/EGL/specs/eglspec.1.4.pdf . Repeated initialization does not count independent owners; terminating a display affects its resources. This is why modes share one explicit lease.
- Khronos GLSL ES 3.10, precision and arithmetic: https://registry.khronos.org/OpenGL/specs/es/3.1/GLSL_ES_Specification_3.10.withchanges.pdf . Driver arithmetic identity and an actual-device numerical check are necessary.

No App/APK, frozen JD repair, F64 reference artifact, signature, installed model selector or phone state was changed by this component.
