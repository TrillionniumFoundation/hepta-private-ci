# Actual Colab CPU execution of 28 independent PFT tests

The single frozen scientific task completed on Colab CPU, all 28 tests passed, the original outputs were collected and verified, and the task-owned runtime was released through the normal router.

## Frozen task and actual execution

- Router request: `pft-hierarchical28-80a60dcb-20270102-v1`
- Provider job: `2a529fa2-9cf0-47e4-98df-f06085d7ae99`
- Scientific source SHA256: `68eb10e3fd0a0b2241cd4bbd5fa518f80a150fc30979937e6774ff5372d0f85f`
- Source size: 67,671 bytes; nine exact source files embedded as a self-contained script.
- Dependencies: Python standard library only; no installation, model download, network call by the scientific script, or live-model edit.
- Scientific timeout: 120 seconds.
- Existing resource contract: `public-ml-600s-work1g-art32m-v1`.
- Actual provider specification: accelerator NONE, shape STANDARD, variant DEFAULT.
- Actual scientific environment: Python 3.13.18, Linux x86-64, two reported CPUs.
- Scientific start/end: 2027-01-02 07:47:08.060165 / 07:47:08.272925 EST.
- Scientific wall/CPU: 0.21501382199994623 / 0.213770093 seconds.
- Tests: 28 run, zero failures, zero errors, zero skips.
- Submission attempts: exactly one.
- Final router state: COLLECTED.
- Original cloud execution stopped: true.
- Normal task-owned release: phase released; one release submission.
- Release/collection complete: 2027-01-02 07:48:57.910666 EST.

## Preparation and execution boundary

The first plan returned NO_READY_ACCOUNT because the selected account's keyring probe timed out. The original request was then inspected through the normal interface and returned REQUEST_NOT_FOUND. A second plan used the identical source, request ID, account, artifacts, timeout and resource contract. That plan passed current readiness and froze the request. No cloud mutation or scientific submission occurred in the refused plan, no account rotation occurred, and neither controls nor permissions were changed.

The successful plan was followed by one normal execute and one normal collect. Collection verified all expected artifact bytes and released the owned runtime. SSH response uncertainty was handled by reading the original durable job identity.

## Evidence and cost

`cloud_verification.json` binds the local downloaded bytes to the router's artifact hashes, compares all nine scientific source hashes with the original local frozen manifest, and verifies run count, success and release.

The measured first-contract-check-to-release window was 634.419 seconds. The successful-plan-attempt-to-release window was 199.979 seconds; the execution-claim-to-release window was 153.656 seconds. These include orchestration and observation delay. The scientific program itself used about 0.215 seconds. These windows are not provider billing records or a benchmark against another runtime. They show why short decentralized edits need their setup, transfer and validation costs included.

Raw preparation, planning, execution, collection and readback receipts remain alongside the frozen source. Collected scientific artifacts are:
- cloud_result.json
- cloud_source_manifest.json
- cloud_test_log.txt
- cloud_stdout.log
- cloud_stderr.log

The qualification applies to the exact frozen nine-file source map. Later local source edits need their own qualification. The 28 tests cover finite rational probability-field statistics and optimization, plus actual saved-byte and dyadic projection behavior. This execution does not demonstrate full LLM training, general nonlinear FBSDE inversion, model-quality gain, or decentralized speedup.

