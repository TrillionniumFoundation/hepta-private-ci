# Chain V15 repair, validation and publication

The fixed published head is **1abac952215f75b797f7310232481ec464a22efd** (C), a metadata-only child of source checkpoint **5d012b7f031e842dae9b8aab8b69414db271b92c** (S). It extends the earlier published V14 head 3a0fdcfcd6db255b7673aa4eede3fbf05effde34 through a normal fast-forward push.

The existing remote checks exposed an owner-cleared README violation and two completion-reader failures on the already redacted public log. S restores the empty README, adds a separate exact redacted-view reader, runs all 13 old plus 10 new controls, and updates the strict business collector to 23. It adds a V15 source/publication route without changing frozen V2–V14 metadata or relaxing count, skip, source or qualification conditions.

## Reviewable evidence

- [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json): fourteen scoped checks on exact S/C, including direct ancestry, twelve source paths, 669 coverage rows, all 1692 native/config inventory entries, frozen identities and strict test-count refusals.
- [CHAIN_V15_PUBLIC_EVIDENCE.tar.gz](CHAIN_V15_PUBLIC_EVIDENCE.tar.gz): 36 files with the actual local test and publication logs, source-only refusal, earlier CI failure summary, receipts and full manifest.
- [PUBLIC_EVIDENCE_INVENTORY.json](PUBLIC_EVIDENCE_INVENTORY.json): every archive member's exact path, byte length and stored digest.
- [PUBLIC_EVIDENCE_HANDOFF.json](PUBLIC_EVIDENCE_HANDOFF.json) and [EVIDENCE_README.md](EVIDENCE_README.md): original versus public projection identities and verified compression roundtrips.
- [publication/ROOT_PUBLICATION.json](publication/ROOT_PUBLICATION.json): root's required preflight, normal ProfHepta push and matching Git remote readback.
- [publication/REMOTE_CI.json](publication/REMOTE_CI.json): exact-C remote state; its raw API page is retained as lossless gzip.
- [MAIN_FIXED_POINT.json](MAIN_FIXED_POINT.json): final unchanged main observations for both repositories, with the complete source report stored as lossless gzip.
- [INTEGRATION_MANIFEST.json](INTEGRATION_MANIFEST.json): published file identities, archive/member checks and root receipt coverage.

## Executed validation

| Observation | Result | Exact scope |
|---|---:|---|
| V15 successor controls | 18 passed | Rerun on actual S |
| Completion controls | 23 passed | Rerun on actual S; no skips |
| Boundary controls | 59 passed | Matching pre-commit candidate bytes; receipt remains source-null |
| Source-integrity controls | 43 passed | Matching pre-commit candidate bytes; receipt remains source-null |
| Original detailed-contract checker | Passed | 18 modules, 39 operations, 12 wire tags; acceptance false |
| Locked/offline/no-deps Cargo metadata | Passed | 26 packages/26 members; no dependency build |
| Source-only publication | Correctly refused | Complete V15 metadata required |
| Final staged/push/structure checks | Passed | PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO |
| Independent source/receipt review | 14 checks passed | No new model or native execution |

The archived author publication summary was created before root's push and correctly says that the author did not push. The separate root publication receipt records the subsequent successful remote update. These are consecutive observations.

## Remote status and qualification

Root read C from Git and PR #1120 after the normal push at 2026-12-27T19:51:10Z. The complete 49-run API snapshot at 19:54:10Z contains **48 queued and one skipped**, with zero completed successes or failures. Pending work is not CI success; future registrations and results can differ.

All private-original, full physical-worktree, authenticated-owner, historical-semantic and production qualification limits remain as stated in the original reports. Fixed public projections are not private original evidence. The archive preserves three explicit auxiliary path projections and their original/public digests; the four test terminal logs and independent review preserve original content identities. This integration only packages and checks bytes; it runs no training or test suite.

The original push stderr contains whitespace emitted by GitHub. It is stored as lossless gzip to preserve every byte while satisfying the repository whitespace gate. ROOT_PUBLICATION.json retains its logical raw filename and digest; INTEGRATION_MANIFEST.json maps that raw stream to its compressed storage.
