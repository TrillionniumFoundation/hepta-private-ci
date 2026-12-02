# Tool terminal material: owner-bound memory observation

## Status and source identity

This is a bounded observation stage, not a qualified trajectory-training path.
The final focused qualification falsifies the old wrapper, passes five atomic
Governance controls and the actual Core callback control, and passes final
formatting. **Required scoped Clippy remains OPEN after two bounded timeouts.**
The earlier three-test result below is retained as its own source snapshot;
see [the later native record](../tool_terminal_atomic_17dd/README.md) for all
red/green/final source identities, raw logs, actual costs and failed jobs.
Earlier Agentd/Neuron results do not cover this callback or observation profile.

The exact base is `5cc8d01c1dd5f5db0b0672222de42b30f725a972`.
The workspace reset during this stage. We re-cloned that exact base and restored
the source from complete tool output; the restored commits are new identities:

- A1: `7ae46aef195c63f7908ded29497cc8f8d295ee49`, borrowed actual terminal
  material in Extension API/Core, with a real dispatch control.
- A2: `3f55ad716a68bebba80b23f639cb45a909a8dc04`, explicit governance memory
  profile, bounded commitments and owner/replay controls.
- The following formatting commit incorporates the exact 14 files in
  `pretest_format_manifest.json`; this manifest records formatted byte hashes.

The restored A2 also bounds retained metadata serialization to 16 KiB. This is
an explicit source improvement, not a claim that the lost draft was byte-identical.

The native Governance snapshot is `976a066054d7ced46319d8a3d60373b250a46859`
plus the exact overlay from `afc430932d5ac3efd92c418d699f6c510e095233`.
Every existing overlaid file has the same before-image Git blob on 976 and 5cc;
new files are absent on both. The complete selected source inventory is in the
retained archive. This is not a claim that the entire 5cc tree was tested.
Post-test hashing found no input drift. Commit
`44c405cf5aac6103b4c37f5b73c22bc41d383feb` adds only that earlier evidence.
The following Rust changes were outside that earlier three-test qualification;
the later native record now covers them:

- `23793a0c3336e24e24b6b3e944fa0a01d5e3a7b1` adds a counterexample control
  for a durable receipt with a retained original in-process claim. It is
  executed against the old wrapper and fails at the expected mispairing assertion.
- `7d6ab95ccf1dad3a06d29da757b4e48e8a0d7762` requires the original terminal
  owner to return a confirmed new insertion witness and adds a concurrent
  writer control. All five selected Governance controls and the actual Core
  callback control pass on the exact later green source. Clippy remains OPEN.

These are local source identities. A GitHub connector cannot set original
author/committer timestamps, so its publication commits have new identities.
Each published stage must retain the exact original tree; the publication
record preserves original raw commit objects and maps local to published
identities. A local SHA listed here is not claimed to be remotely fetchable.
See `publication_record.json` for that exact source-stage mapping, per-file
commitments, and original raw commit bodies.

Native job `1a2374ff24d-e37d-730` exited 0. Nextest run
`8e6eb29d-f148-48fb-b052-21d81323d3ca` ran 3 tests: 3 passed, 23 filtered,
in 1.262 seconds. Actual compilation took 10m19s and total command wall time
was 621.9717 seconds; this was not a zero-cost warm-cache run. Original output
is in `governance_focused.log` and timing/source commitments are in
`governance_focused_receipt.json`.

Source, complete input inventory, original log and receipt are retained as
`hepta-terminal-observation-governance-17dd-v1.tar.gz`, 907177 bytes,
SHA256 `06edfb71049368089543b2f4c6fe7113ff098e704fa5647bec20db3001784e48`.
The independent Mac copy was verified to have that exact complete SHA256.

Mac pre-test formatting used pinned Rust 1.96.0, rustfmt
`1.9.0-stable (ac68faa20c 2026-05-25)`, with
`--edition 2024 --config imports_granularity=Item,skip_children=true`.
Job `1a2374a2ab3-e37d-6dd` completed with exit 0. Stable rustfmt emitted the
repository's expected `imports_granularity` warning. This checks parsing and
formatting, not type checking or execution. The initial formatting job
`1a237493faa-e37d-6cd` failed with exit 1 because the assumed Cargo shim path did
not exist; the pinned toolchain path was then discovered and used.

## The evidence ambiguity this stage addresses

Production governance defaults to Shadow. Reusing the same thread/turn/call ID
can run a tool again while the evidence store correctly retains its original
V1 receipt. A stateful tool can produce different real outputs for those two
attempts. V1 receipts and public `ItemCompleted` events omit the host attempt ID.
Joining them by call ID, status, parameters or arrival order can therefore pair
the first receipt with the second output. It is not a receipt overwrite bug.

Core already holds the actual `ToolOutput` and its `PostToolUsePayload` at the
policy terminal boundary. A1 borrows the existing `tool_response` projection;
it does not reconstruct the result from an AppServer event and does not invoke
`to_response_item` a second time. The material is before PostToolUse feedback,
so it is not a commitment to any later hook-modified model-visible result.

## API and original behavior

`ToolPolicyContributor::on_terminal_with_material(input, material)` defaults
to the original `on_terminal(input)`, including its error behavior. All
existing terminal input fields and V1 receipt definitions remain unchanged.
Non-normal terminal paths use `NoMaterial`.

`ToolTerminalMaterial` is borrowed and has no Debug implementation:

| Variant | Meaning |
| --- | --- |
| `HandlerResponse(&Value)` | Actual host-prepared projection from a normal returned output, including an output that reports failure |
| `Unsupported` | A normal output exists but has no supported typed projection |
| `NoMaterial` | No normal returned output exists at this terminal boundary |

Existing governance installers retain their old behavior. Only explicit host
composition through `install_with_terminal_observations_v1` enables A2. The
returned handle can only read `latest()` or `for_attempt(actual_attempt_id)`;
it has no public constructor, setter or deserializer.

An observation contains the actual attempt ID, structured ToolName, original
StoredReceipt, finite projection status, and a domain-separated digest. Fields
are private and exposed through read-only getters. Authority is always
`DenyAll`. The callback first checks the actual in-process original attempt
claim, then calls the original terminal owner through a private helper. Only
that helper's confirmed `AppendDisposition::Inserted` can produce a new
observation. Replay, `AlreadyPresent`, or an uncertain/failed write yields no
insertion witness. The wrapper reads back the receipt and requires complete
equality with the newly inserted receipt, in addition to identity, source,
acceptance and outcome checks. A pre-read absence check would leave a race;
an existing receipt discovered after an uncertain commit cannot certify new
output provenance. Core's original dispatch-attempt phase remains the callback
owner. The original public terminal method discards the optional private
witness and retains its original return/error and claim-release semantics.

## Bounds, ordering and privacy

The response projection is conservatively bounded before canonical cloning:
64 KiB encoded upper bound, at most 4096 Value nodes and depth at most 16.
Object keys are sorted recursively. The projection hash commits to
`hepta.tool-terminal.handler-response-json.v1\0` followed by compact JSON.
The recorded byte count excludes that domain prefix. The conservative escape
bound may reject a value whose compact encoding is below 64 KiB; rejection is
reported as `Oversize`, not silently truncated. Temporary serialization buffers
are dropped; the retained slot contains neither Value nor plaintext result bytes.
This version uses serde_json number encoding and sorted Rust string keys; it
does not claim RFC 8785/JCS compatibility with arbitrary external producers.

Identity fields are bounded to 256 bytes each; serialized observation metadata
is capped at 16 KiB. The handle retains one observation, with increasing original
receipt sequence. Newer original receipts may evict it. It is not a durable
history, lossless capture queue, external witness, or anti-rollback mechanism.
After process restart it has no historical output data. A Shadow retry that
does not own the original action publishes nothing, even if it executes and
produces a real different output. Consumers must read this typed owner result;
an old AppServer notification can at most wake a read, not supply output bytes
or establish ownership.

## Discriminating controls and qualification

1. Core's real synthetic executor runs twice with the same call ID and returns
   distinct ordinal projections while reporting `success=false`. The observer
   must see unique actual dispatch attempts and both real projections. A legacy
   callback must run exactly once for each dispatch. A thrown handler error
   yields `NoMaterial`; a normal unsupported result yields `Unsupported`.
2. The actual installed governance contributor, thread initialization and
   SQLite evidence owner admit/authorize a synthetic counter tool. First output
   has a fixed expected canonical hash and before/after payload commitments.
   Shadow replay executes a second real counter result but cannot publish an
   observation for its non-owning attempt or replace the original receipt.
3. Reordered retry completion cannot publish before the original owner. A later
   duplicate original callback cannot replace the first observed commitment.
4. Owned failed, unsupported and oversized terminals produce distinct finite
   statuses, while preserving original V1 terminal behavior.
5. With an original owner claim retained but its receipt already durable,
   material from a different real synthetic execution cannot acquire that old
   receipt. This is an explicit SQLite durable-prefix fault injection, not a
   claim to reproduce a physical lost acknowledgement.
6. Concurrent real SQLite terminal writers can return at most one confirmed
   insertion witness; the read-back receipt must equal it completely. A real
   writer conflict is an error, not a witness.

These use synthetic values only. The earlier three-test Governance result
covers controls 2-4 before the insertion fix. The later qualification executes
control 5 on the old wrapper and observes its named assertion failure, then
passes all five Governance controls on the fixed source and the one actual Core
terminal-material control. Final fmt passes; scoped Clippy is still OPEN after
two bounded timeouts. No workspace-wide pass or CLI rebuild is claimed. The
later record preserves exact source inventories and the three mechanical
post-green differences, rather than claiming byte-identical final source.

## A3 remains open: permission and useful supervision

This profile does not capture raw traces to disk, create an outbox, enroll a
source, grant replay/training, create a dataset, or issue a teacher label. The
existing external `AgentdFinalUseGrantProvider` signing/enrollment path has no
concrete product issuer in the audited source. Tool execution authorization is
not capture/persistence/training authorization. A future path must obtain the
real bound grant before persisting payload, then use the existing source and
final-use owners; a caller-supplied boolean or hash cannot replace that grant.

Action-only supervision still requires a frozen candidate catalog and target
recipe, pre-action state, deduplication by actual execution, and explicit
censoring of unsupported or ambiguous actions. `reported_success` is not task
value. This stage does not establish teacher quality, independent utility,
cross-user model improvement, or Proof of Useful Work.
