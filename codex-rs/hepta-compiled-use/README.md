# Proposal-only compiled computer-use Cell

`codex-hepta-compiled-use` is an experiment scaffold for the local hot path
described in Experiment 6. It defines a 256-byte, digest-bound ABI for five
typed actions:

* read the accessibility tree;
* click an element identified by a digest from an accessibility-tree read;
* type bounded UTF-8 text;
* scroll; and
* capture a bounded region.

`ActionVerifierV1` checks the generation, capability grant digest and action
mask before `SharedMemoryQueueV1` accepts a frame. The queue is bounded and
sequence-fenced. The current backing is process-owned `VecDeque` storage with
the same fixed-frame contract; an OS shared-memory adapter can be added later
behind the ABI without putting unsafe code or pointers in this crate.

`propose_compiled_use_v1` packages a verified, consecutively numbered action
list into a deny-all `CompiledUseProposalV1`; `verify_compiled_use_proposal_v1`
rebuilds its digest before it can be handed to an independent sandbox owner.

There is no machine-code field, executable-memory writer, dynamic loader or
OS effect. `DenyByDefaultSandboxV1` always rejects submission. A real product
caller must first obtain `VerifiedActionV1` from the verifier, then supply an
independently reviewed sandbox implementation of `SandboxActionPortV1`, bind
it to the existing authority/capability plane and retain rollback/audit
evidence.

## Source responsibility decision — 2026-12-27

This audit assigns the source to `runtime.codex`, owned by `codex-integration`
with `agent-runtime` as deputy. It is a typed action adapter and proposal
carrier intended for the sole Codex tool execution spine. This is a new
responsibility assignment; earlier snapshots had no declared package owner.
See the [runtime.codex guide](../../docs/modules/runtime.codex/TECHNICAL.md).

The proposal-only contract remains unchanged. An independently reviewed
sandbox and product caller are still absent. Proposals remain `DENY_ALL` and
the default sandbox remains `NotConfigured`. Source ownership grants no
external-effect authority and establishes no production readiness.

Run the safe smoke runner with:

```text
cargo run -p codex-hepta-compiled-use --example compiled_use_runner
```
