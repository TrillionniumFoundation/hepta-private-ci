# Actual retained-directory scan measurement on Colab

A CPU Colab runtime executed the unchanged original `runtime_measure.retained` over one newly growing directory. Each of 1,024 steps created and fsynced a fixed 32-byte file, then scanned the entire retained tree. The collected original archive, 1,024 trace rows, file identities, payload patterns and nested originals were independently verified. The job-owned runtime was released after collection.

| Files after step | Last scan | Cumulative scan wall time | Derived cumulative file visits |
|---:|---:|---:|---:|
| 16 | 0.639 ms | 0.009062 s | 136 |
| 64 | 2.408 ms | 0.078069 s | 2,080 |
| 256 | 10.829 ms | 1.035022 s | 32,896 |
| 1,024 | 22.879 ms | 14.601588 s | 524,800 |

The measured entire inner workload took 20.751835921 seconds of wall time and 15.024949224 seconds of controller CPU. It retained 32,768 logical payload bytes. The file-visit count is the source-level sum `N*(N+1)/2`, not kernel syscall telemetry. Whole-cgroup CPU and physical write bytes were not measured and remain null.

## Interpretation

Repeated full scans of a growing tree account for about 70% of this particular workload's observed wall time. That identifies a useful optimization target. It does not establish a full learning-run bottleneck, a production speedup or any 1,200-second scientific budget result. This was one actual run, not a collection of independent performance trials.

The proposed next change reduces each visited file's redundant metadata queries by using one lstat result for type, link count and size. It still scans the whole tree, so it changes constant work rather than the growth order. Stable-tree equivalence and an adversarial fixture must pass before considering it qualified, followed by a distinct paired cost measurement.

## Reproduction and provenance

`cloud_task.py` is the exact submitted self-contained script. It embeds the unchanged measured source and retains original output on either success or failure. `ACTUAL_MEASUREMENT.json` records source/result/archive identities and the complete actual measurement. This task did not invoke runtime-owner configuration, snapshot, Reader, native model, formal task data or E.

HeptaRuntime evaluated available backends. The three Kaggle profiles returned HTTP errors; an available Colab profile supplied the CPU runtime. The workflow planned, executed and collected a single stable request identity, verified both required artifacts, and released only the runtime owned by that job. No hourly automation, automatic retry or unrelated runtime takeover was used.

