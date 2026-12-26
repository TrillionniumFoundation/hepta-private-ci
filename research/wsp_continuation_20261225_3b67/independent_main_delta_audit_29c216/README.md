# Independent audit of the four-commit WSP increment

This archive contains a read-only audit of the 40 files added or changed between
`2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3` and
`ccc1d00d19d3edfd3f722c28decc024612b4d7cf` in
`TrillionniumFoundation/hepta-private-ci`.

The scientific source files and their original results remain in the pinned
repository. `SOURCE_SNAPSHOT.json` records every exact Git blob, SHA256 and byte
length. `COVERAGE.json` distinguishes full text review from the checks actually
performed on retained arrays and statistics. `EXTRA_EVIDENCE_MANIFEST.json` and
`EVIDENCE_LOCATOR.json` bind the additional retained originals and primary source
files. The Chinese report explains the findings and their limits.

The single independent execution imported no scientific module, read no model
checkpoint and made no model, gradient, HIA or native call. It checked saved
evidence using Python's standard library. Its original result, execution receipt,
stdout, stderr and exact audit script are retained here. Do not confuse this
read-only check with a repeat of the original scientific qualifications.

The private base170 provenance archive is separately retained in Library. It
contains only an existing saved scan collection, the earlier header receipt,
original control receipts and their manifest. It contains no checkpoint payload.
Those original files retain private operator paths and are not intended for Git
publication. Only their hashes and opaque Library locator appear in this archive.

To reproduce the read-only audit, materialize the pinned repository files under
`source/`, the seven pinned evidence files under `evidence/` with the names in
`EXTRA_EVIDENCE_MANIFEST.json`, and the private saved originals from the declared
Library archive. Extract its original base170 collection to a separate evidence
directory, preserving `COLLECTED.zip` beside the extracted members. Then use:

```text
python3 -B audit_saved_wsp_delta.py --snapshot-root AUDIT_ROOT --base-original BASE170_ORIGINALS --prior-header PRIOR_HEADER --output FRESH_RESULT
```

This command is documentation for future review. It was not rerun during archive
assembly. The first result remains unchanged. `MANIFEST.json` lists payload files
only and excludes itself; `PUBLICATION_CONTENTS.json` lists the publishable audit
payload, excluding both itself and the archive manifest to avoid self-reference.
