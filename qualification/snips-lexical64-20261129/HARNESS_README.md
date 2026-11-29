# Execution harness for lexical64 v1

The seven preregistration/data files in commit c2157b904884925eaffade5491ca15ed36f8ec77 remain unchanged. This harness implements that version, before inspecting development or held-out performance.

## Files and boundaries

- study_common.py validates raw Git blobs, regenerates the exact derived-row digest, computes the immutable 64-dimensional feature map, and provides common metrics.
- study_models.py implements the common-target ridge/RLS/SGD algorithms and the two explicitly separate references. Local cell packets contain source identities and binary64 arrays. Coverage checks do not authenticate statistic truth or establish PoUW.
- study_worker.py runs exactly one development search or one timed method case. State, scores, and packets are serialized, fsynced, and read back.
- run_experiment.py starts fresh, sequential processes with six math-thread environment variables set to 1. It records child user+system CPU from RUSAGE_CHILDREN, parent spawn-through-exit wall, and parent CPU separately. The qualification uses the preregistered child-CPU measure. Total CPU is additional reporting only.
- study_retention.py runs the declared disjoint A1/B/A2 stream once and preserves all 15 checkpoint/method observations.
- study_analysis.py retains all scheduled observations, verifies their artifacts and source identities, checks mathematical equivalence, and applies the frozen quality/cost thresholds and bootstrap seed.
- SCHEDULE.json fixes all 129 timed method processes. HARNESS_MANIFEST.json pins source/configuration hashes before the first fit.

Python 3.12 and NumPy 2.3.5 are available in the observed runtime. The script records Python, NumPy/BLAS build, CPU affinity, filesystem, and readable cgroup metadata. Missing cgroup files are reported as unavailable. No Rust runtime is present; delta_reference is not native execution.

## Reproduction sequence

Run these commands from this qualification directory, using the same isolated environment and preserving every output:

    python3 download_data.py
    python3 prepare_data.py
    python3 run_experiment.py select
    python3 run_experiment.py trials
    python3 run_experiment.py retention
    python3 run_experiment.py qualify

Before select, all source/configuration hashes must match HARNESS_MANIFEST.json. The data manifest and derived-row digests must match the preregistration. Search is bounded to the nine registered candidates. Selection is frozen in results/selection/observation.json, and every later process binds its SHA256.

PROCESS_JOURNAL.jsonl is append-only within this run. A completed/failed case is never replayed. Before spawning, an exclusive case claim containing case_id, argv, and the harness digest is created and fsynced. A pre-existing claim, output, or log without a complete journal record is treated as an unknown outcome and blocks replay, including interruption before the child creates an output directory. A normal interrupted orchestration can resume only cases with no previous log/output, after rechecking completed claim and observation digests. Failures remain in the analysis; missing or failed scheduled cases make qualification false.

The runner intentionally does not rerun a failed case to obtain a passing timing. A genuine harness bug requires a separately published correction and an explicitly retained failed version; it cannot be silently repaired in place.

## Cost interpretation

A worker's overall parent wall measurement includes interpreter/import startup and the child's output emission. Its internal phase timings are nested diagnostic detail and must not be added again to overall time. The pre-spawn claim write and final parent journal write are outside that case's wall interval. Claim wall/CPU and parent CPU around spawn/communicate are reported explicitly; claim overhead is not silently substituted into the preregistered timing measure.

Every worker re-verifies and parses the local raw source files and recomputes features; no encoded feature cache is used. The OS cache is ordinary and is not dropped. Input acquisition is separately recorded, including whether files already existed. A separate fresh local destination can measure a public download without claiming that remote HTTP caches are cold.

Model/state fsync and byte-for-byte readback are real for the observed filesystem. If the filesystem is tmpfs, these results do not establish durable storage across host crashes. Serialized local packets do not include real-network transport latency.

No comparison here validates MiniLM representations, private user trajectories, a production owner boundary, or a foundation model. Numerical agreement and coverage are distinct from semantic usefulness and trust in a contributing cell.
