# Completed Colab execution of the compiled follow-up

The separately frozen exploratory follow-up completed in the prescribed order **271 → 577 → 911**. Each official scientific record dispatched once, succeeded with exit code 0, and reported a stopped cloud process group. Each original result archive was fetched, checked against its full provider SHA-256, safely extracted, and checked against all **21 inventory members**, including the actual `native/kernels.so`. Each scientific result was handed to the independent reviewer immediately after retrieval. No result-dependent protocol change, seed replacement, or scientific retry occurred.

The same provider resource identities were compared directly with the final successful stage-one record and matched for all three jobs. Those operating identities remain private. The public [execution projection](CLOUD_EXECUTION_RESULTS.json) records the equality checks, source/overlay/result identities, actual costs, and the complete preserved numerical receipts relevant to execution. It is explicitly a whitelist projection, not the original provider response bytes.

## Frozen sources and preflight

The 31 final scientific and execution files were published before dispatch in commit `c967b29e665ef5f1a31994957a3e727b67442f6c`. The reviewed 99,171-byte overlay has SHA-256 `532742342fbbdcfcefd6c05365486b86b84c805020d316fbe643b5fede677fc0`; the generated transport manifest is `00de670fdc052ebd8145d3107bc11078fe484a8f2dad2fc78bbb2d0557209072`. All three generated sources were 152,180 bytes, below the 256-KiB official source cap, and matched their published hashes after the managed binary upload.

Each job independently verified the original four parts, reconstructed and verified the unchanged stage-one mother archive, checked its twenty source roles and four calibration/development input roles, and verified the overlay's complete 34-member set. The original files were not overwritten. `cc` was available in the original allocated CPU runtime, so the declared compiler preflight passed without an installation or backend substitution. There were **zero new cloud input-transfer jobs**: each small source overlay was inline, and the original data parts were reused only after verification.

Compilation occurred afresh for each seed with the recorded compiler version `cc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`, using the frozen flags `-O3 -std=c11 -fPIC -shared -fno-fast-math -ffp-contract=off`, linked with `m`. All three actual 15,776-byte libraries had SHA-256 `a895bd173567c44984be646da8790e367bff404922233e95bb3bf34856dc8f72`, independently checked from the retrieved bytes. This validates the executed library identity; scientific equivalence is supported by the separate backend checks and independent recount, not by a matching binary hash alone.

## Actual fit and full-workflow costs

The optimizer, initialization, update-indexed minibatch stream, parameter count, and 30-process-CPU-second fit admission rule were unchanged. There was no update-count cap. All last admitted updates were below 30 CPU seconds; the receipts contain no discarded over-budget completed trial. The unused budget is retained explicitly rather than represented as consumed time.

| Seed | Original population updates | Compiled population updates | Actual compiled fit CPU s | Unused CPU after last admitted update s | Fresh compilation total CPU s |
|---|---:|---:|---:|---:|---:|
| 271 | 32 | 70 | 29.529431 | 0.470583 | 0.159767 |
| 577 | 32 | 69 | 29.487174 | 0.512836 | 0.148124 |
| 911 | 32 | 70 | 29.651787 | 0.348223 | 0.159005 |
| Total | 96 | 209 | **88.668392** | 1.331642 | **0.466896** |

The compiled implementation completed 209 updates against the original population arm's 96 updates across the three corresponding seeds. This is an observed implementation result under the declared ceiling and known calibration/development data. It remains BP training of the same population model. The first-batch retained-array count stayed at **190,626,336 bytes** for every seed; the experiment does not establish a reduction in training-state memory or a scaling advantage for large encoders.

| Seed | Inner full-main total CPU s | Inner full-main wall s | Wrapper child-tree CPU s | Provider execution wall s |
|---|---:|---:|---:|---:|
| 271 | 45.835244 | 46.398213 | 45.989037 | 46.780436 |
| 577 | 46.736974 | 47.081630 | 46.883809 | 47.493850 |
| 911 | 46.684355 | 47.010360 | 46.851704 | 47.399240 |
| Total | **139.256574** | **140.490203** | **139.724550** | **141.673526** |

Full-main total CPU adds parent and reaped child CPU, including the fresh compiler and compiler-version query. It also includes source/input checks, backend gates, data preparation, the original numerical gates, optimizer setup, fitting, sealing, four-panel scoring, final mesh checks, and result writing. The compiler cost is already included in both full-main total and wrapper child-tree CPU; adding it again would double count. The wrapper additionally includes interpreter startup in its child-tree CPU, and the provider wall receipt covers execution through archive creation. Source upload, provider scheduling, result retrieval, independent recount, and implementation authoring/review are separate costs.

Stage one ran **four arms per seed**; this follow-up ran **one compiled population arm per seed**. Their complete experiment durations therefore do not form a matched one-arm speed ratio. The original baseline measurements are cached measurements made earlier on the same resource. The follow-up was designed after observing stage-one outcomes and is expressly exploratory; it does not restore test blindness or provide a new independent benchmark.

The provider run receipts did not return a billed monetary amount or per-experiment billed compute-unit receipt. Execution seconds above are measured; a currency cost or measured zero charge cannot be inferred from them.

## Recovery and retained evidence

Before any stage-two scientific run, the managed upload of the seed-911 source encountered a `Broken pipe` at its 65,536-byte offset. The exact same upload identity, offset, and bytes were retried under the binary-upload protocol; the source was then committed atomically and independently verified by its full SHA-256. No scientific record or runtime was replaced, and this incident did not cause a fit retry. All three official source hashes were verified before the first scientific dispatch.

All three real preflights succeeded. The two separate synthetic fault checks in `WRAPPER_PREFLIGHT_CHECK.json` establish that missing parts and missing `cc` preserve explicit failure archives with zero compiler invocations and zero fit updates; they are not counted as scientific experiments. The original runtime remains retained after these completed jobs, with no additional scientific dispatch implied by this report.

| Seed | Original archive bytes | Original archive SHA-256 |
|---|---:|---|
| 271 | 150,914 | `8787069b9e7579ad963daf6f5079e6a2a16eb4abfe27152f22761e107714d179` |
| 577 | 150,834 | `394ffdcc47b2975e1c24e023d033d6aa8e0d03a6c36e74d2914fc5bb6815ea16` |
| 911 | 150,814 | `cf320bfc7c023bfc71d444e09cb7f393225df320c02e8887a313cd1c5a96adf1` |

All completed and diagnostic scientific outputs remain in the original archives. A final mesh pass means the preregistered continuous-error gate passed on its fixed diagnostic panel; coarse/fine argmax differences are still retained and reported in the independent scientific recount. Accuracy, per-seed changes, and limitations are owned by the accompanying scientific result report rather than inferred from the execution status.
