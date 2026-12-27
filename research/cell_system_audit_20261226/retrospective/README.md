# Offline retrospective reproduction

This package recomputes descriptive summaries of results that were already exposed before the 2026-12-26 audit. It is not a fresh confirmation, a new learning experiment, or a native HIA/Agentd run.

## Run

Python 3.10 or newer and the standard library are sufficient. No network, credentials, datasets downloaded elsewhere, compiled kernel, or external Python package is required.

From the repository root:

```sh
python research/cell_system_audit_20261226/retrospective/recompute.py --check
```

The script resolves bundled inputs, manifest and result relative to its own location, so it also works from another working directory. To regenerate `results.json`, omit `--check`.

Optional `--inputs`, `--manifest` and `--output` arguments select other local paths. For example, from this directory:

```sh
python recompute.py --inputs inputs --manifest sources.json --output results.json --check
```

Before calculation the script recomputes every input's Git blob identity, SHA-256 and byte count against `sources.json`. The manifest contains source repository, exact commit SHA, repository path and URL; it has no machine-specific local paths. A source identity mismatch or a result mismatch exits with an error.

## Minimal frozen inputs

| File | Required calculation |
|---|---|
| `lineage_E_scores.json` | Paired per-source E loss differences, original acceptance decisions |
| `lineage_F_scores.json` | Paired per-source F loss differences, original acceptance decisions |
| `lineage_capacity.json` | Arithmetic decomposition of selected, same-shortlist oracle and union oracle losses |
| `lineage_reach.json` | Recheck the saved 25 paths' signature-difference upper bounds |
| `seven_live_score.json` | Aggregate correct counts, paid reads, bytes and original-price net score |

These are unchanged source bytes from commit `bd497bb73495cca2bd716884d01e79e4ad24eb3f`. The package does not copy the entire research branch. Fixed-SHA implementation and protocol links remain in the accompanying report.

## Interpretation limits

- The two initialization starts share the same sources. The script first averages them within source; it does not relabel them as 12 independent tasks.
- Leave-one-source-out means describe sensitivity. They do not authorize excluding an inconvenient source.
- Future oracles use exposed future labels and select separately by source. Their gaps are retrospective diagnostics, not deployable policies or achievable guarantees.
- The reachability check reads the saved 25-row artifact. It does not rerun the historical 88,832 native inputs, regenerate action signatures, or verify the native implementation.
- Live results provide aggregate counts, not row-level matched predictions. The script does not synthesize those rows, calculate a fabricated paired significance test, or add unmeasured compute costs.
- Original pass/fail criteria remain unchanged. All new trial mechanisms in the report remain proposals requiring a separate frozen protocol and fresh confirmation.

`results.json` is the actual rerun output. `verification.json` records the packaging check, including equality to the earlier retrospective result and copied-directory execution. The report is [RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md](../RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md).
