# Historical WSP value and protected rank sources

This directory preserves the original source and records from commit a0ffa30dcd8be2071653b69c7c1a6262457fd0fe and its fifteen original commits.

SOURCE_ARCHIVE.tar.xz contains the 86 final files under source-root/, seven earlier versions under versions/<original-blob>/, and sixteen exact original dependency files. Every member has been compared byte for byte with its original Git object. Original relative workflow and source layouts are retained. The archive is inert; it does not install workflows, run research programs or change current product code.

SOURCE_RETENTION.json records every original version, real parent edge, frozen ref scope, archive hash and review boundary. DEPENDENCY_INDEX.json records exact source pins, source selection and external input limits.

Old success and failure records remain historical. The two input manifests contain overlapping sets of external data; only the original protocol bytes in the rank manifest are also present in Git. Other referenced private inputs and generated outputs have not been imported. This preservation does not claim a new model result, host profile, scientific qualification or permission to repeat a study.

Current repository guards are recorded separately against the exact assembled commit. The current root README, active workflows and Rust source are preserved.

## Restore the retained source files

The preceding account records the original retention layout. The 1 compressed
storage files are now retained in the exact Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`,
with their original names and bytes. `retained_tree.json` pins all 3 other
members of this historical directory, including the unchanged retention and
dependency metadata. It records every path, Git mode and blob identity, byte
count and SHA-256. The 3 members total 537,083 bytes.
The original top-level README is the one excluded manifest path: its complete
text remains above, followed only by this recovery guidance, and its original
bytes also remain at the pinned ancestor.

From the current repository root, restore to a new private directory before
using an original relative path or an archive command described above:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/wsp_value_rank_history_20261211/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/wsp_value_rank_history_20261211
```

The output keeps the original subtree layout. Resolve repository-relative
historical paths from `/absolute/private/history-root`; the recovery command
neither runs an old reader nor extracts an archive. References to external
source roots, data, model weights, executables or omitted historical inputs keep
their original limitations. Recovery grants no permission or current authority
to execute historical workflows, experiments or security probes.

A complete local Git repository containing the pinned commit and blobs is
required for files absent from the current checkout. A shallow checkout can
supply `--source-repository /absolute/path/to/complete/local/repository`.
A source ZIP or a machine without Git can instead supply
`--stored-root /absolute/path/to/original-repository-relative-files`. That
explicit directory must contain the original missing files at the same paths;
a source ZIP alone does not contain retired payloads. No network fetch or
implicit download is performed. Existing corrupt files, symlinks and identity
mismatches are rejected, and an existing output directory is never overwritten.
All inputs are checked before output creation; an output I/O failure can leave
only the newly created partial directory.
