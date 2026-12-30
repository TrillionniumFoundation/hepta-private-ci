# Restore the frozen initial-state science sources

The 24-file `sources/science_repo` tree is indexed in `research/source-snapshots/INDEX.json` at fixed source commit `2b59076f64d65e5068fddbbae5590b07c517368f`. Original publication manifests, results, protocol, receipt and checker bytes remain unchanged.

From the repository root, restore the exact repository-shaped source tree to a new short path outside this checkout:

```bash
python3 scripts/hepta_research_snapshots.py export --snapshot initial-state-content-v1 --destination /tmp/hepta-initial-state --fetch
```

The exporter verifies the complete Git tree, blob identities, modes, lengths and SHA256 values before writing. Map the original `sources/science_repo` prefix to that export directory when reading the retained manifests. For the original public bundle checker, place the restored tree at the bundle's `sources/science_repo` location outside this checkout. The checker still validates its original identities. Restoring the source does not execute or requalify the experiment.
