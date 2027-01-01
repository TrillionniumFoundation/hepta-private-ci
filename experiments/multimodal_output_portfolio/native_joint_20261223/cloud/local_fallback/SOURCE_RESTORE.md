# Retained full experiment bundle

The canonical `experiment_bundle.zip` remains at its original path with SHA256
`31eb8d369a3d6ae4f976e7c8401ce341ca46260b9e7f3e18a0e96e74da3f21d3`.
Its nine members contain the complete original source, configuration, seeds and
results. The nine identical expanded siblings were removed on 2026-12-29 after
each member was compared with its original tracked bytes and restored outside
the checkout. This removes 3,894,579 duplicate checkout bytes without repacking
the ZIP or changing historical receipts.

## Restore the complete original directory

From the repository root, choose a destination that does not exist:

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot native-joint-local-fallback \
  --destination /tmp/hepta-local-fallback --fetch
```

The index pins the original complete directory tree, all ten Git file objects,
file modes, byte sizes and SHA256 values at source commit
`2b59076f64d65e5068fddbbae5590b07c517368f`. The export includes both the unchanged
ZIP and its nine expanded members. Historical paths such as
`local_fallback/run_manifest.json` and `local_fallback/results_summary.json`
refer to the expanded directory; point readers at this export or restore it in
an isolated copy of the original experiment layout.

## Original consumer verification

The frozen `independent/audit_experiment.py` consumes the ZIP directly. Before
removal, it was replayed in an isolated copy with all nine expanded siblings
absent. Its original checker, qualification source, freeze record, tolerances
and member allowlist were unchanged. The replay passed all 335,872 count rows,
1,343,488 policy bits and 171,712 numeric comparisons. Its largest absolute
difference was `1.7763568394002505e-15`, within the unchanged `1e-11` bound.
This checks the retained synthetic experiment and its artifact consistency;
it does not rerun the producer or establish cloud execution.

For another replay, copy the original `independent/` checker files to a separate
working directory and follow their README, selecting a fresh output directory
below that copy. The archive can remain read-only at its original path. Existing
scientific reports and historical platform/cleanup receipts retain their
original bytes and describe their respective observation times.
