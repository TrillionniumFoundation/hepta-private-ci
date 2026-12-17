# MUNI checkpoint transport recovery v3

## Observed predecessor failure

The explicit v2 transfer (durable job 1a2831a5b82-774e-10fd) ended with exit 4 after 1585.8102456119377 seconds. It did not reach its 3600-second source deadline. Seven complete 64 MiB HTTP ranges and 45,088,768 bytes of the eighth were retained before ConnectionResetError [Errno 104]. The predecessor's full receipt and both original logs are preserved alongside this protocol; its scientific forward count is zero.

The current contiguous prefix is reported as 612,368,384 bytes with SHA256 e3430f1aaec017b05a88d2ba2a4f4a92f4f4df14097a8c924dfaae313bceb8d7. The complete predecessor receipt is 6,950 bytes and SHA256 257446d936e46a66299b90ca9a0be2198af36ee0bc4d730640ba662f0c3a0174. A separate h.file_info request returned INVALID_ARGUMENT and is not represented as an independent hash pass. Before any new network bytes, v3 must lock and fully rehash the actual prefix and compare both its size and hash with this frozen receipt.

## Prospective continuation

This is an explicit recovery of the same asset after inspection of a known transport failure. Each request is attempted once; there is no automatic request or job retry. The canonical revision, ETag, final bytes and SHA256 remain exactly those fixed by v2. No model or scientific parameter is changed.

Each new range is at most 16 MiB, reducing the amount exposed to one connection reset. Ranges append to the same regular, single-link native cache file. HTTP 206, Content-Range, Content-Length and pinned ETag must all match. The checkpoint is not split into cloud inputs. A complete final size and SHA256 match is required before create-only publication; an existing final asset stops the process for reconciliation.

The source remains bounded by 3600 seconds in total, 600 seconds per segment and 30 seconds per socket operation. The external supervisor remains bounded by 3660 seconds, 512 MiB MemoryMax, one CPU quota and nice 10. Existing file-size limits are observed and never raised. Deadline or transport failure retains available bytes and writes a new failure receipt in a fresh v3 directory; it never overwrites v1/v2 evidence.

Pinned v3 source: 8,868 bytes, 173 lines, SHA256 f8ec64bcd6b57d2f9e3ead7abceca40de42ac6d3244ddd7f12fe6e6895348347, Git blob 237bdac6554e25034b3a08b6c13003fd0a25c697.

## Scientific boundary

Restoration performs no Torch import, model inventory, neural forward, sampling experiment or training. The already frozen natural-feature protocol, images, seeds, posterior modes, context pairing, Euler counts, utility and limits remain unchanged. A successful transport receipt admits a separate dependency and asset check; it does not itself count as an executed natural-image experiment.
