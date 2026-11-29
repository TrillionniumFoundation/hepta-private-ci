# Reproduce the frozen dictionary study

This directory is an independent research harness. The original study in `../snips-lexical64-20261129` remains unchanged. Read `PREREGISTRATION.md` and `PROTOCOL.json` before executing anything. The already observed holdout and both earlier negative cost outcomes are explicit constraints.

## Source and data layout

Use the original 17 source files pinned in `BASELINE_SOURCE_MANIFEST.json`. Use the original 14 public JSON files at the paths in the original `DATA_MANIFEST.json`; they can be acquired using that study's frozen `download_data.py`. The original study's evidence already preserves their exact bytes. Do not substitute a commonly distributed SNIPS split, pre-encoded matrix or a Unicode-repaired source with a different raw hash.

`HARNESS_MANIFEST.json` identifies every new protocol, source, fixture and pin file. `dict_common.source_check()` validates it and the old source/selection identities. The old selection belongs to the old harness, independently of the new manifest.

The exact environment is recorded in `ENVIRONMENT_LOCK.json` and was checked in `SOFTWARE_PREFLIGHT.json` before any candidate invocation. Use the original interpreter that matches that lock. The commands below assume that `PYTHON` names that interpreter, not a different system Python. The checks fail on mismatches; do not update the lock to make a different environment pass.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export PYTHONHASHSEED=20261129
```

## Explicit synthetic selection

The frozen source must be published before the first candidate invocation. The six tests are selected by full name and module path:

1. `test_dict_semantics.DictCacheSemantics.test_unicode_and_utf8_boundaries_equal_original_for_two_seeds`
2. `test_dict_semantics.DictCacheSemantics.test_full_generation_clear_preserves_original_feature_bytes`
3. `test_dict_semantics.DictCacheSemantics.test_zero_code_uses_hit_path`
4. `test_dict_semantics.DictCacheSemantics.test_each_invocation_recomputes_its_first_mapping`
5. `test_dict_claim_runner.CaseClaim.test_claim_is_written_before_spawn_and_completed_claim_is_not_replayed`
6. `test_dict_claim_runner.CaseClaim.test_interruption_after_claim_is_unknown_and_refuses_resume`

```sh
"$PYTHON" run_dict_synthetic_checks.py
```

The selector prints the actual `sys.modules` file paths and all six loaded case names before running a test. It rejects old claim, runner and first-cache modules. The first four tests use only synthetic strings and the original feature routine, including a forced full-generation clear and a zero packed value that must hit the dictionary. The final two mock process launch and verify the durable claim and refusal to replay an interrupted case. No public model process is run by these fixtures. Preserve the complete output and exit status even when a test fails.

The earlier cache study's first six-test invocation accidentally selected two original-study claim tests alongside four new tests. That failed qualification of test identity was retained there and corrected before its real workers. This study uses distinct module names and checks paths before every test invocation; it does not rewrite that earlier record.

## Formal workers and analysis

Do not run the command below until the coordinating reviewer has read the published source and actual synthetic results and has authorized a measurement window after ongoing native jobs end naturally. Once authorized, record the exact start/end clocks and coordination messages. The container remains shared.

```sh
"$PYTHON" run_dict_experiment.py --run
```

This runs the single frozen 84-case schedule sequentially. Each child loads raw input again and creates its own dictionary. No warmup, capacity sweep or discarded observation is part of this protocol. Claim files are created exclusively and fsynced before spawn. If a claim has no complete journal record, the state is `UNKNOWN` and the runner refuses further work. Do not delete the claim, use a new case key or replay a case. Preserve the interruption for review.

After the complete journal has been retained, run the frozen analyzer once:

```sh
"$PYTHON" analyze_dict.py
```

It checks all scheduled identities, exact artifact readbacks, memory and numerical gates, and every saved baseline/candidate pair. It reports both methods and all primary and supplemental metrics. Global qualification requires both methods to pass both primary cost gates. The complete journal and evidence are required even if the result is slower.

## Validation scope

This directory changes no production Rust source or dependency. Syntax parsing and whitespace checks of this standalone source projection are preparation checks, not substitutes for synthetic execution or formal cost qualification. The projection does not contain the full `codex-rs` workspace or its formatting command, and cannot be described as a successful full repository build, `just fmt` run or native integration test. Official repository gates, when published, retain their ordinary thresholds.
