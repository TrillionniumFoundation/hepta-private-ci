# Reproducing the frozen cache engineering experiment

The holdout was already observed in PR7415. This harness evaluates one exact-byte cache optimization and cannot provide a new generalization estimate. Read PREREGISTRATION.md and PROTOCOL.json before executing it.

## Layout and identities

Keep this directory beside qualification/snips-lexical64-20261129 at result commit 6feb91546c97db12ebc3408a53ee0051ed73bb07. The earlier directory provides the 17 source files pinned by BASELINE_SOURCE_MANIFEST.json. Obtain its 14 exact public raw files using its frozen download_data.py and verify DATA_MANIFEST.json; the known source encoding exception remains unchanged.

The new BASELINE_SELECTION.json is a byte-exact old receipt. It must name the OLD harness hash b13d9b6146ce4e89b662ccce55d5011d155bd3c9312c1bc45f59c1c995b14098. New claims/observations separately name the hash of this directory's HARNESS_MANIFEST.json. Never modify the old selection to make it match a new harness.

Source roles:

| File | Responsibility |
| --- | --- |
| cache_features.py | Unique bounded direct-mapped cache and original-order feature operations |
| cache_common.py | New/old source identities, old selection, software lock and small file helpers |
| cache_worker.py | One complete cold input/encode/fit/evaluate/persist process |
| run_cache_experiment.py | Frozen schedule, exclusive pre-spawn claims, CPU/wall journal and no UNKNOWN replay |
| analyze_cache.py | All-case identities, saved output comparisons and predeclared paired gates |
| test_cache_semantics.py | Synthetic byte equality, true CRC collision, UTF8 length boundary, namespace and retained-memory checks |
| test_cache_claim_runner.py | Mocked-process completed/UNKNOWN claim behavior; no model execution |

Protocol/reference data, the cache algorithm and the runner/analyzer are separate reviewable stages. The final source manifest binds all stages; no formal process runs between them.

## Fixed environment

Use the exact Python 3.12.14 runtime described in ENVIRONMENT_LOCK.json, NumPy 2.3.5 and its recorded OpenBLAS 0.3.30 build. All six thread environment variables must be one before importing NumPy. The worker checks the full build dictionary, not merely a package version. The known execution path is:

~~~
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3
~~~

These are Linux measurements with RUSAGE_CHILDREN and directory fsync. They are not cross-platform performance qualifications. Keep ordinary OS cache and coordinate known native build activity before the formal window.

## Commands, after source freeze and review

Run the synthetic checks once with the fixed thread environment:

~~~sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1 \
    /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 \
    run_synthetic_checks.py
~~~

The explicit selector first prints and validates sys.modules source paths and the six fully qualified case names, then runs exactly those cases. The original same-name import mistake and its intact first log are documented in PREEXECUTION_CORRECTION.md.

The real corpus is not used by those synthetic tests. They directly compare baseline/cache feature-array bytes for their fixtures and use a mocked child for claim tests.

Run all 84 formal cases once:

~~~sh
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 \
    run_cache_experiment.py --run
~~~

The parent sets the six required thread variables for each fresh worker. It checks existing completed records before resuming. A claim without a complete journal is UNKNOWN and aborts resumption; do not delete it, rename the case or rerun.

Run analysis once after the fixed sequence:

~~~sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1 \
    /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 \
    analyze_cache.py
~~~

Analysis writes results/ANALYSIS.json exclusively and preserves all 21 pairs for both methods. It does not call an encoder or fit a model. Do not overwrite an analysis receipt after changing code; any genuine repair requires a separately recorded revision with the original evidence retained.

## Measurement interpretation

Each timed child loads and verifies the original raw files, derives the same rows, encodes every row, trains its fixed head, evaluates the already seen holdout, persists the same state/scores and checks readback. The cache has no lifetime outside its individual features() call. Construction, collisions, counters, memory accounting and all misses are included.

Claims and parent source-check work are timed separately before the spawn boundary. Primary child CPU and parent wall exclude the parent's later log/journal writing. Total child-plus-parent CPU is supplemental. This is the same declared cold-process boundary as the first study, with a common new source/software-verification wrapper in both arms.

Memory observations bound the retained cache instance and its owned containers/keys. They do not bound feature arrays, transient allocations or process RSS. The worker also reports maximum RSS.

The global acceptance rule is an intersection: both methods, both primary measures, all exact/numerical/software gates and the memory bound. Individual favorable results remain visible but cannot replace a failed global result. All raw observations, failed exits and UNKNOWN claims remain evidence.
