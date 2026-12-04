# Three critical JavaScript dependency fixes

This change updates the existing root resolutions and the pnpm lockfile to
Handlebars 4.7.10 and proxy-addr 2.0.8. It targets three critical advisories in
the default-branch dependency snapshot. It does not establish that every
dependency is secure, that an affected input reached a deployment, or that
GitHub has closed the alerts before this branch is merged.

## Source and alert coverage

The hepta-private-ci source baseline is
`ca038cae022d5371b6ee0a44c333d221d03c002c`. The accompanying Chain alert snapshot
is against its default branch, whose observed source was
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`.

The two `*-public-advisory-facts.json` files preserve all returned open alerts,
including medium and low severities, rather than only the selected fixes.
They contain public advisory identifiers, packages, manifest paths, affected
and fixed versions, and counts; private alert URLs and account metadata were
excluded. Advisory severity and ranges are the retrieved provider assertions.
A missing first patched version is preserved as null.

| Repository snapshot | Critical | High | Medium | Low | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| hepta-private-ci main | 3 | 54 | 62 | 11 | 130 |
| Trillionnium-Chain main | 0 | 4 | 3 | 8 | 15 |

## Fixed scope and observed dependency paths

| Advisory | Affected lock entry | Replacement | Observed path |
| --- | --- | --- | --- |
| [GHSA-8r5x-fm3f-whwj](https://github.com/advisories/GHSA-8r5x-fm3f-whwj) | handlebars 4.7.9 | 4.7.10 | TypeScript SDK development dependency ts-jest |
| [GHSA-p8wg-vrv2-v86f](https://github.com/advisories/GHSA-p8wg-vrv2-v86f) | handlebars 4.7.9 | 4.7.10 | TypeScript SDK development dependency ts-jest |
| [GHSA-jqcg-44mw-7w3h](https://github.com/advisories/GHSA-jqcg-44mw-7w3h) | proxy-addr 2.0.7 | 2.0.8 | SDK MCP conformance tooling, MCP SDK, Express |

The manifest and lockfile place these dependencies in development/test
tooling. The Rust runtime does not link these npm packages. Searches of the
SDK and its conformance harness did not find a production Handlebars template
or Express trust-proxy configuration using these vulnerable inputs. This
limits the reachability evidence; it does not prove all deployments safe.
The conformance suite does run local server/tooling processes.

The lock was regenerated with the repository-pinned pnpm 10.34.5. Only these
two resolved package versions change; pnpm also refreshed the existing
eslint 9.36.0 deprecation metadata. Production SDK API and Rust dependencies
are unchanged.

## Behavior evidence

`COUNTEREXAMPLES.json` records separate installations of the affected and
patched upstream packages. The AST payload only throws a distinctive Error;
it does not start a process, write a file, or access a network endpoint.

| Controlled input | Affected versions | Patched versions |
| --- | --- | --- |
| Non-array Program.blockParams length injected into an AST | Injected marker executes | Invalid AST error before execution |
| Function constructor reached through an exposed prototype object | Function constructor exposed | Empty result |
| IPv4 client against a too-short mapped IPv6 trust prefix | Outside client trusted | Outside client rejected |
| IPv4 client against unrelated `::/1` trust prefix | Client trusted | Client rejected |
| IPv4 client inside the correctly sized mapped prefix | Trusted | Trusted |

`sdk/typescript/tests/dependencySecurity.test.ts` exercises the actual
workspace-resolved transitive packages, alongside existing SDK exec tests.
`RESULT.json` binds the successful validation commands to SHA256 digests of
all three changed source/lock/test files.

The original lint stdout is gzip-compressed to retain its final blank line
without introducing trailing whitespace into a text diff. Its decompressed
SHA256 is `0deeee035b976bab1cc678fdd386e5d750816f2d7763aa002a32ca21a7f6c918`.

Validation on the exact recorded source:

- Frozen pnpm install completed successfully with lifecycle scripts disabled.
- Jest: 2 suites and 17 tests passed, including the three security regressions.
- TypeScript SDK build and lint both exited zero.
- The required final `just fmt` exited zero and found no applicable changed
  files. Prettier had already formatted the changed TypeScript test.
- The official MCP conformance suite was not run: its Git dependency is not
  built by an install with lifecycle scripts disabled. This is not a claim
  of a full SDK integration test run.

## Work that remains outside this change

The 54 high hepta alerts remain in the snapshot: 45 npm entries and 9 Python
SDK uv.lock entries. The Python entries concern datamodel-code-generator and
Black and require a separate compatibility-tested change. Chain's four high
alerts concern Transformers 4.57.3; upgrading across its major version must
preserve controlled model loading and historical evaluation replay.

The current `.github/dependabot.yaml` does not configure npm-root or Python
uv update jobs. No open Dependabot PRs for hepta were returned by the focused
search, and no open PR matched the two targeted package names. The initial
unbounded pull-request listing timed out and is not used as completeness
evidence. No update schedule or branch protection was changed here.
