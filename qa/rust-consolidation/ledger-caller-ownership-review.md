# Ownership of the two additional ledger caller-set failures

The complete immutable diagnostic found additional callers in
`learning_original_ledger_dataset_freeze` and
`learning_original_ledger_dataset_records`. This review follows their actual
module roots and owner calls. All seven source blobs are unchanged between the
diagnosed `0a5496dfed0ce22b8c77bbb53c614002dfc4e9db` snapshot and this review's
candidate. Exact identities are in `ledger-caller-ownership-validation.json`.
No CALLERS row, independent inventory, feature, or source-ignore rule is changed.

## Registered Bellman authoritative namespace

The actual route is:

`hepta-bellman-operator/src/lib.rs` public `authoritative` module ->
`authoritative/mod.rs` private `#[path = "lib.rs"] legacy` module ->
`authoritative/lib.rs` child modules `dataset_bound`, `owner_terminal`, and
`terminal_v3`. These modules are compiled source, rather than rescue copies.
The outer namespace exposes an explicit default surface and keeps the raw
unverified-input compatibility surface under its existing non-default feature.

| Exact caller under `codex-rs/hepta-bellman-operator/src/authoritative/` | Actual owner-bound operation and guards |
| --- | --- |
| `dataset_bound.rs` | `OwnerAdmission::revalidate` invokes `freeze_dataset` on the retained borrowed `LedgerWriter`, compares the complete derived receipt with the original receipt, and calls `read_dataset_records` on that same owner. It derives the freeze preimage from the current owner snapshot, verifies evaluator and observer evidence through the owner's current verifier, and requires independent signing roles. The V3 input retains the original owner borrow and private evidence; fitting repeats admission. |
| `terminal_v3.rs` | `verify_freeze` checks current trust, derives a fresh owner freeze from the exact original freeze plan and evidence, requires whole-receipt equality, then revalidates the dataset snapshot. Preparation calls this before deriving terminal targets. The verified terminal path repeats the current owner projection and independent evaluator/observer checks before fitting. |
| `owner_terminal.rs` | `freeze_terminal_cell_from_owner_v1` checks the owner trust and supported profile/row bounds before reading actual dataset records. It uses the receipt's frozen record set and rejects reservation-aware records unsupported by this profile. Fitting checks current trust, clock progression and dataset membership again; correction or withdrawal cannot silently reuse a stale frozen set. |

The registration and these local gates justify reviewing exact path additions
for this namespace. They do not justify a directory-wide wildcard or changing
the raw compatibility feature into a default authority surface. Any final
CALLERS update remains tied to the actual native candidate and its original
owner tests.

## Retained shared-ridge source tree

`hepta-agentd/src/shared_ridge_source.rs`,
`shared_ridge_descendant_sources.rs`, and `shared_ridge_g4_sources.rs` are not
rooted by the current Agentd library or binary targets. A read-only search of
the complete immutable native checkout found internal child links and rescue
test links, but no crate-root registration. Internal links are not product
integration: continuation -> fixed-anchor state -> descendant sources -> g4
sources remains part of the retained tree.

Their local calls use the actual borrowed `LedgerWriter::read_dataset_records`,
then `verify_decision_replay_bindings_v1` with original current Memory Replay,
the exact consumer, dataset, records, original relations, current ledger
verifier and use time. The first-hop source repeats that verification before
reuse. Descendant and g4 paths additionally bind the current parent/ancestor
and target Replay source before compiling rows. This is genuine source logic,
not a reason to classify the files as tests.

The missing ownership chain is the already-recorded ridge composition:
`AgentdSharedReplayHostV1` -> retained shared-ridge fitting/source tree ->
`CellHeadRidgeLearnerV1` -> versioned ridge artifact owner -> original current
publication/readback. The neuron ridge-update wrapper and intelligence artifact
tree are also unregistered. Their candidates remain advisory/DENY_ALL; selected
use and FinalUse are separate current protocols. A native actor must preserve
fresh time around I/O and short original-ledger callbacks. Merely registering
these three caller files cannot establish that full contract.

## Retained learning-ledger review host

`hepta-learning-ledger/src/review_host/mod.rs` has no current library module,
binary source, or Cargo binary target. The complete native checkout has no
registration reference to this module. It is a retained native calibration /
review tool, not an additional current production ledger owner.

The `freeze_dataset` call is in an explicit refusal check. The tool expects
unqualified locally generated outcomes to prevent a freeze; if the freeze
preimage unexpectedly succeeds, it invokes the original owner operation and
returns an error instead of treating that result as qualification. Its receipt
records that all local signing roles share the machine-root controller, do not
constitute independent roles, and do not grant production activation or any
authority. It preserves the predecessor descriptor rather than replacing it
with the local comparison result.

This tool must retain that refusal behavior if its original executable is
restored deliberately. It must not be test-fenced to erase the scanner result or
registered as a generic product writer. The remaining work is to recover and
review the original tool entry/launcher, exact input and owner custody, and
native rejection tests, preserving its explicit unqualified receipt semantics.

## Remaining work and validation limits

The Bellman calls have a real compiled namespace and explicit original-owner
checks. The other four unique files belong to missing integration chains and
remain open functional obligations. None was deleted, copied into a rescue
directory, marked as a test, or blanket-whitelisted. This source audit supplements
the complete 93-boundary result; it is not a new native test or normal CI proof
receipt.
