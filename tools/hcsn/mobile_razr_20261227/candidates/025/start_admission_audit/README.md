# 025 inherited Start admission: source audit and small HOST reproduction

This package contains the exact 1061-byte declared source of `GeneralAppStartModelAdmission`, three explicitly minimal collaborator fixtures, one eight-case harness, a portable packaging derivative of the original runner, and public evidence summaries. It contains no phone driver, APK, device-bound installation source, model weights, or large duplicate MainActivity/LocalModelEngine sources.

## What was established

The inherited gate requires `LocalRuntimeConfig.hcsnConfiguration()`. Its callback returns the old `HcsnModel` type, and the returned model must match the old `HCSN_RAZR_EDIT1` and `MODEL_SHA256` constants. A false configuration predicate is refused before invoking the callback. A null or different-checkpoint model is refused after that read.

The source review of MainActivity found the actual call between two `GeneralAppStartAttempt.requireRuntime` calls. Current control UI, owner-button, saved-mode, runtime, qualification-scope, budget, permission-preparation, and app-selection constraints remain on the path. A pre-handoff exception is passed to `rejectBeforeHandoff` and `failurePresentation` before the UI refreshes. The unretrieved StartAttempt body is not reconstructed here.

The actual 025 57-class delta and its unchanged-outside-delta qualification show that MainActivity, GeneralAppStartAttempt, GeneralAppStartModelAdmission, its VerifiedRead interface, and LocalModelEngine.RuntimeGeneration are inherited. LocalRuntimeConfig, ModelProfile, and LocalModelEngine are changed in 025. Therefore older implementations of those changed classes cannot establish the selected 316 configuration's actual behavior. See `START-CLASS-MAP.summary.json` for the per-class record and exact original evidence hashes.

## Existing test result and limits

The original local run compiled the exact gate source with the three declared fixtures and exercised eight cases: null configuration, false predicate, null callback, matching legacy model, different model hash, null model, original callback exception propagation, and the callback's declared return type. All eight cases passed in that original run.

`RESULT.summary.json` is a newly derived public summary of that existing result. It omits private execution paths and retains the original RESULT byte count and SHA256. It is not the original RESULT bytes. The original source and original result remain unchanged.

The test did not load the actual 025 LocalRuntimeConfig, run the actual 025 JAR, verify Android API/ABI compatibility, execute a phone task, reproduce StartAttempt persistence, or identify the current phone's actual refusal. The 316 profile's current predicate implementation, current engine callback body, and actual owner-attempt refusal remain necessary evidence. No 316 phone success or complete foundation-model capability is claimed.

## Optional reproduction from this directory

Requirements are Python 3 and a local Java installation with the `jdk.compiler` module. The original fixture test used Java 21 with source/target 8; its compact runtime did not support the `--release 8` symbol archive. This package does not provide an Android boot classpath.

```sh
python3 run_reproduction.py
```

The portable runner uses only paths inside this directory and creates a fresh `build-r1` output. It intentionally refuses an existing output directory. The exact gate and all four fixture/harness source files are unchanged. `PROVENANCE.json` records the original runner and the path/packaging changes in this derivative.

**The portable derivative was not executed while packaging this publication.** The existing eight-case result belongs to the original, hash-pinned runner. Publication verification checked only source byte identity, local path consistency, syntax, manifest hashes, and exclusion of private device identifiers. Tests were not repeated or expanded.

## Evidence custody

All published gate and fixture pins refer to exact source bytes. Public summaries and the portable runner have separate hashes and explicit derivation labels. `MANIFEST.json` lists every other file in this package. No private device serial, boot identifier, operation-lock identity, signing-support path, or raw app observation is included.
