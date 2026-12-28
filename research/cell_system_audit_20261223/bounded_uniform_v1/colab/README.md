# Colab development evidence: bounded Uniform observer v1

Request `cell-fcf2-bounded-uniform-20261223-v1` ran once on a newly allocated task-owned Colab CPU runtime. The router reached `COLLECTED`; the original owned runtime and kernel were released. The public receipt records one runtime allocation, one kernel allocation, one task submission, and one release attempt. It excludes account identities and private controller paths; the complete original response is retained privately.

## Observed result

The short qualification passed 128 prefix comparisons and 12 rejection cases. The frozen development protocol then completed all 12 streams of 512 steps with 12 arms, producing 144 policy rows and 48 observer profiles. Its status is `PASS`, with maximum recorded invariant violation `1.865174681370263e-14` and zero zero-evidence rejections. These are the original cloud artifacts; this packaging step did not rerun the experiment.

The qualification process elapsed time was 1.368892710 seconds, the development process 44.709239168 seconds, and the full task wrapper 46.111475915 seconds. Child CPU time was 45.529904 seconds; peak child RSS was 66,004 KiB on Linux. The recorded environment was Python 3.13.18, NumPy 2.4.6, and SciPy 1.16.3. Thread environment settings, actual entry points, return codes, and missing-artifact checks are in `CLOUD_EXECUTION.json`.

## Files and provenance

- `QUALIFICATION.json` and `development/` contain the unchanged scientific outputs, including the complete compressed raw trace and the protocol captured before execution.
- `logs/step-00.*` and `logs/step-01.*` contain the full qualification and development stdout/stderr. Both stderr files are intentionally empty.
- `SOURCE_MANIFEST.json` identifies all eleven frozen input files. `payload.tar.gz` is the original source payload, SHA-256 `c22e9576859ff92f1b2ac243da78d9dcc364eac709ccf81b9f4a7594d37a8f9d`.
- `UPLOAD_MANIFEST.json` records the scientific payload and the exact cloud wrapper identity. The latter has SHA-256 `d355e9d1c08fad8a9d703d163d571e1322d5ad54438ea30894c486f72856903c`; its original bytes are retained privately.
- `CLOUD_MANIFEST.json` is the unchanged cloud output manifest. `ARTIFACT_MAP.json` maps original archive member names to this directory. The original output archive is retained privately; it is not duplicated beside its extracted trace here.
- `ROUTER_RECEIPT_PUBLIC.json` is an explicitly labelled projection of the original controller response, with request/provision keys, state transitions, effect outcomes, owned-resource receipts, resource limits, and hashes.
- `FILES.json` identifies every other file in this directory.

## Reproducing the scientific computation

Extract `payload.tar.gz` into a fresh directory and verify its files against `SOURCE_MANIFEST.json`. Use Python with NumPy and SciPy, preferably the recorded versions and thread settings. From the extracted payload root, invoke the qualification and development entries and arguments recorded in `CLOUD_EXECUTION.json`. The development output directory must not already exist. A new reproduction must use a separate output directory; a new cloud execution requires a new request identifier. Do not replay the completed controller request.

## Interpretation boundaries

This is a fixed development experiment with two declared seeds and six families. Families reuse the two seed streams, so the twelve streams are not twelve independent meta-runs. The Uniform observers use the declared generating constants; the frozen Gaussian comparator uses estimated parameters and a different hypothesis class. Their state sizes and work differ. These results do not establish an equal-total-cost advantage, held-out evaluation, learned architecture superiority, native owner integration, or RSI. Held-out E runs, native calls, and new training runs were all zero. State-array byte counts exclude Python objects, model constants, transient arrays, and experiment traces; observer timing includes monitoring work.
