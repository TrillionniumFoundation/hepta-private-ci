# Original Prepared Plan digest oracle

Authority is commit 0da1f70e8f3e00b2dcd152c6ebb2c492c9e2f869, tree
cf59c02c3ac289985625e60c7964acf247a2562a. The fixture freezes 58 complete files,
including the complete original planner, all 50 original types source files,
the real original commit, manifests and lock. Six original helper spans and
three original struct spans are checked against the complete planner.

A thin descendant appended after that complete planner materializes all 15
fields of the actual PreparedPlanInputV1, calls original digest_prepared_plan,
and exposes original push_len separately. It does not copy business decisions
or canonical preimage assembly. The driver uses real StableId, Generation,
AuthorityPosture, Digest32, FixedQ32, PlanCandidateV1 and PlannerAxisValueV1.
The full object must remain equal before and after the original call.

This is a white-box private-helper test, not public prepare_plan business
admission. Ignored feasible_candidates, prepared_digest and authority are
still complete actual fields. Authority remains the sealed DENY_ALL; no
impossible granting posture is manufactured. Ignored candidates use legal
IDs, digests and positive fixed-point costs. Generation uses its real
constructor: 1..=u64::MAX. Generation zero is not executed as an original
valid object. Expiry is 0..=u64::MAX. StableId is the original 1..=128 byte
ASCII grammar, including uppercase and lowercase letters, digits, . _ - :.

## Independent complete-object input wire

Each record is length LE64 plus those bytes. A prepared record contains:

1. Plan ID: length LE64 and bytes.
2. Objective digest: 32 bytes.
3. Generation LE64.
4. Seven 32-byte digests: configuration, revocation frontier, snapshot,
   evaluation policy, resource profile, source candidate set, candidate set.
5. Rejected-ID count LE64, then each length LE64 and ID bytes.
6. Expiry LE64.
7. Ignored prepared digest: 32 bytes.
8. Original authority wire: one byte zero.
9. Feasible-candidate count LE64, followed by complete candidates.

Each candidate contains candidate ID, operation ID, plan digest, required-owner
ID vector, final-payload digest vector, and resource-cost vector. Every ID
uses length LE64; vectors use count LE64. A cost is an axis ID followed by
signed LE64 FixedQ32 raw. The parser checks record extent only, not business
list caps. This is independent transport, not a native frame or canonical
preimage. Original order and duplicates are retained.

The separate length-prefix mode reads one LE64 usize64 per record and calls
original push_len. Its 15 boundary scalars include values above u32::MAX.
They test the saturating scalar encoding, not execution of huge vectors.

## Corpus and execution

Python generates inputs only: all StableId characters and widths, every
canonical digest field, full-width nonzero generations and expiries, field
combinations, permutations, duplicates, empty lists, count boundaries,
ignored complete fields and 512 deterministic complete objects. Real lists
of 7940, 7941, 7942 and 16384 rejected IDs straddle and exceed one MiB.
The authoring receipt records actual case/ID counts and bytes; it does not
claim those inputs were executed. Python computes no expected digest.

Call run_originals(work, rustc, report, repo=actual_git_repo,
fixture_repo=draft_source) from
hia/tests/control_prepared_plan_digest_originals.py.
It returns actual input and checked original Rust digest-output paths.
The work directory must be new and outside the actual repository.
Both checked and optimized profiles compile the original complete types
and planner. Original limits remain 300 seconds per compile and 60 seconds
per execution, with zero skips and zero retries.

HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY is mandatory. The fixed producing-lock,
680 source entries, 11 artifacts, original commands and actual compiler
custody are retained; original 0da full-lock identity and its ten complete
package rows are independently bound. Failure never falls back to Cargo.
Complete inputs and compiler snapshots are rechecked in finally, including
failed runs. No Rust/native execution, owner migration or whole-product
qualification is claimed by this authoring-only draft.
