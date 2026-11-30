# Missing-project-marker fixture isolation

The blocking shard [142235268449](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46528270784/job/142235268449) failed `repo_ancestry_without_project_marker_does_not_walk_parents` twice. Its real local filesystem scan returned the outer skills root as well as the current-directory root.

Production project discovery probes every ancestor for a configured marker, defaulting to `.git`. The old test only controlled descendants of `TempDir::new()`; it did not establish that ancestors of the host temporary directory were marker-free. This is a concrete possible cause supported by the source; the original log does not identify which external ancestor contained a marker.

The fixture now supplies a unique, absent, non-empty marker through a session config layer and asserts it is absent along the complete real ancestor chain. It retains the real filesystem scan and the exact roots assertion. The separate test of default `.git` project boundaries and ordering is unchanged. It does not disable discovery with an empty marker list, change production code, widen assertions, or ignore a test.

The dedicated workflow creates `.git` only in its own temporary parent and sets TMPDIR only for its child commands. It fetches the exact original whole test file from a separate pinned sparse checkout and checks Git blob `fee6c1a0398c0f9bacbb60853e20786e804a3271`, requires the exact old runtime failure and both observed root paths, restores the proposed file, then runs the complete `codex-skills-extension` crate under the same temporary ancestor. Scoped fix and final format follow; tests are not rerun after those commands.

Execution evidence is pending the new workflow. A source review or submitted workflow is not a passing reproduction. Complete source, both logs, timing, patches and hashes are uploaded even when a phase fails.
