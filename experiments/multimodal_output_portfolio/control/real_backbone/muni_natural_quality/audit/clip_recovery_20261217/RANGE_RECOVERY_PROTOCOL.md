# Explicit MUNI checkpoint transport recovery v2

Frozen at 2026-12-17 08:24:09 UTC, before launch.

## Reason and unchanged scientific inputs

The original one-request restoration job `1a283064fa3-774e-fe4` ended with exit 4 after 263.787234265 seconds: the peer reset the connection. Its authoritative status reports failed, not timed out. It wrote 97,517,568 bytes; the exact preserved failure receipt and a separate full-file SHA-256 observation agree on prefix SHA-256 `ccfdaccea7aed840b902ef7b5e81d1b540747f229e3814d91dc0841b10ed7ce3`. The failure is retained unchanged.

This is a new, prospectively bounded repair of that known transport failure. It requests the remainder of the same pinned public asset through contiguous HTTP ranges and appends to the one existing native-host cache file. The requested model revision, final bytes, final digest, cache path, scientific plan and current host limits remain the same.

- Repository revision: `32V/MUNI@052aabbb6f07673a671edae187280a4196fb5917`.
- File: `muni_poe.pth`, 1,315,848,919 bytes.
- Final SHA-256: `067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523`.
- Exact response ETag: `"748aa96b2173625f1bd02a301f089a2877162e3356f41ae7874f56733be86512"`.
- Original failure file SHA-256: `aa09dac99ca02ecdbe0f6934b47780841bb02b0248d72b0f00831e2d65eafd49`.

No weights are loaded, no model inventory is repeated, no neural forward or training occurs. The already successful original inventory remains the inventory evidence. Ranges do not create cloud input pieces or change any provider admission rule.

## Frozen transport and resource limits

- One invocation, stable idempotency key `ndu-muni-checkpoint-range-recovery-20261217-v2`.
- Native configured host `rog`, one CPU quota, 512 MiB MemoryMax, nice 10.
- Source deadline 3,600 seconds; supervisor deadline 3,660 seconds.
- Each response covers at most 64 MiB; socket timeout 30 seconds; each segment deadline at most 600 seconds and never beyond the remaining total deadline.
- Each declared range is attempted once. Automatic retries: zero.
- The longer total allowance is explicit for this repair: the first request transferred about 97.5 MB in 263.8 seconds, leaving about 1.218 GB. Neither that failed job nor its deadline is relabelled.
- Existing RLIMIT_FSIZE is observed before and after and never changed. If it cannot admit the original complete file, stop.
- Require available storage for the exact remaining bytes plus 1 GiB reserve. This is an admission observation, not a space reservation.

## Integrity and failure behavior

The process rehashes the exact old failure receipt and the complete existing prefix before requesting anything. It opens the prefix without following a symlink, locks it exclusively, and requires a regular single-link file of the exact original size. HTTP 206, Content-Range, Content-Length and ETag must match each specific requested segment.

Every completed segment is fsynced and its resulting prefix size and hash are logged. A reset, truncation, incompatible server response, time limit or write failure ends the process without automatic retry, retaining the partial and the failure report. Any later repair requires inspecting this new actual result first.

Only the exact complete size and SHA-256 permit no-replace publication of the final asset. An independently appearing final file or replaced partial is rejected. The directory is fsynced. Existing inventory, source files, environment and model files are not overwritten.

## Frozen source and next dependency

`restore_checkpoint_ranges.py`: 171 lines, 8766 bytes, Git blob `9c180171710a9248e3586305a3d9679966ce6ac9`, SHA-256 `dfab082eef16430ef4337819e52fb5c98a55fc280dca7e3c5fbaaa64320e9edb`. The preparatory check parsed the AST only and did not execute its module.

A successful transfer is only asset restoration. The separate, previously frozen natural-feature admission and 36-plan execution still require their own actual receipts. No scientific result follows from transport success.
