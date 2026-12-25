# Retained historical diagnostic source

Source commit: `0872a3e514da0d9bd23b0daeccc82a43b4b7abdd`
Source ref: `ci/pon-yaml-baseline-source-20261012`

The original source changes a real shell owner to exec the existing Bazel resolver, preserving its exact stdout/stderr and exit status without retry or lock rewriting. Eight original unittest controls use a recording resolver fixture and check success, actual drift, HTTP/integrity/configuration errors, interruption, keyword-bearing success and an absent resolver. Current89d7 retains the old error-relabeling shell and lacks these tests, so this source cannot be admitted as historical YAML only.

## Retention

The files below preserve the complete original byte streams. Their original modes and object identities are recorded in MANIFEST.json. Archival files use mode 100644 and live outside the active workflow and script locations.

| Original path | Bytes | Git blob |
| --- | ---: | --- |
| `.github/scripts/test_run_bazel_lock_check.py` | 3846 | `ffaa2e7bf1b10f43de7ba3fb22386e2890b7d4b3` |
| `.github/workflows/pon-yaml-baseline-source.yml` | 9591 | `1fd418055d28af30f4a438733335ea61dd3c55fb` |
| `scripts/check-module-bazel-lock.sh` | 425 | `119a1187faf015c0cb8ea490abb1f3a731fc3203` |

## Execution boundary

Only the independently executed current shell controls may support the active two-path repair. They are recording-resolver unit tests, not a Bazel execution, dependency-security verdict, lock qualification or old workflow result. Original workflow and all three original file byte streams should remain archived; the active shell/test mapping must be recorded separately.

The fixed-source workflow and its embedded commands were read as source. They were not run by this consolidation review. Their authored assertions, expected counts and diagnostic labels do not constitute current execution evidence.

## Active repair retained separately

The existing lock-check shell preserves direct exec and the resolver's original stdout, stderr and exit status. An absent resolver in a searchable parent receives exit status 127 on both observed Bash versions. The eight original recording-resolver controls passed before scoped formatting on physical paths containing spaces and equals signs; the finalized Python AST and shell bytes preserve that tested behavior. These controls do not invoke Bazel. The old fixed-source YAML preparation and publication workflow remains inactive.

Active paths:
- `scripts/check-module-bazel-lock.sh`
- `.github/scripts/test_run_bazel_lock_check.py`
