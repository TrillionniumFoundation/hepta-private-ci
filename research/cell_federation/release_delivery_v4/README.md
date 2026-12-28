# Complete V4 research-asset delivery

The existing private draft release contains all 106 frozen targets: 99 ordered archive parts, five auxiliary index/manifest files, the unchanged V3 manifest and the V4 reconstruction manifest. The original uploader completed once with 92 successful new POST responses and 14 previously successful assets retained by ID. No asset was deleted, overwritten or published as a production release.

Release: https://github.com/TrillionniumFoundation/hepta-private-ci/releases/tag/untagged-400549597e087b6c60dc

Five full archives total 1,144,153,861 bytes. Their local parts were read again and reconstructed to the original whole-file SHA256 values. GitHub's final paginated records match every part's name, ID, size and digest. Root independently verified the full metadata correspondence without claiming a fresh one-gigabyte remote download.

## Reconstruction and records

ASSETS.jsonl provides all 106 final name/ID/size/digest/download-URL mappings. ARCHIVES.jsonl gives the five whole-archive identities and every part in order. Download and verify each part, concatenate in that order, then verify the complete size and SHA256 before reading the archive. Explicit successor-v4 asset names preserve earlier incomplete uploads.

V4_RECONSTRUCTION_MANIFEST.json.gz, V4_RECEIPT.json.gz and V4_FINAL_READBACK.json.gz decode to their exact original bytes. V4_ORIGINALS.tar.gz contains 601 members: 599 original source/execution files and two derived verifier files. V4_FILES.jsonl.gz binds each member. ROOT_MAPPING_REVIEW.json is the independent metadata review.

HISTORY_ORIGINALS.tar.gz and HISTORY_FILES.jsonl.gz preserve 159 prior command, source and transport files. HISTORY_EXCLUSIONS.json.gz records 71 duplicate payload files that remain at their original paths. The packing phase checks those excluded files' observed sizes and preserves manifest-expected digests; it does not claim to rehash them. COPY_BINDINGS.json records every copy or transformation.

## Original failures and boundaries

Initial whole-file, chunked V1, parallel V2 and parallel V3 failures and partial receipts remain unchanged. V4 success does not rewrite their exits. Its invocation and later execution-scope note remain distinct; the latter is not preregistration.

Final GitHub pages are non-atomic observations. Original page commands and responses remain in V4_ORIGINALS.tar.gz. This records observed correspondence, not permanent remote availability.

This delivery ran no training, model inference, old controls or source qualification tests. It grants no reward, source independence, production activation or complete lifecycle-cost authority. Every underlying research failure, skip and limited test domain remains intact.

Later compile-only and owner-continuation packages are outside this fixed 106-target inventory and require a separate delivery. Temporary Mac/Pocket originals have not been cleaned up.
