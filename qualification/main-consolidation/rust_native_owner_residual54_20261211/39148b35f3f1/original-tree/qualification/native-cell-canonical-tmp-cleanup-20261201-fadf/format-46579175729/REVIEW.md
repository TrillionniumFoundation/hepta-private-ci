# Mechanical workflow formatting after the original CI failure

PR #7785, parent `8fc36e394c21089a5faa2861ca2142fb72e4c59d`, failed the Prettier step of [job 142409253690](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46579175729/job/142409253690). The preceding `just fmt` check passed. The job checked out merge commit `619bbbd0e87b7ac23831390f266b29f64ff4b2f2` and named precisely the six YAML files included in this repair. Its original complete log is retained losslessly as gzip; READBACK.json records both byte counts and hashes.

The root importer in the unchanged `pnpm-lock.yaml` pins Prettier 3.5.3. Its actual npm package was downloaded and its SHA-512 integrity was compared with that exact lockfile entry before execution. The same procedure pinned the independent YAML parser to the lockfile's yaml 2.9.0. Formatting used the checkout's original `.prettierrc.toml` and ignore rules.

## Actual local results

- Pre-format Prettier check of the six files: exit 1, reproducing all six warnings.
- Prettier write of those same six files: exit 0.
- Post-format Prettier check of the same files: exit 0.
- YAML 1.2 parse and deep comparison of each complete before/after document: all six equal, exit 0; duplicate keys and parse warnings/errors rejected.
- `git diff --check`: exit 0.

The complete mechanical diff changes only the quotation marks around 23 path strings. Five affected workflow files are byte-identical to the PR's `7f5aa0980be069c3e40881f2acc52d80ad6c4622` base before this repair. The canonical temporary-root workflow includes the already-reviewed cleanup branch trigger and explicit Bash shell; both are preserved.

The complete parsed-document comparison covers conditions, permissions, concurrency, step order, command strings, checkout refs, matrices, budgets, and timeouts. The canonical runner still checks out subject `343cbf11238db2a320bbbe7f34df92bd3614bf98`, runs the original Ubuntu/macOS matrix, and retains the 60-minute workflow budget. Runtime code and qualification Python files are unchanged.

READBACK.json contains actual command argv, output, return codes, timings, tool integrity records, source/configuration hashes, inherited preimages, and per-file semantic hashes. VERIFY_YAML_SEMANTICS.cjs is the executed static comparator. FORMATTING.diff is the complete six-file change.

The original job remains failed. This preparation does not claim a new hosted CI or native test pass and did not launch a model, training, or final-panel run. Publishing these workflow-file changes can trigger their existing unchanged PR workflows; no trigger or test scope has been removed to get a green status.
