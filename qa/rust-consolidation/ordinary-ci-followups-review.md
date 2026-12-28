# Four ordinary CI branch reviews

The review starts at `1675e86324e4972aac9745c36dc86a18d242966c`. Each donor is an ordinary single-file branch, was outside that commit's ancestry, and was checked against the retained protected-ref inventory. Each integration uses a normal three-way merge and the actual natural common ancestor. No protected or remote ref is changed.

| Donor | Original change | Resolution |
| --- | --- | --- |
| `516531bc21143d95011bbfef9e214cb6fdff88a3` | Ubuntu zlib download mirrors | Keep Launchpad first and the dated snapshot second. Add the original ports/archive URL as the third fallback for each architecture. Keep both package digests and all unrelated patch hunks. |
| `a216f3f3c39514f6e1e77bad2bab49a383899568` | Raise the V8 cold-build job budget from 30 to 90 minutes | Preserve the current explicit policy of 360 minutes for this repository and 30 elsewhere, including every current job, step, feature and test. The entire workflow remains byte-identical to the review base. |
| `398261fdf2f39ad5aa1d590571cd4e0561febf97` | Replace the registry BM25 lock fact with the local stable-hash fact | Both complete affected JSON values already match. The removed key is absent, and the added string and its complete nested dependency/feature object are identical. The standard merge is conflict-free and the entire lockfile is unchanged. |
| `3c1408af15b5284c62869a6e8dfbd96d782a3daa` | Reduce native CI disk pressure and retain diagnostics | Preserve the four existing Cargo variables and the registered fixed-SDK wrapper. Its prepare and after-tests phases cover the donor cleanup and observations while retaining current path, mount and capacity checks. All 15 current jobs and their complete contents remain unchanged. |

## Evidence

The accompanying JSON contains the natural bases, original conflict bodies, per-conflict decisions, complete affected-key comparison, source digests, workflow coverage and original test output.

- The pinned `rules_rs` 0.0.96 archive was downloaded from its official release and checked against the exact Bazel Central Registry integrity recorded in the current lockfile. Both the baseline and candidate patch sequences applied to separate copies of that archive. All 12 check/apply commands passed, including the registry version patch and the existing Windows linker patch. The two resulting source trees differ only by the two additional zlib URLs.
- All 11 original V8 range-selection tests passed with their source bytes unchanged.
- All 24 original runner-disk tests passed with their source bytes unchanged. They cover actual temporary filesystems and record mocked cleanup commands; they do not delete SDKs on the test host.
- The disk wrapper remains registered in the workflow's scope tests. Prepare precedes native tests; after-tests and artifact upload retain their `always()` conditions. The existing `scoped-disk-*.json` artifact pattern includes both reports.
- The final source delta is the two third-priority mirror URLs and the corresponding unified-patch hunk length. No Rust source, test body, build coverage or test threshold is changed.

## Remaining execution

This review does not claim a Rust build, Bazel lock regeneration/build, a zlib package download, or execution on a GitHub-hosted runner. Those remain part of the parent integration's native and CI qualification. The patch-application checks establish compatibility with the pinned upstream source, not current availability of every mirror.
