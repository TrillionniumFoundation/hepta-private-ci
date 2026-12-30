# Context compiler integration contracts

## Preserved source ancestry

The integration retains all six original tips as merge parents or ancestors:
9aec5fbb21a1aa63d9d05d5ab2c9cd57174ca1e4,
e0dcf650983f73bd208dc8940e958d308d47c276,
b4d44b0a9520298b4f2f039ea12d116cf96f277b,
fc894efc620c55ba1c668f34048af21c8a2fc4c6,
61fbe9f3c4183ebb65a9f5f4cd5a0cc705a27e44, and
d7226218dedeed0a5aff35dd493ae3ae594a5ab1.
The reviewed main base is recorded in MODULE_MANIFEST.json. Intermediate merge
commits retain ancestry; their existence is not a qualification receipt.

## Proof and API conflicts

The provider-request API already exported at the crate root remains intact.
The canonical full-request family is explicitly exported through provider_bound.
The signed-source developer-payload codec is explicitly exported through
qualified_codec. Similarly named structures in these families retain their
different digest domains, coverage encodings, tokenizer interfaces and limits.
No alias substitutes one contract for another.

New provider-bound consumers import that family explicitly. Qualified registry
compilation imports the qualified codec explicitly. The V3 product entry is an
actual compiled module with public exports. Its validation projects the verified
registry authority data into the compiler snapshot domain instead of comparing
hashes from different domains, and unsupported roles remain rejected.

The adapter keeps its existing payload/lease equality, deadline, thread, and
digest-encoding checks. The old byte-observation entry and its deadline/digest
regressions remain available. The new explicit runtime types add exports without
replacing those functions or weakening their validation.

## Request bytes and durable recovery

Provider-bound durable schema 2 stores request identity, digest and length,
generation, dispatch claim, and terminal state. Exact raw provider bytes stay
in controlled memory and are cleared at claim. Reopening an unclaimed stage
requires the caller to provide and revalidate the same request identity and
bytes before dispatch; reopening does not fabricate a runnable request.
A claimed unresolved attempt requires reconciliation and cannot be rehydrated
as a fresh dispatch. Terminal idempotency and generation fencing remain intact.

Schema 1 migration verifies the stored byte length and digest, discards raw
material, and atomically rewrites schema 2 before opening completes. Normal
persist/reopen tests cover absence of raw request bytes in the state file,
valid rehydration, prior claim handling, and migration. Request-builder errors
and new payload-bearing debug wrappers do not print raw request material.

## Explicit runtime mode and build coverage

PromptRuntimeHost::new retains the prior runtime constructor.
new_context_compiler_v2 selects the separate developer-payload lifecycle.
Preparation, final-use, dispatch-claim, and terminal callbacks are connected;
the host must still supply qualified authority, tokenizer and durable owners.
This mode does not itself attest the complete encoded provider request or
activate a new default serving path.

The new developer-policy slot requires a final-use guard and has its own
bounds and authority domain. Existing reference-source bounds and digest
regressions remain unchanged. Cargo and Bazel use the same src/lib.rs entry.
The prior extension implementation remains byte-preserved in the private
legacy.rs module, with its original test module still compiled.

## Active quality checks

Five obsolete once-only staging workflows and their matching source-patching
scripts are removed from active entrypoints. Their original bytes remain in
the merge-parent history. They had repository write permissions and could
commit or push newly generated source; none was executed during integration.

The read-only qualification and source-truth workflows remain active on
relevant pull requests, main pushes, and explicit dispatch. Checkout does not
persist credentials. Tool versions follow the repository's pinned Rust,
Just and Nextest versions.

Qualification runs the selected native library suites and Core provider-policy
tests, retains the original strict compiler Clippy gate, checks the additional
composition crates with workspace lints, verifies dependency policy and
advisories, checks Bazel lock consistency and affected Bazel targets, and runs
source/documentation checks. All command failures block the final receipt,
including an advisory failure carrying historical optional metadata. Empty
command sets, wrong commits and dirty worktrees cannot pass.

The generated truth set binds the reviewed base tree, current source blobs,
eight native operations and actual product callers. Source-only documents
continue to mark product closure partial and do not claim a qualified concrete
production tokenizer or sole-path provider terminal accounting. After any
combination with another source or dependency candidate, regenerate the truth
set and obtain qualification for the resulting commit.

## Canonical inventory compatibility

The repository-wide IMPLEMENTATION_MAP.json retains its canonical module/lane,
root, operation, source-observation and claim-boundary schema. The incoming
component generator no longer overwrites that inventory with a different shape.
Its proof namespaces and detailed partial-composition state live in CONTRACT_MAP.json,
which the dedicated truth verifier and qualification receipt both bind.

The canonical inventory is refreshed against the fixed combined source commit
through the repository's existing source-observation checks. Refreshing a source
map does not mint executable qualification or transfer an old result to changed code.
