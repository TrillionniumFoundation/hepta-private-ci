# Seven-cell continuation: frozen experiments and collected cloud evidence

Read [CLOUD_RESULTS.zh-CN.md](CLOUD_RESULTS.zh-CN.md) for all controls, failures, costs, and the exact coverage/selection decomposition. The original source audit and architectural plan remain in [the preceding audit](../cell_system_audit_20261226/README.md).

The `t1/` source directory was frozen in `4a8512221ebfef0e624756b10318c25c5491d466`; its `T2/` follow-up and standalone T2 cloud entry were frozen in `a01409271dbe29fd800fe8373564b494a0e1896a`. The nesting preserves frozen relative paths.

`cloud/t1/` and `cloud/t2/` contain unmodified collected artifact archives, selected inspectable results, and sanitized service receipts. Both Colab jobs succeeded and their owned resources were released. These are development experiments on exposed historical C data; there is no new native HIA, Agentd, independent future assessment, or adoption claim.

## Reproduce the comparison

From this directory, with Python 3.12 and only its standard library:

```sh
python -B unpack_collected.py --root cloud
python -B reproduce_cloud.py --source-dir t1 --cloud-dir cloud --out replay-new
python -B derive_cloud_diagnostics.py --cloud-dir cloud --out diagnostics-new.json
```

Use new extraction/output directories. The first command verifies each archive against its service receipt and rejects unsafe paths, links, duplicate members, and oversized extraction. The second verifies frozen entry hashes, retains logs, and compares seven T1 JSON objects and nine T2 JSON objects plus every decompressed forecast byte. Only T1 score keys ending in `_seconds` are excluded; timing measurements are never pooled. The third only diagnoses frozen results and does not fit or select candidates.

[COMPARISON.json](COMPARISON.json) records the successful replay after a local environment restart. [CLOUD_DIAGNOSTICS.json](CLOUD_DIAGNOSTICS.json) retains 96 exact rational checks, all four arms, both starts, and all twelve temporal sources.

Archives retain every stage's outputs, logs, costs, policy locks, indices, and forecasts. Selected result JSON files make the main claims reviewable without unpacking. `DELIVERY_MANIFEST.json` binds the published files and grants no execution authority.
