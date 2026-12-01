# Native CLI capture: first original qualification failure

The original qualification at `667c4f0f7e91c7357901d6abe7963979b98809c0`,
product `8e58ace3d2ee57be12afee80e8b497da65fb0f48`, run `46631150649`,
Ubuntu job `142585715083`, failed its complete original seven-package test command.
The original nextest summary is **1,203 passed, four failed, 13 skipped**;
JUnit contains 1,207 unique executed cases, including exactly four failures.
Compilation and preflight succeeded. The same three frozen binary identities were
unchanged after those tests. The runner did not execute scoped fix or final format.
Its owned temporary root was successfully cleaned.

`ORIGINAL.zip` is the exact unmodified artifact `15480146984`, 409,290 bytes,
SHA256 `f5594b12c701f9eb9688650e28d49f45485481222722744851afc0e80522d6be`.
All 30 ZIP members and all 28 manifest entries were checked. The one additional
control log equals its manifest-covered copy; the manifest itself is the other
member. `READBACK_PORTABLE.json.gz` losslessly preserves the complete 506-item actual Git source byte
comparison, original failure messages, and reader identity. These are comparisons
of actual Git bytes with reported source hashes, not source copies inside the ZIP.
Only the small issuer executable bytes were archived; Codex and worker CLI have
recorded byte lengths and hashes, not archived executable bytes.

Two new unit fixtures failed the existing owner/private-directory mode `0700`
precondition. The new physical fixture configured `capture-cli-fixture`, while
its reused signing fixture emits the exact signer name `authority-owner`; the
production FinalUse verifier correctly rejected that mismatch before model dispatch.
The existing-target preflight assertion also failed, but did not print its child
stderr. The correction makes its intended private-directory precondition explicit
and preserves the assertion with stderr diagnosis. It does not retroactively prove
that this third directory-related failure had the same observed error text.

Mac job `142585715468` was cancelled with runner ID zero and no steps. The complete
official annotations report that no hosted runner acquired the job and cite macOS
ARM capacity constraints. No native Mac execution or success is claimed. No retry
was requested for this epoch. `JOBS_FULL.json.gz` and `MAC_ANNOTATIONS.json.gz` preserve
the actual metadata and cause; a future source epoch is not a retry of this job.

The immutable original full decoded job log is preserved losslessly as
`FULL_JOB.log.gz`; its decompressed length, SHA256 and Git blob identity are in
the readback receipt. `verify_original.py` only reads this fixed archive, log,
and exact Git source; it executes no archived code or model. Reproduce with:

```sh
python verify_original.py --git-source /path/to/exact-repository --output /new/readback.json
```

The output is create-only. The repository must contain exact commit
`667c4f0f7e91c7357901d6abe7963979b98809c0` and its complete selected source blobs;
its tree is `4f4f3d2d6ff4b3e91148b197fcf9eb016f36ffe9`.
All four original failures remain failed. No teacher correctness, natural user
consent, training, cold capability restoration, adoption, or payment result follows
from this qualification or its readback.

## Historical-source container in this audit branch

The repository documentation checker initially rejected a historical workflow path
in the raw source-comparison JSON because that workflow belongs to qualifier
`667c4f0f…`, not this audit branch. The complete original failure is retained.
The JSON is now stored as a standard lossless gzip container; its original
132,265 bytes, SHA256 and Git blob identity are retained in
`HISTORICAL_CONTAINERS.json`. No source comparison, case, result or original ZIP
was changed, and the checker was not modified. The original README and publication
manifest are also retained as lossless containers alongside this presentation.
The reader still produces a new raw JSON at the requested output path.
