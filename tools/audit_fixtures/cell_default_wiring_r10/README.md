# R10 — pinned default Cell learning wiring audit

This bundle records open production wiring gaps. It does not implement a host,
create a signer, change Rust code, or certify a deployed learning loop.

## Reproduce

Use Python 3.10 or later and the exact `codex-rs` directory from commit
`b6c03f26c4b7b33db5013e34e5720ee6d0b16110`. Its Git subtree is
`1141229ec2b967bd37577889753cd2983f1e4e7a`, identical to the Rust subtree of
the R9 published baseline `29e5193dbdb2fa12dc800000bce40ca8ccf8852b`.

```sh
python3 tools/audit_default_cell_learning_wiring.py \
  --source-root /absolute/path/to/codex-rs \
  --output /absolute/path/to/new-r10-report.json
```

Exit **1** means the fixed source and reviewed evidence match and the documented
blockers remain **open**. Exit **2** means input, inventory, or evidence differs
and the audit is **unverified**. Neither exit value is a passing implementation
gate. The output file must not already exist.

The compressed manifest covers all 6,680 tracked Rust files and 220 Cargo.toml
files in the complete, non-truncated Git tree. The verifier reads every file and
checks its exact Git blob before using the evidence. The frozen source totals
93,499,260 bytes. The review includes all 147 written occurrences of the 14 named
owner/provider/Parameter/signing-payload symbols. Of those, 86 are beneath
explicit test module guards; the remaining 61 are definitions, reexports,
existing input contracts or verification consumers. The 25 checked module
snippets retain the test ancestry, including the nested Reader fixture chain.

## What the fixed source establishes

| Boundary | Current default route | Required integration |
| --- | --- | --- |
| Canonical input | Config starts with no invocation provider; four written implementations are test-only | A real host-owned provider using the original admitted objective and authoritative owner inputs |
| Cell lifecycle | `CellSequenceCanonicalOwnerV1::from_assigned` has one external call, in a test fixture; both `CellSequenceRunHostV1::install` calls are test-only | Retain the real Cell/Reader/control/source/clock/witness instances and authenticated operation mapping |
| NDU owner | `NduAuthenticatedOwnerV1::open` is called only by its test fixture; the default utility port evaluates supplied values | Share one original authenticated NDU owner and its actual selected plan across inference and learning |
| Parameter producer | Three request struct literals and nine direct state submissions are test-only; production producer forwards a request | Produce original Generator candidates, source-bound Observer coverage/admission and independent Evaluator evidence, with the original signed cutoff |
| Held queue | R9 provides a real dequeue path only when explicitly configured; default CLI does not configure its original owners | Attach the same live instances at an actual startup callsite without a reverse production dependency |

The existing `hepta-infer-worker` binary creates an `AppServerModelDriver`,
`UnixFinalUseAuthorizer` and `DurableInferenceControl`, then calls `run` or
`run_intelligence`. Its optional native terminal-learning interfaces return
terminal-outcome signatures. They do not produce or authorize a parameter
Generator/Observer/Evaluator request.

The descriptor plasticity bootstrap reopens an in-memory NDU projection journal,
uses descriptor modulator values, and recovers a separate SparseJournal. These
objects cannot be renamed into the original live Cell/NDU owners required by
the held learning path. The canonical `evaluate_utility` port currently calls
`evaluate_candidates_with_policy` using supplied values.

Worker-host already has a normal dependency on Agentd. Agentd depends on
worker-host only for tests. Host composition must preserve that direction;
adding a normal Agentd-to-worker edge would introduce a cycle.

## Relationship to R9 and the next vertical

R9 source review covers the existing Parameter queue after dequeue, original
Cell then NDU lock order, independent learning evidence and signed deadline,
read-only original feature recovery, final cancellation/currentness checks,
and the original proposal/anchor writer. Its independently signed success case
is **no-change**. Root source review does not replace the combined Rust build
and required tests.

The next meaningful vertical is an original nonzero candidate generated from
the actual Cell eligibility and selected NDU values, accepted by the unchanged
Product signature/coverage/evaluation checks, adopted through the original
typed artifact owner, then consumed on a cold next use. Fixture signers remain
test-only. The separate Q40/37,212-parameter artifact ABI work must not be
reported as already connected to the current Q24 Reader, or as an NDU gradient.

## Limits

This tool replays reviewed lexical source evidence; it is not a Rust compiler,
macro expansion engine, formal call-graph proof, runtime inspection, or proof
about external consumers. A source change requires a fresh review. It also
does not change the original file-lock/single-writer assumptions, independent
witness checkpoint scope, revocation snapshot semantics, or uncertain-commit
recovery contract.

The ROG source snapshot is independent of the controlled builder tree. Eleven
files that differed in that tree were fetched at the fixed Git commit, checked
against their original blob identities, and placed only in the audit snapshot.
No original builder source, Git ref, production owner or signing authority was
changed by this audit.
