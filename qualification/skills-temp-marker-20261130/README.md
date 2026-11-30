# Missing-project-marker fixture isolation

The blocking shard [142235268449](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46528270784/job/142235268449) failed `repo_ancestry_without_project_marker_does_not_walk_parents` twice. Its real local filesystem scan returned the outer skills root as well as the current-directory root.

Production project discovery probes every ancestor for a configured marker, defaulting to `.git`. The old test only controlled descendants of `TempDir::new()`; it did not establish that ancestors of the host temporary directory were marker-free. This is a concrete possible cause supported by the source; the original log does not identify which external ancestor contained a marker.

The fixture now supplies a unique, absent, non-empty marker through a session config layer and asserts it is absent along the complete real ancestor chain. It retains the real filesystem scan and the exact roots assertion. The separate test of default `.git` project boundaries and ordering is unchanged. It does not disable discovery with an empty marker list, change production code, widen assertions, or ignore a test.

The dedicated workflow creates `.git` only in its own temporary parent and sets TMPDIR only for its child commands. It fetches the exact original whole test file from a separate pinned sparse checkout and checks Git blob `fee6c1a0398c0f9bacbb60853e20786e804a3271`, requires the exact old runtime failure and both observed root paths, restores the proposed file, then runs the complete `codex-skills-extension` crate under the same temporary ancestor. Scoped fix and final format follow; tests are not rerun after those commands.

Execution evidence is pending the new workflow. A source review or submitted workflow is not a passing reproduction. Complete source, both logs, timing, patches and hashes are uploaded even when a phase fails.

## First actual execution and fixture correction

At exact source `6de123a173147aa5bd0e54a649fff3fc93c13b55`, [run 46535945079 / job 142261801167](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46535945079/job/142261801167) **reproduced the original extra-ancestor assertion failure**: one selected test failed as required (174 other crate tests were filtered out). The original code was checked against its exact Git blob.

The proposed file then compiled and ran all 175 crate tests: 174 passed, one failed, zero skipped. The new fixture failed at TOML mutable indexing with `index not found`; this was a bug in the first proposed fixture, not a remaining production-directory bug. Consequently scoped fix/format did not run and the workflow failed. The next commit replaces missing-key indexing with explicit table insertion, retaining the same marker, real filesystem scan and exact roots assertion. Qualification of that corrected source is separate and pending.

[EXECUTION_RUN_46535945079.zip](EXECUTION_RUN_46535945079.zip) preserves the entire first artifact: 44,120 bytes, SHA-256 `3ce22b8a670a86c8e1160aea99183bdf293445f1c429be1652a2af35d589ae40`, 11 members. Independent readback verified all 10 internal manifest entries and completed exit 0 in job `1a22ecf86e2-4d5a-226`. The full positive-phase failure body is retained, including the exact panic at the new table insertion line.
