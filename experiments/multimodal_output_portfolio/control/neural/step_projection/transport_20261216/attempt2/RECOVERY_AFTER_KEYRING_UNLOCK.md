# Attempt 2 artifact recovery after local keyring unlock

## Current evidence

The frozen scientific job finished with provider exit code 0 and stopped process group. The verified stdout reports scientific_complete=true. No quality, generalization, or projection-benefit conclusion has been made because the 17 ZIP artifacts and two JSON transport files are not yet cached.

- Transport request: `ndu-generator-step-projection-20261216-attempt2`.
- Scientific request inside the unchanged source: `ndu-generator-step-projection-20261215-v1`.
- Provider provision key: `hc-5b425d9f20ec0bd2f159f70d0159a5b0345504ea`.
- Adapter job: `b41fd542-fcf8-4e60-9016-5abd8bfecb11`.
- Source SHA256: `6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866`.
- Provider manifest: 4,872 bytes, SHA256 `556af5468101d280f94654e212f760d6242cc1c71cc71e6e4bf83307589b7013`.
- Provider terminal: 648 bytes, SHA256 `0547e5290b9a0072674dffa9e5adc536b5719c9c4a80e4f89449a7b52ab845ab`.
- Original execute envelope: 5,418 bytes, SHA256 `4ff04ad0ffa1548019a556f77a0f8580e0ada3616bab4a352d4e81e8e3aa045e`.
- All 21 provider files total 529,038,644 bytes, including stdout (444 bytes) and stderr (0 bytes).
- The actual provider-cache verifier ran against these exact anchors on ROG and returned exit 1: 2 files available, 19 missing, integrity_complete=false. Report SHA256 `64d7c3586670dec2544493e9b3979d41360bf8854d25f085b125af39d52f8518`.

A subsequent supported account check returned `AUTH_KEYRING_LOCKED`. The preceding same-job status returned retained evidence with `refresh_error=AuthRequired`. No new cloud job was submitted. Runtime release is unverified and has not been attempted through a bypass.

The earlier three artifact-cache events record only OSError type for ZIP 00, 01, and 02. Their exception messages were not retained. Their relation to the later keyring lock is unknown. A current read-only local check found unlimited RLIMIT_FSIZE, writable task/cache directories, approximately 39.9 GB available on their filesystem, and 12.1 GB available in /tmp.

## Required local user action

Unlock the existing login keyring in the ROG desktop session. Enter any credential only into the operating system's own keyring dialog. No password or token should be placed in chat, argv, source files, or logs. No account change or scientific rerun is required.

The installed authorization preflight only inspects whether the SecretService collection is locked; it deliberately does not unlock the collection.

## Resume automatically on the same identity

Run each step through HeptaRuntime's public process tool with its own stable native-operation idempotency key. The native-operation key is not a new cloud transport request. Observe a launch_unknown operation by its original job ID; never start a replacement until its state is reconciled or its original launch is officially fenced.

1. Run the supported noninteractive check:

   `/home/qian-qi/.local/bin/hepta-colab-account qiqian authorize --non-interactive`

   Continue only after the account is verified. Preserve its redacted receipt. Do not start browser consent or guess credentials while the keyring remains locked.

2. Refresh the existing terminal job and cache artifacts through the public dispatcher:

   `/home/qian-qi/.local/bin/hepta-colab-account qiqian --provision-key hc-5b425d9f20ec0bd2f159f70d0159a5b0345504ea run status --job-id b41fd542-fcf8-4e60-9016-5abd8bfecb11`

   Use a bounded collection-only native deadline of 900 seconds; poll without blocking longer than 60 seconds. This does not change the frozen provider/science limits of 600/480 seconds. The installed status command first retains terminal metadata and then eagerly visits all manifest files. Fresh terminal metadata is not proof that every file was cached. Inspect actual CAS hashes and any new artifact_cache_failed events.

   Do not run competing cache writers. Do not invoke allocate, bind, submit, or run on this job again. Do not modify the installed dispatcher, ledger, release map, credentials, or ownership records.

3. Verify the actual files with the separate provider-cache entry, keeping the v3 router verifier unchanged.

   Prepared ROG directory:
   `/home/qian-qi/.local/share/hepta-research/provider-cache-verifier-20261216-attempt2-v2`.

   Verified code:
   `multipart_core.py` SHA256 `2a64854683613182a4e5ce23740d6a123dab522ba8e23711327bf7fcf21e8f73`;
   `verify_provider_cache.py` SHA256 `371ba3551ca57e1a3d2e40c4163d281358d30713798a3551b3ab8d9b45abf5fc`.

   The directory already contains the exact raw manifest, terminal, and original execute envelope named above. Use the entry's required arguments:
   `--cache /home/qian-qi/.local/state/hepta-colab/jobs/artifacts/b41fd542-fcf8-4e60-9016-5abd8bfecb11`;
   `--output` a new task directory;
   `--manifest provider_manifest.raw.json --manifest-sha256 556af5468101d280f94654e212f760d6242cc1c71cc71e6e4bf83307589b7013`;
   `--terminal cloud_terminal.raw.json --terminal-sha256 0547e5290b9a0072674dffa9e5adc536b5719c9c4a80e4f89449a7b52ab845ab`;
   `--execute execute_stdout.raw.json --execute-sha256 4ff04ad0ffa1548019a556f77a0f8580e0ada3616bab4a352d4e81e8e3aa045e`;
   `--transport-request-id ndu-generator-step-projection-20261216-attempt2`.

   Use absolute paths for all three metadata files. Ensure the prepared module directory is the only explicitly added import path when using isolated Python. Rehash both verifier source files before execution. The verifier reads CAS files directly, verifies all 21 files and all anchors, reconstructs 19 transport inputs, checks every ZIP/member/chunk/file and the original wrapper source, then rehashes inputs before declaring integrity_complete=true. It never executes scientific members.

4. Run normal router collection with the same transport request:

   `/home/qian-qi/.local/bin/hepta-compute collect --request-id ndu-generator-step-projection-20261216-attempt2 --max-bytes 536870912`

   A real successful collect must supply its actual raw `outputs/router-receipt.json`. Do not manufacture this receipt from the provider manifest, a status response, or the execute envelope. The provider-cache report always keeps router_collection_verified=false and runtime_release_verified=false; later router and release evidence remain separate.

5. Read all six experimental cells across all three seeds from verified reconstructed outputs. The frozen scientific protocol selected each checkpoint on the independent selection split (earliest candidate on a tie), froze all 18 selections, and only then generated held-out IID/OOD data. Preserve this selected-epoch protocol as the primary result, including joint metrics, factor accuracy, native objective, gradient/step cosines and projection dots, update counts, MAC accounting, and actual T4 time. Report a fixed epoch-20 evaluation only as a separately declared sensitivity analysis; it must not replace the original primary result. JSON/NPZ auditing may read arrays with allow_pickle=False; full saved AdamW step-vector replay from .pt files requires a separately controlled Torch environment. Wrapper completion is not the scientific comparison.

6. Confirm normal owned-runtime release using the supported manager/router path after artifact preservation. Cloud process-group stop does not imply runtime release. If authenticated release cannot be observed, record the exact pending state; do not claim cleanup or use unstarted-absent reconciliation for this job (kernel_submit_attempts=1).

## Historical attempts

The original transport request was terminally reconciled as REJECTED / ALLOCATION_ABSENCE_RECONCILED, with zero kernel submissions and released lease. It must not be replayed. Attempt 2 is the only scientific execution.

The earlier unknown long status helper and one unknown verifier-install helper were officially fenced without changing scientific state. Their historical execution remains unknown; no success was inferred from absence of local files. The actual verifier installation used a new isolated v2 preparation directory after the preparation fence, and its bytes were checked against immutable Git blobs.
