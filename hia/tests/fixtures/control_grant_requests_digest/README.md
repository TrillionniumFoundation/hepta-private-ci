# Original grant-request digest oracle

This is an authoring-stage oracle for the complete original private
planner::digest_grant_requests(plan_receipt_digest, requests) function.
It does not issue grants, invoke authority checks, or replace any owner test.
The production HIA module has a separate transport; this corpus intentionally
represents complete original Rust objects instead of that native wire frame.

## Frozen authority

The manifest binds the actual 0da1f70e8f3e00b2dcd152c6ebb2c492c9e2f869 commit,
its tree and 58 complete files, including the full original planner,
the full 50-file types source tree, all dependency declarations and the
complete original Cargo.lock. Five original helper spans and the complete
GrantRequestV1 declaration are additional byte checks, not substitutes for
the complete files. No original source is reformatted.

The materialized original planner is byte-identical, followed only by a
new descendant module declaration. That module calls the original private
digest function and the original push_len helper. Actual StableId and
Digest32 constructors come from the complete original types crate.
No Python or rewritten Rust routine constructs expected canonical digests.

## Object domain

The helper has no candidate/request-count, uniqueness, expiry, nonzero-digest,
or clock validation. Both IDs use the original 1..128-byte StableId grammar.
All six digest inputs permit every 32-byte value, including all zeros.
Expiry is the full u64 range. Empty lists, repetitions and original order
remain legal. Count encoding uses the original usize-to-u32 saturation.

## Input and output framing

Each record is length LEu64 followed by that many input bytes. A request
list contains the 32-byte plan-receipt digest, request count LEu64, and each
complete request in order: operation-ID length LEu64 and bytes, candidate-ID
length LEu64 and bytes, the five 32-byte digest fields in their original order,
and expiry LEu64. This is only input transport, not canonical hash framing.
The Rust driver constructs complete GrantRequestV1 objects and calls the
unaltered original function. Each output record contains its actual Digest32.

The separate length-prefix mode passes 15 representable usize64 values to
original push_len and emits its four actual bytes. Values beyond u32::MAX
are scalar observations; they do not claim execution of enormous lists.

## Execution API and limits

Import control_grant_requests_digest_originals.run_originals and call
run_originals(new_work, actual_rustc, report, repo=actual_source,
fixture_repo=this_draft_source). Omit the repository overrides only after
these files have been integrated into their actual repository.

The original shared bare-rustc command runner keeps 300-second compilations
and 60-second executions, no retries. Checked and optimized profiles each
compile the complete original types library and driver independently.
Both digest streams and both scalar streams must match byte for byte.
Only the actual original Rust output becomes the native comparison oracle.

HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY is mandatory. Original full-lock identity,
the ten original package rows, the retained 680 source entries, 11 artifacts,
two original producing commands and actual Rust toolchain checks remain
delegated to the existing reviewed admission. There is no Cargo fallback.

The corpus covers empty lists, all legal ID characters and lengths, independent
digest fields and byte positions, complete u64 expiries, order/duplicates,
count boundaries, deterministic mixed objects and real messages larger than
1 MiB. Its size metadata does not construct a preimage or an expected digest.

Source-only generation does not qualify the native module, production caller,
complete Fleet/Control/Agentd tests, or the whole product.
