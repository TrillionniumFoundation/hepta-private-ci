# Frozen explicit CLIP range continuation

Original normal-host GET job1a2764073be-10ced-1ae57 ended at its600-second
bound. Preserve terminal failure SHA256
1c9d69d20b3a267e401fed80ee0565a564ee2293a942c6f58e6b06ce15d1db67.
No archive was imported and no quality output observed.

Read-only inspection SHA256
619bf15e9ad38071de4351a29454ee4305b40d29f37e3eab52d386f431779053
measured212,860,928 prefix bytes with SHA256
a676cf1dcae52bcdc7c3de92110b1503aac7d643ab0fbe7fa531016a23d7c4bd.
Official HEAD returned total932,768,134 bytes, Accept-Ranges bytes,
ETag0x8D9E066B4FC06FA, last-modified26Jan2022. This new contract is based
solely on observed transport progress and is frozen before one continuation.

Keep the original prefix untouched. Copy/verify it in a new task directory.
Exactly one GET at the SAME fixed official URL uses Range bytes=212860928-
and strong quoted If-Range. Require206, exact remaining Content-Range,
matching ETag and remaining Content-Length when present. Reject200 before
reading its body. No second full-file body, implicit retry, alternate model,
mirror, credential read, provider-limit change or cloud-input splitting.

Remaining719,907,206 bytes take about34minutes at the first observed rate.
Prospective bound:2400seconds source I/O,2460seconds supervisor,1CPU,
512MiB MemoryMax. Require2GiB free disk. The final file stays below1GiB
and is accepted ONLY at original full SHA256
b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836.
Report the earlier600seconds and all additional resource use. Retain
progress/failure bytes without treating a prefix as a model.

Unique owner:/root/controller_v2. Stable request
ndu-natural-clip-range-20261214-v1. Runtime does not duplicate the request.
Quality remains the frozen36plans,8photos,300s/360s/4GiB CPU contract.
