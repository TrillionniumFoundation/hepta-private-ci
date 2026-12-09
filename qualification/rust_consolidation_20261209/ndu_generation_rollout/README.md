# NDU generation rollout source recovery and native qualification

## Exact source

Executed source: `78f8c7e74c6b86c728c94bc7bb9516d30d76f7a1`.
Tree: `f0a5b7ad46693910bf9ed2b94603a52ae9917713`.
Parent: `930da498e7a6d3c74b515041dcc2e3e26dda0a30`.
Donor: `ca77c88d01b5dc800bdba7cfdc673c7d8d89101a`.

Four donor files are preserved byte for byte: the bounded adapter, its
eight semantic tests, the stdin/stdout CLI, and its scope documentation.
The current NDU library receives only one module declaration and five public
exports. Existing feedback, group, hardening, policy, projection, and shadow
APIs remain present. No dependencies, manifests, effect ports, or HIA paths
are changed. The five-file source tree was independently matched between
the desktop Git index and GitHub object creation before tests ran.

The adapter accepts at most 1 MiB of ASCII LF-delimited input, at most
128 candidates, independent frozen objective/source/model pins, and a scope
digest on every row. It keeps modeled work and observed wall time as separate
hard-ceiling axes. It requires an exact zero-effect abstain and delegates to
the existing policy evaluator. Its receipt is always `DENY_ALL`.
The transport does not authenticate observations or execute a model.

`SOURCE_CANDIDATE.json` includes original donor and final Git blob identities,
sizes, SHA256, parent preimages, and the preparation commands.
The original fixed-path Git history and full source patch are included.
These records restore a coherent independent module; they do not mark
the entire ca77 rollup as merged or semantically covered, and do not authorize
retirement of that branch or any HIA reference.

## Actual execution

The isolated worktree was clean at the exact source commit above before
and after qualification. Rust 1.96.0 and the exact tool versions are recorded.

- `just fix -p codex-hepta-ndu`: exit 0, 38.150 seconds.
- Scoped `just fmt` and `just fmt --check`: exit 0.
- `just test -p codex-hepta-ndu`: exit 0, 33.693 seconds total.
  Nextest reports **159 tests run, 159 passed, 0 skipped**, including all
  eight new generation-rollout tests. The recorded test phase is 1.712 seconds.
- `cargo build --locked -p codex-hepta-ndu --bin ndu-generation-rollout`:
  exit 0, 2.406 seconds.
- **19 real CLI process cases passed.** They cover successful policy-bound
  output, exact replay, digest changes after changed measured time,
  missing modalities, hard violations, independent modeled/wall/risk ceilings,
  scope transplants, absent or effect-bearing abstain, unmeasured active work,
  duplicate support, noncanonical numbers, extra rows, CRLF, non-ASCII input,
  oversized input, and independently supplied pin mismatch.

Every successful CLI receipt was parsed as JSON and checked for the correct
input digest, native evaluator use, `DENY_ALL` authority, no production
authority, and no observation-attestation claim. Every failing input had
an observed nonzero exit. Raw stdin, stdout, stderr, command arguments,
per-case receipts, and binary identity are retained.

Tested binary SHA256:
`3bcc74e3e0a6a48089223e17cf3412dde9a7dc8d77a726351aa9cf6a93edb39b`.

The durable execution job was
`1a25b20d245-e37d-2341f`, with authoritative succeeded/exit 0,
complete durable output, and no timeout or cancellation.

The complete original compiler warnings are retained. In particular, the
run includes existing vendored curve25519 unused-unsafe warnings, an unused
imbl patch warning, and narrow nextest metadata warnings; they are not hidden.
The recorded test count and final process status are the actual gates.
No model-training, scientific campaign, production-dispatch, or broader
ca77 integration claim follows from these offline checks.

## Verify without executing tests

`MANIFEST.json` binds every raw member, payload chunk, readable receipt,
and supporting file. The payload also preserves the source-stage and
native qualification drivers. Executable contents and the shared Cargo
cache are not archived; the actual tested binary hash is retained.

```sh
python3 qualification/rust_consolidation_20261209/ndu_generation_rollout/verify_evidence.py
```

Verification reads and hashes the archive without extracting or executing
its members. All physical files obey the unchanged 512000-byte blob policy.
