# Lossless constrained output evidence

`TOKEN_BYTES.json` has schema `hepta.ndu.accepted-ascii-token-table.v1`. Its entire
sorted `ordinary_entries` table contains `[token_id, ASCII_string]` pairs, with
model revision, original tokenizer identities, live special and excluded IDs,
EOS IDs and projected tokenizer contract SHA. Exact `TOKENIZER_ORIGINAL.json` and
`TOKENIZER_CONFIG_ORIGINAL.json` bytes remain in the archives. Offline admission
reconstructs the table from pinned originals; a success boolean is insufficient.

Each raw result retains a `termination_record` with schema
`hepta.ndu.ascii-mask-termination.v1`: mask/raw/token-table SHA256,
`maximum_new_tokens`, `terminal_eos_id`, and `[token_id,start_byte,end_byte]` steps.
Offsets come from actual IDs. Only final EOS advances zero bytes. The raw text
equals both ordinary-token byte concatenation and actual whole-tokenizer decoding.
No quote cleaning or known-character projection is applied.

`OUTPUTS.json` has schema `hepta.ndu.constrained-text-payloads.v1`. Each index entry
contains `packet_index`, `experimental_split`, `action` and `record_artifact`.
The latter has schema `hepta.ndu.gzip-json-record-parts.v1`, `compression: gzip`,
`decoded_bytes`, `decoded_sha256`, `compressed_bytes`, `compressed_sha256`, and
ordered `parts` containing `name`, `bytes`, `sha256`. Verify every part and their
concatenation, bounded-decompress once, verify decoded bytes/SHA, then parse the
complete UTF-8 JSON record. Ordinal is `2*packet_index + int(action == refine)`.
Names are `RECORD_000.json.gz.part000`, with zero-padded ordinal and part index.
Each part is at most 4 MiB; a record has at most eight parts and 512 MiB decoded
bytes. These are engineering ceilings, not requested workload sizes.

The restored record retains raw text, every emitted token, complete finite
post-warper support and exact binary32 scores, canonical normalized-score
statistics, termination offsets, prompt, seed and costs. Ties are never truncated
to twenty entries. Dense GPU matrices and model cache files are not saved.

Collection declares eight exact archives, `ORIGINAL_ARTIFACTS_000.tar.gz` through
`ORIGINAL_ARTIFACTS_007.tar.gz`; unused archives are valid empty files. Archive 0
holds changing metadata and the complete original-file manifest. Archive 1 holds
tokenizer originals and, when it fits, the stable token table. Archives 2–7 hold
record parts. The uncompressed tar ceiling is 16 MiB per archive.
`ARCHIVE_MANIFEST.json` lists every exact member and archive identity. Runtime
manifest, output index and predictions-fixed marker are also fixed artifacts:
twelve declared names, no undeclared collection glob or recursive model cache.

Before dispatch, reserve every maximum-size part of the next record. Capacity
failure stops before another physical call. Metadata and archives refresh before
dispatch, after synchronization and after each complete record. Storage failure
after a call retains the attempted action, physical completion or uncertainty,
error and all written parts. It creates no complete index, retry or substitute.
Partial bytes cannot be admitted as a complete 192-call result. Local evidence
tests perform no neural forward pass and make no semantic-quality claim.
