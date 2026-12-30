# Frozen branch history audit, 9 December 2026

This package preserves the completed local graph audit and its exact inputs after repeated executor disconnects. It does not replace that audit with a later snapshot. The files were recovered from the original workspace and their hashes were checked before packaging.

## Scope and results

| Item | Frozen value |
| --- | --- |
| Repository | `TrillionniumFoundation/hepta-private-ci` |
| Classification baseline | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| Audited candidate | `9f59e0e4c8f5c122941a1bfcbca45eb2bf713dca` |
| Audit completion time | `2026-12-09T11:01:37.392115+00:00` |
| Frozen branch refs / unique tips | 7,582 / 7,331 |
| Exclusive commits | 45,409 |
| Parent-edge file events | 41,498,323 |
| Protected path edge events | 19,115 |
| Refs with multiple merge bases | 3,111 |
| Conservative protected refs | 1,497 |
| Ordinary Rust-history refs | 5,569 |
| Ordinary other-history refs | 514 |
| Unrelated-history refs requiring review | 1 |
| Candidate-reachable refs | 184 |
| Candidate-reachable ordinary Rust-history refs | 170 |
| Ordinary Rust-history refs still uncovered | 5,399 |

The 1,497 protected refs are a conservative exclusion set, not a count of 1,497 HIA implementations. Some exclusions come from qualification metadata paths. The previous 622 frozen exclusions remain included; the deeper scan identifies 875 additional exclusions, including 871 that the earlier multiple-base review had not classified. The candidate has no recorded exclusive protected-path witness or protected-named tip ancestor. File-event counts count parent-edge events, not distinct source files.

**Reachability and coverage rankings are ancestry evidence. They do not establish retained behavior, safe conflict resolution, or branch retirement authorization.** The Cell circuit integration and any later candidates are outside this frozen candidate scope. Their validation and reachability must be recorded separately.

## Classification method

The script traverses every exact frozen tip with `git rev-list --topo-order --reverse --parents --stdin`, excluding the complete ancestor closure of the frozen baseline. It does not select one merge base to truncate history. All merge bases are recorded, including multiple-base and unrelated-root cases.

For every exclusive commit it parses `git diff-tree --root -r -m --raw -z --no-renames --no-abbrev --stdin`. NUL-delimited paths and disabled rename detection retain old rename paths, historical additions followed by deletions, and every merge-parent edge. A case-insensitive `hia` substring in a path is conservative protected evidence. A merge edge whose postimage is identical to the frozen baseline is shared-baseline import/return rather than newly introduced work; existing parent evidence still propagates. This particular baseline contained zero protected paths.

Protected names in the frozen snapshot are excluded unconditionally. An ordinary branch descending from an exclusive protected-named tip is also excluded. Previously frozen name exclusions remain protected even if a name points to a new commit. Rust history uses `.rs`, `Cargo.toml` and `Cargo.lock` paths. The one unrelated history is classified for review and excluded from ordinary merge rankings.

Branch names that existed before the frozen snapshots and were already removed are unavailable. Archive contents are not interpreted by this graph path classifier. No remote ref was changed by the audit.

## Exact provenance

- Frozen heads SHA256: `c11c994c644e8ff854c6792eba19a603be4bab5e0262ecbbef158e095b8d7a95`.
- Audit script SHA256: `5caf94e2e94cf0c79a26e3dea258631f6f91add5e5c2024df6b86c3385393a4e`.
- Uncompressed exclusive graph SHA256: `84faba8f7c036d7e5c3d3657f1d7e32a28a7eb7b8e0c54d6e683d71008792be4`.
- Original compressed direct evidence SHA256: `f86e2fccf29d65f3e1e698bf72bcce3d7e4eff5a654c9f0efb7a317aa5abad6a`.

`MANIFEST.json` records original byte counts and SHA256 values, encoded stream hashes, ordered parts, and each part hash. Files larger than 360 KiB are split; the existing compressed graph and path evidence are preserved byte for byte without recompression. Large plain JSON and the frozen TSV are compressed once with a deterministic gzip timestamp. The redundant plain commit list is omitted because the full parent graph already contains it. The original prior classification input is included unchanged, together with its generating script when available.

The physical `protected-path-events.jsonl.gz` file restores to the original `hia-path-events.jsonl.gz` logical name. Package paths avoid adding a new protected-path false positive; actual evidence and classification policy are unchanged.

## Verify and reproduce

Run this from any directory with Python 3.9 or later. The verifier only reads the package unless an explicit fresh output directory is supplied.

```sh
python3 qualification/rust_consolidation_20261209/history_audit/restore_evidence.py
python3 qualification/rust_consolidation_20261209/history_audit/restore_evidence.py --out /tmp/hepta-frozen-audit-restored
python3 /tmp/hepta-frozen-audit-restored/test_audit_history.py
python3 /tmp/hepta-frozen-audit-restored/audit_history.py --repo /absolute/path/to/repo --out /tmp/hepta-frozen-audit-rerun --snapshot /tmp/hepta-frozen-audit-restored/remote-heads-frozen.tsv --previous /tmp/hepta-frozen-audit-restored/previous-branch-classification.json --candidate 9f59e0e4c8f5c122941a1bfcbca45eb2bf713dca
```

The reproduction requires all frozen commit and tree objects. The audit disables lazy fetching and does not mutate the working tree or remote refs. Elapsed time, generation time and gzip headers from a new run may differ; compare classification and evidence content using the manifest and original checkpoints.

The real-Git regression fixture covers rename-out of a root protected directory, transient added/deleted paths, ordinary changes sharing a protected baseline, baseline imports, two crisscross merge bases, a merge-only protected path, protected-name aliases and descendants, an old frozen name reassigned to a new tip, and an unrelated repository root. The original passing log is included.
