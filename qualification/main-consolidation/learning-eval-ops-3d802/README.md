# Learning Eval operations history 3d802

This directory retains the exact original operations workflow, 11 encoded payload parts and the authenticated decoded patch as inactive gzip archives. The original commit remains a real merge parent. SOURCE_RETENTION.json keeps the complete path-by-path integration decisions and records both the original content identity and the stored archive identity.

Each archive contains one gzip member with no stored filename and a zero timestamp. In each manifest entry, archive_path, archive_encoding, archive_bytes and archive_sha256 identify the stored file. Decompress that file before checking the existing bytes, sha256 and, for the 12 original files, original_blob fields. Decompression reproduces the original text byte for byte. The previous uncompressed representation and its manifest remain in the parent Git history, identified by archive_representation.previous_manifest.

The original base64 delivery has one extra byte in part-07. The earlier bounded one-byte removal search yielded one result matching both original workflow SHA-256 values. The damaged original parts remain unchanged after decompression; the manifest retains the exact repair and provenance. The existing payload.compressed_sha256 still identifies that authenticated original workflow payload; it is distinct from the new archive_sha256 storage checksum.

The decoded patch contains 54 Rust formatting-only changes, two helper/API-fixture changes in a retired namespace, and six documentation/script changes. The current evaluator namespace and APIs differ. These archives preserve those changes without overwriting current sources or activating the old workflow. They preserve source history and do not establish passing runtime qualification or full product equivalence.

To inspect a retained text, use gzip -dc with its archive_path, and check the decompressed bytes against the manifest before using them. The Rust sources, workflow gates and spelling-check configuration are unchanged by this storage conversion.

## Restore the retained source files

The preceding account records the original retention layout. The 13 compressed
storage files are now retained in the exact Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`,
with their original names and bytes. `retained_tree.json` pins all 14 other
members of this historical directory, including the unchanged retention and
dependency metadata. It records every path, Git mode and blob identity, byte
count and SHA-256. The 14 members total 225,187 bytes.
The original top-level README is the one excluded manifest path: its complete
text remains above, followed only by this recovery guidance, and its original
bytes also remain at the pinned ancestor.

From the current repository root, restore to a new private directory before
using an original relative path or an archive command described above:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/learning-eval-ops-3d802/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/learning-eval-ops-3d802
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
