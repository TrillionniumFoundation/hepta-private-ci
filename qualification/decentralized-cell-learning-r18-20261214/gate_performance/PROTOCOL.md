# R18 gate performance — separate frozen same-host protocol

Date:2026-12-14. This is a new performance experiment. It preserves the completed qualification/source package (FROZEN_QUALIFICATION SHA8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3 and RESULT_MANIFEST SHAf8c6b28d8387c23825f1a9a25b5a66e18cd2df79784d390ad02187443056147f). Do not edit those bytes or use their shadow timings as performance evidence. No sparse state optimization, HIA operation or old Kaggle Direct request is used.

## Frozen comparison

Two arms use the same unchanged R17 direct_guard.direct_run, fresh candidate solve, exact integer state, ridge16, dataset/feature/action order, complete insert/withdraw events, source-checked Fast Engine A and pinned expected arrays:

- DIRECT_A: original fast_guard.IntegerRidgeState.
- TIERED_GATE: qualified norm_gate.IntegerRidgeState, with no ShadowWitness or duplicate original comparison inside decide.

There are two batch widths8 and256 and three paired repeats at each width:12 full runs. Seed17022 randomly shuffles the six (width,repeat) pairs and randomizes adjacent arm order within each pair. Freeze ORDER.json before execution and use its literal sequence. All12 runs share one process, CPU host/runtime and numerical libraries, with one numerical thread. Each run constructs fresh state/caches and uses new input copies. No hidden warmup, reused witness or cross-run cache; no selective repeats. Global source/data validation and library introspection run once and are included in complete task cost.

## Timing boundaries

The primary metric is complete checked-replay boundary CPU/wall. Start before per-run dependency selection/counter reset, event construction, fresh contiguous int64 copies of all input rows/labels, and global binary/range/shape validation. Invoke the unchanged complete direct_run. After it returns, check every prediction/proposal/status against the pinned arrays, compute array metadata and serialize/hash that run's NPZ. Stop only after these output boundary operations. Retain unsuccessful/slow outputs.

Separately retain the original direct_run online CPU/wall and every cost category: integer state update, candidate copy/cast/solve, candidate witness, candidate decision, exact fallback and measured other. The qualified gate's column-norm construction, conversion, cache allocation and counter overhead occur inside witness time. Its input checks, scores, coarse gates and entire original decide on remaining rows occur inside decision time. Repeated validation/scores in that fallback are charged. zero_rhs remains original behavior. No shadow work is allowed in either timed arm.

Report input preparation, complete driver invocation, driver time outside its original online clock (including original array allocation and all88 post-loop exact state rebuilds), and output verification/serialization as separate non-overlapping boundary phases. Original online categories and gate-detail subcategories are nested within driver time; never sum nested costs twice.

Progress/result-JSON bookkeeping and one-time setup lie outside the per-run boundary and are reported in entry cost. An outer subprocess wrapper records complete child CPU/wall including final report serialization and logs, plus its own observed work, extraction and collection. Input packing/unpacking, source validation, environment, failures and transport receipts are retained. Do not call function-only timing the whole cost.

## Correctness and reporting

Validate the frozen qualification sources and all executed old sources/data before import. For every run, save all three arrays and require dtype/shape/value equality to the pinned R16 Q24 arrays; refusal counts and sample IDs, proposals and statuses must remain unchanged. Record gate accepted/fallback counts and original counters. Any shadow counter, source mismatch, incorrect array, missing phase/cost, unexpected floating norm or overflow stops after preserving partial evidence. Floating candidate solves never become an oracle.

For each width, report all three paired DIRECT_A/TIERED_GATE ratios for both primary checked-replay and secondary original-online CPU/wall; retain individual samples, median/min/max, ratio of arm medians and median paired ratio. Do not hide slower pairs, mixed signs or host variability. Three pairs are finite observations, not a universal statistical/throughput theorem. A claim of consistent measured improvement requires every recorded paired ratio for the named metric to exceed1; otherwise describe mixed or slower results accurately. Do not compare absolute times or construct ratios using old Kaggle/Colab/local experiments. No current float-resolve arm is included, so no new float-relative speed claim follows.

## Runtime identity, budget and preservation

Prefer an eligible HeptaRuntime Colab CPU route, then an eligible Kaggle CPU route based on fresh capacity observations. Freeze provider/account/plan identity before dispatch. Use stable new request ID cell-r18-gate-perf-f14e-20261214-v1, one semantic12-run experiment, router limit600 seconds and child limit550 seconds. No GPU or network is required. The self-contained source must fit the discovered provider source limit before plan/execute; lossless transport must verify compressed/container/member identities before execution and must not change frozen code/data.

Declare gate_perf_artifacts.zip, gate_perf_execution.json and gate_perf_transport.json. Collect complete or partial stdout/stderr, result JSON, all run arrays, execution/transport reports and a member manifest. Keep the exact original request for unknown operations; do not submit a replacement key/account or touch the separate old R17 UNKNOWN request. A missing runtime during later collection is distinct from completed computation: inspect and recover original already-produced artifacts if available, never rerun to conceal the collection error.

Any infrastructure failure, timeout, partial run or source-limit rejection is preserved with its actual identity. Do not silently replace the provider or change the sample plan after observing performance. No adoption, configuration or permission changes. This tests only the fixed development replay implementation cost, not learning utility, generalization, distributed norm authenticity or model quality.
