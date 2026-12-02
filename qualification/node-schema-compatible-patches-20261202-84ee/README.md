# Node dependency maintenance and existing Zod sample qualification

This stage follows [#7962](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7962)
at `baede5b692fded47bc216e2803744cc89e98cb2a`. It changes four source files:
the root and TypeScript SDK manifests, `pnpm-lock.yaml`, and the existing
`sdk/typescript/samples/structured_output_zod.ts` sample.

## Change and compatibility boundary

| Package | Previous selected versions | Candidate selected versions |
| --- | --- | --- |
| Handlebars | 4.7.9 | 4.7.10 |
| proxy-addr | 2.0.7 | 2.0.8 |
| Zod | 3.25.76 and 4.6.6 | 4.6.6 |
| zod-to-json-schema | 3.24.6 and 3.25.2 | 3.25.2, retained for MCP |

The SDK sample uses Zod 4's `z.toJSONSchema(schema, { target: "draft-7" })`.
Its obsolete direct converter dependency is removed after replacing its actual
call site. MCP's converter remains installed. No package name disappears from
the lockfile. The SDK runtime source, public API, original tests, TypeScript
configuration, seven-day release-age policy, and integrity/trust policies stay
unchanged.

The actual sample's `summary` string, `status` enum, both required fields and
`additionalProperties: false` are preserved. The schema is **not byte-identical**:
`$schema` changes from `https://json-schema.org/draft/2019-09/schema#` to
`http://json-schema.org/draft-07/schema#`. This evidence covers this existing
sample, without claiming compatibility for arbitrary optional, nullable or
transform schemas, or for every provider.

## Actual validation

| Command or observation | Result |
| --- | --- |
| `pnpm install --frozen-lockfile` | Passed, 6.523 s |
| Original SDK build | Passed, 3.618 s |
| Original SDK lint | Passed, 3.717 s |
| Full original TypeScript project with explicit `--rootDir .` | Passed, 2.716 s |
| Original SDK Jest suite | **5 suites / 47 tests passed**, including both MCP conformance tests; 0 pending |
| Complete Jest subprocess wall time | 317.850 s; Jest's own report is 316.054 s |
| Modified-file Prettier check and required `just fmt` | Passed |
| `git diff --check` | Passed |
| 38 source/configuration hashes through tests and final format | Unchanged |

The first extra TypeScript command omitted `--rootDir .` and exited 2 with
TS2209. The same command also failed with TS2209 on the unchanged base. The
corrected command supplies the project root while retaining the entire original
project, including sources, tests, build configuration and samples. Both failed
records and the successful corrected result are retained. An earlier package
metadata inspection also hit an unexported `package.json`; its real error log
is retained separately and is not a schema regression.

The sample capture executes each actual old/new sample entry point with its own
installed schema libraries. A process-local loader replaces only the SDK import
with an offline call recorder. The complete constructor/startThread/run capture
matches after removing only `$schema`. **No model executes in that observation.**
It supplements the original 47-test result; it adds no test to that denominator.

The tests use the verified, fixed Codex and code-mode-host pair copied from the
`ca038cae022d5371b6ee0a44c333d221d03c002c` Rust source tree. Their byte hashes,
actual Rust 1.96 build provenance and copy cost are retained. The mutable Cargo
target was handed to a separate task before this suite; the suite uses stable
binary copies. No tests were rerun after final formatting.

## Evidence and reproduction

`qualification.json` provides the concise result. `SHA256SUMS` binds every stored
artifact; `artifact-metadata.json.gz` additionally records each raw file's size
and SHA-256 before lossless compression. Machine-generated JSON and logs use
gzip to keep this review stage small; source helpers remain readable.

Run `sha256sum -c SHA256SUMS` here. Use `gzip -dc validation.json.gz` for exact
commands, durations and test counts, and `gzip -dc sdk-test-results.json.gz` for
the original Jest report. Registry publication timestamps and matching lock
integrities are preserved with the installed dependency graph.

To repeat the sample observation after installing each frozen checkout, run
`python3 capture_actual_sample.py --baseline OLD_REPO --candidate NEW_REPO
--runtime FIXED_CODEX --output OUTPUT_DIRECTORY`. The two adjacent `.mjs` files
must remain beside the Python helper. This observation makes no external API
calls and does not change either sample.
