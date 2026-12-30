# Restore the frozen source tree

The former `sources/science_repo` directory is indexed as `shared-capture-joint-v1` in `research/source-snapshots/INDEX.json`, pinned to commit `82655405824dbd8bd56d55fd86ae0d11ae35d849`. Its 41 files retain their original bytes, modes and relative paths. The publication manifest, freeze records, results, failed-run history, transport and independent auditor sources remain unchanged.

From the repository root, export into a new short directory outside the checkout:

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot shared-capture-joint-v1 --destination /tmp/hs49-sc --fetch
```

On Windows, select a short nonexistent child such as `C:/hs/sc`. Create its parent first. `--fetch` obtains the exact pinned commit if missing, including in a shallow clone; it does not change the checked-out branch. Every file is verified before export.

## Path mapping for existing readers

| Recorded location | Restored location |
| --- | --- |
| `research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/sources/science_repo/<path>` in the publication manifest | `/tmp/hs49-sc/<path>` |
| `<path>` in `sources/metadata/SOURCE_FREEZE_V1.json` | `/tmp/hs49-sc/<path>` |
| `sources/science_repo/<path>` in `public_archive_member_map` | Public review root's `sources/science_repo/<path>`, using the exported bytes |
| Runtime `--repo` argument | `/tmp/hs49-sc` |

The original entrypoint is `/tmp/hs49-sc/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/qualify_shared_capture.py`. Export restores the original repository-shaped import layout. It does not execute the entrypoint or supply its private inputs, qualified environment, models or other execution arguments.

The preserved `sources/transport/BUILD_BUNDLE.py` reads the original absolute `source_path` entries from source-location metadata. The independent auditors also bind the original host layout and external artifacts. These frozen programs are historical readers, not generic commands for the current checkout. Retain those exact bindings for a full original audit; a source export alone does not satisfy their remaining inputs. Their verification is not skipped or replaced by this migration.

For portable public-byte review, use the manifest mapping procedure in [the snapshot guide](../../../source-snapshots/README.md#recover-public-archive-member-layouts). It combines this exact source export with retained publication files and verifies every mapped member. The original manifest and source-location bytes still describe the original layout. Reconstructing the public member directory does not recreate the original ZIP container or rerun the scientific experiment or its full audit.
