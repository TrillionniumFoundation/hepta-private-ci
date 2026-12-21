# Historical Cell finite edit and conditional promotion sources

This directory preserves the six original commits ending at 7a81152fe2f3ddcbd56dd47e1e624fc848617791. Their complete changes are 27 additions under the original qualification directory.

SOURCE_ARCHIVE.tar.xz keeps 46 original source and text files at their original relative layout, the exact small promotion evidence archive, and one original verifier version that existed only inside the reconstruction archive. Old source dependencies are frozen with their consumers. These files remain inert; current native action contracts and production code are unchanged.

Three large original evidence archives are retained in the real original commit ancestry, not copied to new current filesystem paths. Five inherited evidence archives already remain byte exact at current repository paths. SOURCE_RETENTION.json and DEPENDENCY_INDEX.json give exact original commit, path, object, size and SHA-256 locations. ARCHIVE_MEMBERS.json.xz contains the full member inventory for the four new original archives. All original outer hashes, member bytes and complete file manifests were verified without running their programs.

The archive records a corrected historical verifier alongside its original version. Previously lost result and protocol bytes remain explicit historical commitments. Original success, failure, cost, reconstructed records and authority limits are unchanged. A conditional statistical result is not permission to publish a model; the original code always returns false for authorized promotion.

Current repository qualification is recorded separately against the assembled commit. This retention does not rerun scientific or security controls, regenerate an original result, or activate old workflows.

## Restore the retained source files

The preceding account records the original retention layout. The 2 compressed
storage files are now retained in the exact Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`,
with their original names and bytes. `retained_tree.json` pins all 4 other
members of this historical directory, including the unchanged retention and
dependency metadata. It records every path, Git mode and blob identity, byte
count and SHA-256. The 4 members total 302,977 bytes.
The original top-level README is the one excluded manifest path: its complete
text remains above, followed only by this recovery guidance, and its original
bytes also remain at the pinned ancestor.

From the current repository root, restore to a new private directory before
using an original relative path or an archive command described above:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/cell_finite_edit_history_20261211/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/cell_finite_edit_history_20261211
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
