# Cost and failure accounting

Each duration identifies its scope. This is not a provider bill, complete physical traffic or energy total. Exact values and source paths are in [COSTS.json](COSTS.json). Unknown means unmeasured or unreconciled, not zero.

## Cloud attempts

| Attempt | Actual outcome | Observed forwards | Preparation wall | Observed allocation interval |
|---|---|---:|---:|---:|
| Kaggle v2, tomas | Submit UNKNOWN; same-identity HTTP403 kernels.get; cancellation unconfirmed | unknown, at most 2 under frozen request | unknown | unknown |
| Colab v3, sunfo | venv/ensurepip failed before encoder; collected/released | 0 | 0.164756776 s | 113.521234 s |
| Colab v4, sunfo | Torch wheel hit file-size limit before encoder; collected/released | 0 | 6.423414791 s | 659.317317 s |

Allocation intervals run from adapter allocation-confirmed to release-confirmed timestamps. They include control, waiting and collection overhead, not CPU or provider-billed time. The v4 collection required retries after a temporary-directory quota failure; this allocation time remains counted.

Early Colab plan rejections for unsupported explicit-network flags and excessive source size caused no allocation. Source compaction preserved pinned source/artifacts. V3 bootstrap was repaired without changing the scientific request. V4 exposed a runtime-owner boundary: max_artifact_bytes also becomes soft/hard RLIMIT_FSIZE. Installed profiles are 32 MiB and 128 MiB; pip displays a 190.3 MB Torch wheel, while original weights are exactly 1,503,300,328 and 723,674,912 bytes. No limits were changed.

Original Kaggle request: `hepta-real-encoder-043f-20261208-v2`. Provider identity: `hc-93fb1401b49a01cf51a71107ec242d0097536fa2`. Original source SHA: `fb7c32c628d6290c75099ae74380bc35d99d4700bfeffdbbf76c0e63af72d18f`. Unknown submission and 403 are retained; non-execution is not inferred.

## Rog preparation and build

| Phase | Wall seconds | Details |
|---|---:|---|
| Native release/offline build | 8.526509569 | Actual build command scope |
| Isolated Python environment | 395.837940343 | Torch 251.733169036 s; other dependencies 141.540527459 s; venv/pip setup |
| Initial HF-Xet preparation, cancelled | unmeasured in retained command scope | Owned job terminal confirmed; Qwen partial 133,954,029 bytes at amendment |
| HTTP Qwen preparation, cancelled | unmeasured in retained command scope | Retained Qwen prefix 249,297,389 bytes |
| HTTP Smol prefetch, cancelled | unmeasured in retained command scope | Overlapped Qwen; retained prefix 41,943,040 bytes |
| HTTP one-range preflight | 15.000581879 | 1,048,576-byte response validated |
| Ranged assets attempt 1 | 358.781128975 | 6.321381944 CPU s; incomplete; 1,386,462,364 payload-body bytes |
| Ranged assets attempt 2 | 61.614395119 | 4.062513538 CPU s; complete; 548,223,871 payload-body bytes |
| Final 18-file roster | 15.540563672 | 11 downloads; 7 verified cache files; 2,246,266,895 materialized bytes |
| Model-class import/service-help preflight | 3.280718505 | 0 instances/forwards; actual class-source hashes checked |

The first range attempt retains timeout/incomplete-response failures. The next attempt resumes missing ranges. Both final weights pass original complete-file SHA256. Payload-body counters are not physical wire traffic and cannot be combined with partial lengths as a complete network bill.

Interrupted-transfer command wall times and complete CPU/network costs were not captured. Jobs, cancellation confirmations, partial hashes and amendments are preserved. These phases consumed resources; unknown is not free. Bootstrap installer preflight before v5, brief control operations and archive transport add further overhead not presented as a complete total.

The live Rog job has CPU quota 200%, memory 12 GiB, nice 15. Frozen service source sets Torch to four threads; CPU quota still caps two-core-equivalent use. No GPU is requested. Ranged preparation has its own bounded CPU/memory settings. Colab limits were not modified.

## Actual native and cold execution

| Scope | Wall seconds | CPU/count |
|---|---:|---|
| Native live command | 8.782875108 | 2 observed forwards |
| Native cold command | 0.043293956 | 0 new forwards by no-spawn recovery and unchanged originals |
| Live native subprocess terminal | 8.483838585 | Includes Python startup/backend/model/service |
| Python service session | 6.385708457 | Nested in subprocess |
| Python request | 2.194022298 | Nested in session |
| Two model_features scopes | 2.008520377 | 4.125424728 CPU s; 309 tokens |
| Probe wrapper stage | 10.955966377 | Includes cached asset verification and commands |
| Outer execute driver | 10.977237491 | Includes wrapper stage |

Rows overlap. Request/session, native command/subprocess and wrapper timings cannot be summed as disjoint work. Final execution-stage roster revalidation took 1.939206074 s, 18 cache hits and zero new downloads. This is not total model preparation.

Feature-operation scopes surround actual forwards plus nearby code; they are not pure kernel latency. `new_forwards_in_this_process` is a code-path constant, not an independent counter. Completed journals/source/counters support two forwards. Audited no-spawn recovery plus unchanged attempt files support zero new cold forwards.

Observed new forwards: **2**. Unreconciled Kaggle: **0–2**. Combined engineering upper bound: **4**. Independent scientific cases: **0**. Model updates, actor programs and adoption calls: **0**.

No complete wall/CPU/billed-cost sum is defensible from partially overlapping and partly unmeasured records. The JSON ledger leaves totals null and preserves each measured scope.

