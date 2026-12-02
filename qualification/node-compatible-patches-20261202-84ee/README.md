# Compatible Node dependency maintenance

This record qualifies the Node dependency update based on
`ca038cae022d5371b6ee0a44c333d221d03c002c`. The production diff consists of
`package.json`, `pnpm-lock.yaml`, and one development dependency in
`sdk/typescript/package.json`. The original SDK source, tests, MCP conformance
runner, regression baseline, and pinned conformance commit are preserved.

## Versions and dependency semantics

| Package                     | Baseline lock  | Candidate lock |
| --------------------------- | -------------- | -------------- |
| `@modelcontextprotocol/sdk` | 1.26.0         | 1.32.0         |
| `body-parser`               | 2.2.2          | 2.4.0          |
| `brace-expansion`           | 1.1.12, 5.0.5  | 1.1.20, 5.0.11 |
| `browserslist`              | 4.26.2         | 4.28.7         |
| `fast-uri`                  | 3.1.1          | 3.1.7          |
| `ip-address`                | 10.1.0         | 10.3.1         |
| `js-yaml`                   | 3.14.1, 4.1.0  | 3.15.2, 4.3.2  |
| `nanoid`                    | 3.3.11         | 3.3.18         |
| `postcss`                   | 8.5.6          | 8.5.18         |
| `source-map-js`             | 1.2.1          | 1.2.2          |
| `undici`                    | 7.28.0         | 7.30.1         |
| `zod`                       | 3.25.76, 4.4.3 | 3.25.76, 4.6.6 |

All 14 selected releases were checked against their official npm registry
metadata, including publication time and integrity. Each satisfies the existing
10,080-minute minimum release age. The original metadata read and the successful
retry of three incomplete network responses are both retained. See
`registry-targets.json`, `registry-missing-retry.json`, and
`registry-target-verification.json`.

The Zod 4 override is scoped to `@modelcontextprotocol/conformance>zod`. This
preserves the SDK's existing Zod 3 dependency and MCP SDK's supported union peer
range. The first broad override produced two peer warnings and was replaced;
its lock, manifest and log are preserved. The final installed graph resolves SDK
Zod to 3.25.76, conformance Zod to 4.6.6, and both MCP SDK imports to 1.32.0.
`installed-toolchain.json` records the actual resolved paths and versions.

PostCSS was already present as an optional peer of the SDK build tool in the
baseline lock. Ordinary re-resolution dropped that peer and its Nano ID and
source-map dependencies. The candidate makes PostCSS explicit as an SDK
development dependency, preserving that existing build capability while updating
all three packages. The final lock removes no package names. Its complete
version delta, including normal transitive changes, is in
`lock-version-delta.json`.

The repository's release-age, integrity, exotic-subdependency, trust, and allowed
build policies are retained. `pnpm-workspace.yaml` and `.npmrc` have the same
hashes before and after the update. The official conformance source remains
`49103de6ed70804e940637bf3e9e29e4a3f54e64`. Its prepared CLI artifact is also
hashed in `installed-toolchain.json`.

## Native qualification

Environment: Linux x86-64, Node 22.23.4, pinned pnpm 10.34.5, Rust/Cargo 1.96.0.
Rust toolchain queries and Cargo execution use the `codex-rs` working directory.
The native runtime uses the exact baseline Rust source tree
`050da5d3713d73d6c5eca7f3107c955e27e4c888` with no Rust source changes.

| Command or gate                       | Result                                       | Process wall time |
| ------------------------------------- | -------------------------------------------- | ----------------- |
| Final frozen pnpm install             | exit 0; lock unchanged                       | 1,489.508 s       |
| Original SDK build                    | exit 0                                       | 3.664 s           |
| Original SDK lint                     | exit 0                                       | 5.855 s           |
| Native Codex and code-mode host build | exit 0                                       | 131.830 s         |
| All original SDK Jest suites          | 5 passed; 47 tests passed; 0 pending or todo | 317.260 s         |

Final manifest Prettier checks, README formatting, the required `just fmt`,
and `git diff --check` all succeeded. All three production file hashes remained
identical to the tested candidate. See `final-format-summary.json`.

The 47 tests comprise 22 ordinary run tests, 14 execution tests, four streamed
run tests, five abort tests, and both original MCP conformance tests. The
conformance suite took 262.382 seconds within its original limits. Jest ran in
one process to control host concurrency; assertions, test selection and timeouts
are unchanged. The SDK and conformance source manifest remained identical across
the run. `sdk-test-results.json` contains all individual assertion results;
`sdk-tests-summary.json` and the compressed raw log bind the result to the exact
lock and source inputs.

The frozen installer printed a preliminary 48.6-second completion line while
background platform tarball downloads continued. The table reports the complete
subprocess lifetime, including those downloads. Separate command times overlap
with other work and must not be added as an overall campaign duration.

Reproduction uses the repository's original commands and standard V8 resolver:

```sh
pnpm install --frozen-lockfile
pnpm -r --filter ./sdk/typescript run build
pnpm -r --filter ./sdk/typescript run lint
```

Prepare the matching archive and binding with `scripts/hepta_ci_v8.py` or
`scripts/codex_package/v8.py`, using its required `CODEX_REPO_ROOT` environment
and an output `GITHUB_ENV` file when invoking the CI entrypoint.
Then build from `codex-rs` with the returned `RUSTY_V8_ARCHIVE` and
`RUSTY_V8_SRC_BINDING_PATH` variables:

```sh
cargo build --locked -p codex-cli --bin codex \
  -p codex-code-mode-host --bin codex-code-mode-host
```

Run the complete original SDK suite with `CODEX_EXEC_PATH` pointing to that
Codex binary and the matching code-mode host beside it:

```sh
pnpm -r --filter ./sdk/typescript run test --runInBand
```

## Runtime preparation and retained attempts

The first direct Cargo invocation omitted the repository's standard V8
preparation. The v8 crate's default denoland URL returned 404 for the sandbox
archive, and Cargo exited 101. Its outer diagnostic wrapper exited 0; the
qualification treats the build as failed according to Cargo's actual result.
The raw log and inner result are preserved in `cli-build.log.gz` and
`cli-build-summary.json`.

The correct repository resolver selects the Codex-built
`ptrcomp_sandbox_release` pair for v8 150.4.0. The resolver refreshed the release
checksum manifest and verified both cached artifacts. Their hashes also match
the GitHub release API's asset digests:

| Artifact               | SHA-256                                                            |
| ---------------------- | ------------------------------------------------------------------ |
| Sandbox archive        | `a35c75d1f26e6a983885a45b33490a4ebe54f05050568b32b89cfb421b30b583` |
| Rust binding           | `7727826ae479bdb645e807239fb12d1f8e2e23de7a6cf16f5ee592690d1d8506` |
| Pair checksum manifest | `6774b42c9424c098c72a805c08d4e94be17c591cf02b1dc2633060255a8a61be` |

The first resolver attempt omitted its required repository-root environment and
failed before resolution; that setup error is retained. The successful resolver
used the unmodified repository implementation. See `standard-v8-resolver.json`
and the compressed release metadata from both upstream locations.

A fallback plan prepared an isolated copy of the existing Cargo cache. Copying
completed with exit 0. Its coordinator was held to allow another audit's original
filesystem-intensive gate to run without adding a new native build. After the
standard V8 pair was verified, the unstarted source-build and CLI-only waiting
coordinators were explicitly superseded. No V8 source compilation or Rust test
was interrupted. The actual runtime build then used the prepared isolated target
and the verified standard pair. The preparation, hold and cancellation records
are retained; they are setup costs, not training measurements.

The resulting native binary SHA-256 values are:

- Codex: `c9f191f395d5134c3f84b71c9fa7fe381a847c5bf9f4c4e2d17596d7ba162360`.
- Code-mode host: `f618164a785ed62fe7885dd5fc92087a48a2eb0e4d07902c48f51a435a3bfb4e`.

The host's normal help command and Codex's version command also succeeded.
`standard-runtime-build-environment.json` records the exact source, toolchain,
profile and V8 paths; `standard-runtime-build-summary.json` records binary sizes
and hashes.

## Scope and remaining work

Zod 3.25.76 remains installed for the SDK. Its migration requires separate API
compatibility work, so the existing Zod alert is not considered closed here.
The existing `handlebars` 4.7.9 and `proxy-addr` 2.0.7 pins are also retained;
their separate maintenance change is tracked in
[PR 7955](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7955).

This qualification establishes compatibility for this dependency candidate in
the recorded Linux/Node environment. Repository CI and main-branch integration
are separate gates. Learning quality, cross-user transfer and training speed
retain their own scientific qualification requirements.

`SHA256SUMS` covers every evidence file in this directory except the checksum
list itself. Compressed files retain the exact original bytes on decompression.
