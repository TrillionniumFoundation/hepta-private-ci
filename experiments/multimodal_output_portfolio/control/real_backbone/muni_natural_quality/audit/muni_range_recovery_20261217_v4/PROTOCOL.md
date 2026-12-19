# Bounded MUNI connection-reset recovery v4

## Observed failure and unchanged scientific identity

Durable v3 job 1a2833ba86f-774e-12c2 ended with exit 4 after 935.207131711999 seconds, without a timeout. It completed eleven 16 MiB ranges and retained one MiB of the next before ConnectionResetError [Errno 104]. The full receipt, both original logs and authoritative final status remain alongside this protocol. A separate read-only SSH failure while observing the job is recorded separately; it did not establish that the transfer had stopped.

The retained prefix is 797,966,336 bytes. A successful independent full h.file_info hash equals 6fe03b501d6fc1ab1b8981b67971ca96d898040f78a10262cddba5768f98eaa3; its file remains regular and single-link. The predecessor receipt is 9,355 bytes with SHA256 1d51603637b2ec4935629252ae1dc78dd67b68f1a3fad1cb77479d3fdff150a0. V4 binds both values and rehashes the locked file before any network request.

The final native cache file remains the same 1,315,848,919-byte MUNI checkpoint from revision052aabbb6f07673a671edae187280a4196fb5917, with final SHA256067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523 and the same pinned ETag. No weight, image, seed, generation step, quality score, NDU target or model-evaluation rule changes.

## Prospective transport correction

Earlier v1/v2/v3 attempts had zero automatic retries; their original records remain unchanged. This new version prospectively permits at most eight ConnectionResetError continuations inside one durable operation. It writes at most eight MiB per requested range and issues at most seventy HTTP requests in total.

On a connection reset, v4 retains the exact exception and response identity, flushes/fsyncs accumulated bytes, checks the owned file descriptor's size and the named inode, and records its current prefix hash. It resumes at that precise accumulated offset; no prior byte is overwritten or downloaded as a full-file replay. A ninth reset is terminal. Short bodies without the recognized exception, HTTP errors, authorization/rate-limit responses, wrong range/ETag/length, timeouts, file errors and integrity failures do not trigger this retry handler.

Every range still requires HTTP206, exact Content-Range, exact Content-Length and the pinned ETag. The same file is appended under an exclusive nonblocking lock. A complete byte count and SHA match precede create-only final publication; an existing final file requires reconciliation instead of replacement.

The original one-operation limits remain source3600 seconds, supervisor3660 seconds, per-range600 seconds, socket30 seconds, one CPU,512 MiB and nice10. The retry loop recomputes remaining time from the original start and never resets the total deadline. File-size limits are observed and never enlarged. No cloud input splitting or additional provider allocation occurs.

## Frozen source and execution scope

Source: 10760 bytes, 204 lines, SHA256 b645282dcefa33ff88a1a54dc0929759eb61c2b9c7fb78ccf3f88dc12b79c5b3, Git blob 3b26b53e52deca1ba32b8a97208283b3a18744ab. AST parsing passed without importing or executing the script. Root read the changed network block and the inherited integrity/publication contract before launch.

This operation restores one immutable model asset. Torch imports, model inventory, neural forwards, scientific sampling and training all remain zero. A successful recovery will be followed by the already frozen natural-feature admission and pilot as separately accounted operations.
