# Terminal receipt replay composed with Circuit recovery and clock guards

This stage composes the exact terminal-replay change already present at main
`5cc8d01c1dd5f5db0b0672222de42b30f725a972` with the previously recovered Circuit
computation-admission, reconciliation and clock-guard sources. The assembled
source is `84b22af0a8c00ea1e8f85a9c337a02cb07eb3a70`, based on recovered runtime
checkpoint `768ab40a8d7df4b41b54ac8a8c17731006d51171`.

## Behavior

An exact already-completed activation can return its durable completion after
acknowledgement loss, including a terminal run. It still requires the matching
live fence and Fleet lease. A changed completion conflicts; a stale fence or
expired lease is refused. A terminal run cannot accept a fresh completion.
The existing checks against regressing durable clocks remain on new state
transitions. Readback does not create an activation or advance the run again.

The main test exercises all four exit roles, a real SQLite close/reopen, exact
readback, conflicting completion, stale/expired fences and absence of fresh
state mutation. It runs alongside the recovered computation, clock and
reconciliation controls.

## Exact native qualification

One native job, `1a2375f0bbd-e37d-83d`, completed successfully with exit zero and
an authoritative durable terminal acknowledgement. The runner used a new
worktree at `976a066054d7ced46319d8a3d60373b250a46859`, overlaid the nine Automation
files in `input-manifest.json`, and used two Cargo build jobs and two test threads.

| Phase | Observed result | Wall time |
| --- | --- | ---: |
| Pretest formatting | exit 0 | 0.885 s |
| Entire `codex-hepta-automation` package | 132 passed, 0 skipped | 427.972 s including compilation |
| Nextest execution within that command | 132 tests, no flaky summary | 132.413 s |
| Scoped final `just fix` | exit 0 | 182.087 s |
| Final formatting | exit 0 | 0.808 s |

All 10,483 materialized source inventory entries remained unchanged during
testing and through the final fix/format. No tests were run after those final
steps. Every one of the nine selected source files also matches this worktree's
bytes exactly. The source inventory is not a statement of semantic audit
coverage; it excludes non-materialized sparse paths and qualification files.

This run qualifies **the Automation overlay**. The inherited Agentd source is
covered only by its earlier, separately scoped evidence. It does not requalify
the complete CLI, Core, an external encoder backend, or the complete workspace.

## Evidence and reconstruction

`receipt.json` and all fourteen phase logs are retained byte-for-byte.
`source-manifest.json.gz` is a lossless encoding of the original full inventory.
The original `source-manifest.json` and `final-source-manifest.json` were
byte-identical, so both reconstruct from this one compressed object. The
original full native archive also remains on the actual execution host:

- Path: `/home/qian-qi/circuit-terminal-integration-qualified-17dd.tar.gz`
- Bytes: `1174275`
- SHA256: `e998811c4b978aa27e89a54df4e1f9c8660d4ad5a0157f4a26bde05a7f0ed7c5`
- Full inventory SHA256: `6f00f18d15e075293f2aae1c41302bc9062f3e7f44001a90e893e57cc9cc61b5`

The archive was retrieved with version-pinned reads. Every chunk hash, total
length and complete archive hash was checked before unpacking. A transient
local execution transport disconnect interrupted retrieval; resumption reused
already verified immutable chunks, without submitting a new native job.

Run `python3 qualification/circuit_terminal_composition_17dd/verify_evidence.py`
from this repository to check the selected source bytes, complete log hashes,
inventory reconstruction and original package result. This is a read-only
evidence check, not another test execution.

## Unresolved operations remain distinct

The older Agentd follow-up job `1a23720c851-e37d-487` remains UNKNOWN. It was not
redispatched, cancelled by inference or replaced by a fabricated success. Its
proposed fixture-wait adjustment is absent from this source. The current job
tested a separately materialized Automation composition containing the real
main change; it is not a retry of that unknown Agentd request. The old Agentd
final-fix/fmt gate is not closed by this Automation-only qualification.

This stage grants no source authentication, model adoption, useful-work reward,
global exactly-once property, backend quiescence or production activation.
