# Restore frozen source layouts

The original expanded source and historical transport trees are indexed in `research/source-snapshots/INDEX.json` at Git commit `d6cd52edc8140b7d54de74b2f796982d32b30583`. The original results, source identity records, protocols and checkers retain their bytes.

From the repository root, export the required tree into a new short directory outside the checkout:

```bash
python3 scripts/hepta_research_snapshots.py export --snapshot persistent-context-v1 --destination /tmp/hs49context --fetch
```

Map the original prefix `research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/sources/science_repo` to that export directory when restoring the published bundle for its original checker.

```bash
python3 scripts/hepta_research_snapshots.py export --snapshot persistent-context-transport-v1 --destination /tmp/hs49transport1 --fetch
```

Map the original prefix `research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/history/persistent_context_transport_source_v1` to that export directory when restoring the published bundle for its original checker.

```bash
python3 scripts/hepta_research_snapshots.py export --snapshot persistent-context-transport-v2 --destination /tmp/hs49transport2 --fetch
```

Map the original prefix `research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/history/persistent_context_transport_source_v2` to that export directory when restoring the published bundle for its original checker.

The exporter verifies the complete Git tree, every byte and file mode. It does not run the experiment or change its qualification claims. A checker that expects the former bundle layout must receive these restored trees at their recorded relative locations in a separate working copy.
