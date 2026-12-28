# Supplementary research evidence delivery

Two completed evidence archives were added once to the existing private draft
release 501262174. The release remained a draft prerelease with its existing
target commit. No source branch or tag was changed by the asset uploader.

| New asset | Asset ID | Bytes | Complete SHA-256 |
| --- | --- | --- | --- |
| f83-supplement-v1-integration-compile-c6fae3bddc8e4276.zip | 961113638 | 31,701,863 | c6fae3bddc8e4276419edba0135905cda4b36fddca1184b6ba156b3ff1686754 |
| f83-supplement-v1-transport-a85fa8347edbb315.tar.gz | 961117053 | 289,514 | a85fa8347edbb31507a51df2e093460160a3944e7c7ad7b4ef4f99b789b36493 |

The first archive preserves the already completed integration compile gate.
The second preserves the already completed ordinary Git push and exact
duplicate-chunk cleanup, including their earlier failed attempts. These
uploads do not re-execute any gate, test, model, proof search or cleanup.

## Observed execution

The exact frozen uploader ran on Pocket as job
`1a2bea9a686-49c7-d539` and naturally exited 0. Both POSTs succeeded on their
first attempt. Their owned-command elapsed times were 54.663865023 seconds
and 3.824194298 seconds. All nine actual GitHub CLI commands had original
successful wait4 receipts, zero stderr, no timeout and no forced signal.
The prior Mac-to-Pocket transfer and the small return metadata copy also
completed with their own unchanged-source checks and original receipts.

The final two-page API observation contained 113 assets. Exactly 108 are
the tracked verified targets: the prior 106 unchanged asset identities
and these two additions. Five other observed assets are not upgraded into
this verified target set. In particular, the old
`C03_FULL_V1.part-0005` asset ID 960299795 remains a preserved `starter`.
The full before/after API pages are retained. Pagination is not an atomic
server snapshot, and API digest verification is not a new download of
the entire remote payload.

## Evidence layout

`ASSETS.jsonl` maps the 108 tracked names, IDs, sizes and complete digests.
`INDEX.json` binds the exact source, original job IDs, new payloads and
retention scope. `FILES.jsonl` binds every file in
`RELEASE_SUPPLEMENT_METADATA_V1.tar.gz`.

The delivery archive includes the reviewed source, original candidate
versions, exact protocol/invocation, Mac transfer command originals,
runtime API terminal observations, the root transfer readback and the
metadata return-copy originals. It also contains the unchanged
`SUPPLEMENT_UPLOAD_ORIGINALS_V1.tar.gz`, whose 61 members preserve all
Pocket upload command outputs, actual page data, result/dispatch records
and the original upload receipt. Every nested member was checked against
its original byte digest. No private credential material or earlier
private curl-header trace is included.

The two full payloads remain on their original hosts and in the private
draft release. This delivery performs no cleanup, deletion, asset
replacement, release publication or automatic retry. Earlier failures
remain failures in their retained records.

## Limits

This is transport and source-integrity evidence. It does not establish
model quality, positive useful work, independent real-world outcomes,
production adoption, release authority or reward eligibility. Owned
wait4 measurements cover their stated command scope; they do not claim
daemon CPU, arbitrary descendant completion or full lifecycle cost.

No new Rust source, dependency, build, numerical control or test was
executed for this metadata-only delivery. Existing tested-source and
post-style identities are retained in the underlying original packages.
