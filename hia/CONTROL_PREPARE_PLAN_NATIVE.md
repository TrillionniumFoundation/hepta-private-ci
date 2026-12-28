# Control preparation native boundary

The hia-native feature routes the real control-plane preparation caller through
control_prepare_plan. Agentd forwards this feature to control-plane. Public
ingress and snapshot authentication keep their original checks and order.

The HIA kernel owns four fixed-frame operations: preparation prefix and candidate
ordering; complete candidate domain validation and owner/payload/cost ordering;
reservation ordering, validation and availability; and complete candidate
resource feasibility with the required feasible abstain. Original limits remain
128 candidates, 32 owners/resource axes, 64 payloads per candidate, 128-byte IDs,
all i64 fixed values and usize64 count fields. The largest source is 612928 bytes,
the largest reply is 647808 bytes and workspace is 4096 bytes; each remains below
the existing 1 MiB borrowed-buffer cap.

Typed Rust checks complete echoed inputs, exact reply layout, canonical bijective
permutations, original first-error constraints, availability equations and every
resource-classification witness before moving original objects. A corrupt reply
fails at the native boundary. There is no host algorithm fallback. Original
snapshot authentication, digests, authority DENY_ALL, NDU and grant boundaries
remain in Rust, as does the unchanged default reference implementation.

The original authority is bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4. The fixture
manifest binds 19 complete original files, the original commit and five exact
statement/function slices. Full original objects and public ingress results are
compared with the current typed caller. Count-only projections of original
prefix statements cover nonallocatable usize64 scalar values separately; they
are not described as whole-vector executions.

The raw ABI gate compiles two original Rust profiles, invokes both real native
symbols, preserves complete input/output evidence and exercises fixed-buffer,
malformed-frame and concurrency boundaries. The actual owner default/native
suites and reply-corruption tests are separate requirements. Tests, immutable
source identity, execution host and native producer receipts must refer to the
specific candidate being tested. No historical qualification, whole-owner
migration, production activation or release is asserted by this source change.
