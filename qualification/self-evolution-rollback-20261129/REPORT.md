# Independent self-evolution rollback: source identity retention

## Finding and change

Audited source: `TrillionniumFoundation/hepta-private-ci` main
`4e7e4be101d6ef01421cb78c07312d1bc42262d5`.

The prepared selection authenticates generator, evaluator, observer and selector.
The returned opaque selection retained only the selector. Rollback subsequently
accepted a fresh Evaluator signature after comparing it only with that selector.
The original generator or observer could therefore authorize rollback when its
trusted principal also held the Evaluator role. A new principal/key under the
same source controller was also accepted.

The opaque verified selection now retains the verified generator and observer.
Rollback compares their authenticated principal, credential, signing key and
controller with the fresh evaluator, in the same fixed trust/objective context.
The original evaluator and a new independent evaluator remain admissible.
Historical source evidence is an exclusion set; its expiration does not revoke
the ability of an independent fresh evaluator to restore the predecessor.

No public receipt fields, signing payloads, digests, authority grants, dependency
versions or CI/lint policies change. The separate prerequisite commit removes
pre-existing banned Result extraction calls in tests without changing assertions.

## Executed regressions

| Check | Observed result |
| --- | --- |
| Original source with initial three regressions | 1 passed, 2 failed: source-role reuse and same-controller aliases were admitted |
| Final integrated evaluation crate | 122 passed, 0 skipped, including five new rollback regressions |
| Strict `just fix -p codex-hepta-intelligence-eval -- -D warnings` | Passed |
| `just fmt` and `git diff --check` | Passed |

New tests exercise actual Ed25519 evidence verification and selection/rollback
admission with synthetic trusted actors. They cover source-role reuse, controller
aliases, signing-key/credential aliases, independent evaluators and expired
historical source evidence. They do not establish independent real operators,
learning quality, production rollout, useful-work payment or consensus security.

## Reproduction scope

The final local run used Rust 1.96.0 and the repository's original `just test`
entry point with a six-crate source projection: intelligence-eval, learning-ledger,
memory-retrieval, cognitive-types, intuition and types. Original source files were
checked against the exact main Git blobs before edits. The original getrandom
0.2.17 path patch was restored byte-for-byte for the final runs. All remaining
resolved package name/version/source/checksum tuples match the original lockfile.

The local harness excludes unrelated workspace members and only removes nextest
package filters for absent packages; applicable retries, timeouts and test logic
are retained. The preliminary failing run used registry getrandom 0.2.17 before
the original path patch was restored. The new fixtures use fixed signing keys;
the final full-crate run used the repository's exact patched dependency.

This is not a full-workspace, Bazel, multi-platform or hosted CI result. Original
branch protections and required checks remain the merge authority. Test logs,
source identities, harness configuration and lint-preservation records are in
`evidence.json.gz.b64`; the adjacent manifest binds the archive and source edits.
No local harness configuration is proposed as a repository change.
