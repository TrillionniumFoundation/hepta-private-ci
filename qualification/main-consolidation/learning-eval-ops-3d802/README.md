# Learning Eval operations history 3d802

This directory retains the exact original operations workflow, 11 encoded payload parts and the authenticated decoded patch as inactive gzip archives. The original commit remains a real merge parent. SOURCE_RETENTION.json keeps the complete path-by-path integration decisions and records both the original content identity and the stored archive identity.

Each archive contains one gzip member with no stored filename and a zero timestamp. In each manifest entry, archive_path, archive_encoding, archive_bytes and archive_sha256 identify the stored file. Decompress that file before checking the existing bytes, sha256 and, for the 12 original files, original_blob fields. Decompression reproduces the original text byte for byte. The previous uncompressed representation and its manifest remain in the parent Git history, identified by archive_representation.previous_manifest.

The original base64 delivery has one extra byte in part-07. The earlier bounded one-byte removal search yielded one result matching both original workflow SHA-256 values. The damaged original parts remain unchanged after decompression; the manifest retains the exact repair and provenance. The existing payload.compressed_sha256 still identifies that authenticated original workflow payload; it is distinct from the new archive_sha256 storage checksum.

The decoded patch contains 54 Rust formatting-only changes, two helper/API-fixture changes in a retired namespace, and six documentation/script changes. The current evaluator namespace and APIs differ. These archives preserve those changes without overwriting current sources or activating the old workflow. They preserve source history and do not establish passing runtime qualification or full product equivalence.

To inspect a retained text, use gzip -dc with its archive_path, and check the decompressed bytes against the manifest before using them. The Rust sources, workflow gates and spelling-check configuration are unchanged by this storage conversion.
