# Original 32-case IV migration replay

This is a **source-only, not-yet-executed replay protocol** until root publishes its exact bytes, freezes an external source manifest, and authorizes one run. It uses the actual IV-W HIA library already built and qualified by 58 fixed native calls.

It restores every original fit case from the fixed known-noise study: eight seed indices, four declared amplitudes, 128 observed rows per case. It copies `W=U` into the new 26-byte ABI and makes one actual native call per case. Expected output is mechanically encoded from the previously stored host IV statistics and coefficient bytes. No original study module is imported. No host moment fit, teacher, new input stream, rollout or metric is executed.

The capsule contains five Python files plus `protocol.json`, `README.md` and `CONTRACT_ZH.md`. Its manifest schema is `hepta.native-iv-migration.source.v1`, with `publication_commit` and a `files` mapping of the exact eight basenames to `bytes` and `sha256`. The launcher verifies every byte before compiling project helpers into a unique package. The native caller is compiled separately from its externally pinned original source bytes.

After publication and explicit execution authorization:

```sh
python -B run.py \
  --manifest /absolute/migration/SOURCE_MANIFEST.json \
  --source-pin EXTERNAL_MIGRATION_MANIFEST_SHA256 \
  --study-root /absolute/known_noise_identification/result-v1 \
  --native-source-root /absolute/native_iv_native/source-v1/source \
  --native-manifest /absolute/native_iv_native/source-v1/SOURCE_MANIFEST.json \
  --build /absolute/native_iv_native/build-v1 \
  --qualification-root /absolute/native_iv_native/qualification-v1 \
  --output /absolute/new-migration-result
```

There is no seed selector, retry mode, candidate replacement or new build. Output must be fresh and outside all source/dependency/study directories. Preserve failures without rerunning. `RESULT.json` binds retained input snapshots, the native raw trace with all guards, case comparisons and cost records. Root must externally pin the result before independent offline review.

A passing replay would close the implementation-specific gap that the **original 32-case IV estimates were calculated only on the host**. It would not add independent quality evidence, improve the original measured scores, establish instrument validity online, or qualify owner admission.
