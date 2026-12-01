# Saved Blob upload continuation — draft

The prior process acknowledged exactly one Blob allocation, then the unchanged
upload function called a download-only URL validator and rejected the upload
host before file or HTTP request construction. The original R3 read denial,
R1 preclaim failure, R2 four events and R2 complete process terminal remain
unchanged. A 403 is not treated as absence.

This draft admits only those exact frozen original objects. It keeps the
spent parent slot and uses one fixed child slot that does not depend on the
new source version. Claim creation and parent fsync precede every new request.
An incomplete, failed or unknown child slot cannot be refreshed or replayed.

The first operation uses the original complete Blob zero ACK and its exact
session URI, token and whole file. It does not allocate Blob zero again. Only
after its complete PUT succeeds may the next five original ordinals be
allocated and uploaded in order, followed by one private CreateDataset. The
cumulative ceiling stays six allocations, six whole-file PUTs and one Create.
Version, Update and Delete have no route. Create cannot include an existing
Dataset ID except an exact integer proto default zero.

## Upload boundary

The new upload-only validator accepts the exact HTTPS host
`www.googleapis.com`, the observed Cloud Storage upload path shape and the
two required resumable-session query fields. It never changes the URL, follows
a redirect, adds API authorization, retries, probes an upload offset, or
restarts an upload. The old download allowlist remains byte-identical.

Every PUT sends the entire already-open, hashed input with Content-Length and
the full Content-Range. The consumed byte count and SHA, stable source identity,
bounded original response, no Transfer-Encoding, observed EOF, declared Content-Length
equality when present, and a complete HTTP 200/201 must all pass. A 308,
HTTP error, partial response or timeout stops the child. Available original
response bytes are saved before an ACK is promoted. A later persistence failure
cannot make the fixed child claim reusable.

Create success alone does not admit a Dataset mount. The unchanged formal
read-only observer must affirm the original owner/ref/id, private version one,
the exact six-file inventory, and every versioned whole-file hash. This is
private input delivery only; it grants no model, entropy or numerical authority.

## Source and prior binding

`PROTOCOL.json` lists all eight runtime source pins. Five unchanged dependencies
are referenced by their original immutable repository paths rather than copied
into this public directory. The two private original terminal files are staged
separately and authenticated by full bytes and SHA; their contents are not
public. The claimed old source is authenticated as old source, not relabeled as
the new executable.

Primary contract evidence is the pinned Kaggle uploader and Google Cloud's
published JSON endpoint and single-chunk resumable-upload specification. It
does not establish that a future upload will succeed or that a current Dataset
exists. The prior safe evidence is in
`qualification/wsp_dataset_server_create_only_20261201/evidence/r2_upload_host_stop`
at commit `6b6bc1a3184b0d66e8c1e6c1965cdd7966639f45`.

## Only two new offline controls

The first uses the new real Request construction, counted file stream, local
locks, durable child claim and journals, with fake OAuth/SDK/RPC/HTTP, to cover
the saved capability, remaining order, one private Create and versioned
whole-file readback. It also checks byte-unchanged prior journals and rejection
of a new source version or a Blob zero allocation.

The second covers malformed upload capabilities, a real in-memory stdlib short
Content-Length response, refusal even of a complete chunked response,
308/partial HTTP error/timeout
prefixes, refusal of any replay, an ineligible prior error and a parent-fsync
failure that leaves a spent incomplete child. Network and subprocess creation
inside the test child are forbidden. No old control suite or original Dataset
input is executed. Both control and provider protocols remain non-executable
drafts until separately frozen after review.

The repair rejects every Transfer-Encoding response. Standard library chunked
decoding is not promoted into a strict wire-termination proof. Such responses
retain their returned bounded prefix and remain unknown, with no retry.
