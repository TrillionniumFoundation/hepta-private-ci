## Why

The direct-backend review test hard-codes Core v9 as an unsupported future schema. Current main supports v1–v8, so v9 is still the correct negative case there. A pinned integration candidate, `0de5657a80f96b138525ac7ee9ce11712a83a10d`, adds v9 support and makes that unchanged test fail.

## Change

Derive the future schema as one greater than the maximum explicitly reviewed `CORE_SCHEMAS` version. This remains v9 on the current main base and becomes v10 on the integration candidate. All four negative cases and the existing `E_HIA_PROGRAM_PROFILE` exception assertion remain intact. Compiler behavior and supported types are unchanged.

## Validation

On an isolated, Git-blob-verified projection of the pinned candidate: the original test failed only for the schema case; the patch passed all three original `DirectNativeProfileReview` tests with zero skips. The initial incomplete resource projection and its errors are retained separately.

On a separate cloud projection of current main `8766ad36c5ef20ed292fa996316de0b7e9d995ca`, all 194 original source blobs were verified before applying the same test patch. All three class tests passed with zero skips; the actual supported set remained v1–v8 and the derived future version was 9. This is a limited test result, not full-suite or compiler release qualification. Independent desktop main attempts retain their own unobserved outcomes and are not inferred complete from the cloud result.
