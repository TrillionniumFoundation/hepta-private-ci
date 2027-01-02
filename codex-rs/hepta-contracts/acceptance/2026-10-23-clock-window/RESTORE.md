# Restore the original clock window snapshot

The retained_tree.json manifest pins all 11 original files at commit
16d1daa65192b152b232d3536f0a87d1fea7b11f, including both original
source-before.json.gz and source-after.json.gz paths. They contain the
same 713,097-byte Git blob 7a4b40a4b21442afea4c1baf2f4cbb20c8002cc7.
Recovery preserves the original compressed bytes and both complete filenames.
The original README.md, publication.json, and seven smaller payload files
remain unchanged.

From the repository root, restore into a new directory:

    python3 -B scripts/restore_retained_tree.py \
      --pin codex-rs/hepta-contracts/acceptance/2026-10-23-clock-window/retained_tree.json \
      --source-repository /path/to/complete/local/repository \
      --output /path/to/new/clock-window-snapshot

For a source ZIP or shallow clone without these local objects, supply
--stored-root /path/to/original/repository-relative/files instead of
--source-repository. No network fetch occurs. Existing corrupt files are
rejected, and an existing output directory is never overwritten. All declared
files are verified before output creation; relative filenames, byte identities,
and executable modes are retained. The restorer does not unpack or execute
the stored payloads.

Use the unchanged publication.json within the restored directory for all nine
original publication records. These are historical results with their original
scope and source identity; recovery does not rerun qualification or grant
current production authority.
