# Root execution sequence

All paths below are on desktop unless explicitly marked as local handoff artifacts. Root is the sole H launcher. No request in this package starts itself.

## 1. Create-only source installation

Read the final source manifest, full source ZIP and installer. Submit the delivery's `NORMAL_INSTALL_REQUEST.json` once. It embeds the exact source packet in the formal `stdin` field. The source installer is stdlib-only: full ZIP identity, complete source pins, AST/compile-only, create-only writes, readonly source files and full readback. No model or saved-data qualification runs.

Expected source destination:

`/home/qian-qi/HeptaRuntimeTasks/ndu-full94-cache-qualification-29c21622-v1r1/source`

Expected installation result:

`/home/qian-qi/HeptaRuntimeTasks/ndu-full94-cache-qualification-29c21622-v1r1/INSTALL_RESULT.json`

Preserve the actual normal request/start/status/logs. Do not use a source-install pass as a saved-graph qualification.

## 2. Prepare the one fixed existing corpus

Submit the delivery's `NORMAL_PREPARE_REQUEST.json` once. The request uses the known V4 Python environment and the exact new manifest. It reads the original FULL94 first generate lane only. If the original lane has not completed or its bodies are unavailable, retain the actual failure/missing condition; do not rerun a model or choose another source.

Output:

`/home/qian-qi/HeptaRuntimeTasks/ndu-full94-cache-qualification-29c21622-v1r1/first_prepare_v1`

Read `RECEIPT.json`, `run/RESULT.json`, `ARCHIVE_REPORT.json` and the complete `ORIGINALS.zip`. Preparation success means the declared existing bytes were copied and fully checked; it does not claim qualification or original producer terminal success.

## 3. Assemble the actual qualification request

Use the frozen metadata serializer with the real preparation receipt SHA:

```text
<actual V4 python> -I -B -u <source>/executor/MAKE_QUALIFY_REQUEST.py
  --source-root <source>
  --source-sha <new manifest SHA>
  --prepare-receipt <task>/first_prepare_v1/RECEIPT.json
  --prepare-receipt-sha <actual complete receipt SHA>
  --output <task>/qualification_request_once_v1
```

The helper fully verifies the preparation originals and archive and writes `NORMAL_REQUEST.json`. The actual qualifier receipt/result slots remain null until the root executes that request. It never fills future PASS.

The generated request uses output `<task>/first_saved_qualification_v1`, the fixed key `ndu-full94-cache-qualification-29c21622-v1r1-fixed`, 360 s formal normal, 240+60 s internal walls, 210/240 s CPU and 1 GiB address space. Submit it once.

## 4. Read the complete saved qualification

First read the actual full terminal normal and logs. Then read `RECEIPT.json`, `run/RESULT.json`, `run/PROCESS.json`, `ARCHIVE_REPORT.json` and complete `ORIGINALS.zip`. A false or absent receipt, nonzero normal, incomplete category coverage, failed expected rejection or incomplete archive is not a pass.

Retained call requests/observations and full typed report tokens are under `run/calls/`; all conditions under `run/checks/`; fault copies and durable prefixes under `run/faults/`. Every mutation and observation remains in the archive. Full current source and source-before/after records are included. Root's formal normal originals remain separately retained.

## 5. Optional new FULL94 metadata

Only after deciding the qualified cache profile is suitable, root may call `executor/MAKE_FULL94_SPEC.py` using the actual fresh environment file and its whole SHA. The helper performs no scientific call and sets no source-review flag.

It writes a specification for the already installed, unchanged cache source `0e249b93…`. Next use that package's frozen `executor/make_request.py --mode prepare`, review its exact new input identity and seven flags using real originals, then `--mode finalize`. The helper leaves global first-run assertion null and does not reuse the original job's normal key.

Fresh resource approval is a time-specific root decision. A qualification's older resource sample must not be silently described as current at a later scientific start. The original FULL94 output and running job are never replaced, resumed or relabelled by these metadata steps.

