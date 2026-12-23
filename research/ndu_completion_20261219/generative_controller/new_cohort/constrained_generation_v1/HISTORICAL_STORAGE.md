# Historical manifest storage mapping

The Windows qualification at commit `64a549e870526c4ee5cad937ce6beb2349357e2a`
passed all 9 native path tests and then failed the clean-worktree check.
The snapshot tracked two different files named `SOURCE_MANIFEST.json` and
`source_manifest.json` in `history_v1`. Their names collide on a
case-insensitive filesystem.

Only the latter storage name becomes `review_stage_source_manifest.json`.
Its 4,897 bytes, SHA-256 `cf0dfea2589e3124e58c5dabdcacf7c58d869b8308d4cef18d4fc27dc26ec3b2`,
and Git blob `2b8aa4f053768958e93c01b7af108cb4c832f60e` stay identical.
The uppercase actor manifest and all original scientific sources are unchanged.

Three preserved freezes still describe the historical name:
`ACTOR_SOURCE_FREEZE_V2.json`,
`history_v2/ACTOR_SOURCE_FREEZE_V2.json`, and
`ACTOR_SOURCE_FREEZE_V3.json`.
Their contents and hashes are preserved. `HISTORICAL_PATH_RELOCATIONS.json`
records their complete identities and the one storage mapping.

A reader of that exact frozen member uses
`historical_manifest_paths.read_frozen_entry(repo_root, entry)`.
It accepts only the original path, size, and SHA-256 triple, reads the renamed
file, and checks its complete bytes. It must not fall back to opening the old
lowercase spelling: on Windows that spelling could open the different uppercase
manifest.

Run the bounded metadata check with:

```sh
python3 historical_manifest_paths.py --repo-root /path/to/checkout
```

The check validates the mapped entry through each of the three unchanged
freezes and verifies the different uppercase peer. It does not claim to verify
all other members of those historical freezes or rerun any actor.

In the fixed 42-file project subtree, the only lowercase-name references are
the three freeze entries. The current `bundle.py` writes the uppercase
`SOURCE_MANIFEST.json`; `run_cloud.py` consumes embedded source/plan/input
values and does not open the relocated history file. Their bytes and runtime
interfaces are unchanged. Restoration to the historical layout remains possible
on a case-sensitive filesystem using the explicit mapping.
