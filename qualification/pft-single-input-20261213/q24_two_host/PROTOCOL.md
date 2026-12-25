# Two-host Q24 arithmetic qualification

Request: `pft-q24-crosshost-20261214-b8cc-r1`.

Frozen input source: `TrillionniumFoundation/hepta-private-ci@b8cc0561807c4c3e4e98cadd1871edd2a89d6843`, `qualification/pft-anchored-head-20261210/continuation/hepta-parity/{gate,start,next0,next1,start_alt}.json`. All five file hashes and raw big-endian i64 parameter hashes are checked before computation.

Actual feature width is 512. Host `rog` computes columns `[0,256)`; host `ai395` computes `[256,512)`. Each host downloads and validates the same fixed fixtures and calculates its own Python-integer raw products for all action, value and uncertainty rows. Worker arithmetic never divides or adds bias, and does not use expected scores to calculate its products.

The configured hosts are separately addressed and their OS machine identities must differ. They remain under the same operator; this does not attest independent physical hardware or operators. No privacy, Byzantine-training or production-owner claim follows. Machine identifiers and hostnames are hashed in receipts; account credentials/identifiers are excluded.

## Existing native identities

Reuse the exact isolated rehearsal context from `hepta-parity/src/main.rs`: fixture order `gate,start,next0,next1,start_alt`, generation 1, cell `cell:{index}`, encoder SHA-256 of `isolated-head-{index}`, native request `execution:{index}-{case}`. The full native CellHead, input and feature digest encodings are copied from the fixed Rust source; the native files have the same Git blobs at b8cc and audited main b49ecb2.

Each partial binds source commit, work request, native request, head, encoder, generation, full feature, column range, column indices, feature slice, weight slice and bias identity. Exact raw integers are decimal strings. These are isolated experiment receipts, not a new production handoff contract.

## Actual transport and aggregation

Launch each worker once through HeptaRuntime `shell_start` with its own stable phase idempotency key. Observe unknown starts using the original job ID. Do not submit a replacement for an unknown effect.

Read the right receipt from ai395 through the configured-host file API and write those exact bytes to the experiment directory on rog. Record byte hashes and actual RPC wall times. This is a real two-host exchange through the authorized controller, not a direct peer-to-peer transport benchmark.

The rog aggregator checks that the two registered column sets are disjoint and cover all 512 columns, their contexts agree and host fingerprints differ. It sums raw integers, adds the immutable bias once, then performs one division by 2^24 toward zero. Compare all 260 action scores with the existing native oracle, and all 40 auxiliary scores with zero. This session does not recompile Rust or run a full model.

## Rejection controls

After the actual successful receipts are collected, run local corrupted-receipt replays on the aggregator: wrong source version with recomputed envelope hash, duplicate partition, missing partition, incorrect worker bias ownership, and an undeclared extra raw bias. Keep these separate from the real network computation. The last check uses the known fixture output oracle; it is not a general proof that a dishonest worker computed an unknown result correctly.

## Required outputs

Preserve source, two exact receipts, native-binding contexts, aggregate output, rejection reasons, durable host job IDs/statuses, transfer byte hashes and RPC timings. Report fixture download/setup, worker computation with binding hashes, transfer, aggregation and orchestrator wall time separately. Human scheduling gaps and polling delays are not network latency. No speedup claim is made from this small arithmetic qualification.
