# Intuition profile canonical encoding

This opt-in HIA slice owns the canonical byte construction in
canonical_policy_profile_digest_v1 and
canonical_profile_qualification_payload_v1. Both are reached by the existing
Intelligence authenticated Intuition V2/V3 paths and by the Intuition profile
decision path. This is a profile encoding migration, not a complete Intuition
owner migration.

## Original authority and input domain

The authority is real commit
e89169b3154d62a3798496eb8aa608229952c8a0, tree
e88aa092bf7bdcd1d806144efc1ea43152a84fea.
The full original files, exact function/type ranges and original Cargo.lock are
frozen under tests/fixtures/intuition_profile_encoding. Its manifest records
their bytes, SHA256 and actual Git blob identities. Original results are not
transferred to this implementation.

CanonicalPolicyProfileV1 and its scorer contract have public fields. The
existing validation therefore remains at the public entry: the eleven digest
zero checks keep their original order, followed by the nonzero-generation check,
then the sequence-window check. The qualification helper obtains the same
profile digest before encoding its nine subsequent digests, and retains the
original RuntimeCommitmentError::Profile wrapping. Existing authentication,
role separation and signature verification remain outside this slice.

Both ppm fields retain the full u32 range. Generation retains every nonzero u64;
window endpoints retain every u64, including equal endpoints and u64::MAX.
ProbabilityQ32 retains its inclusive 0..=2^32 domain and eight-byte canonical
representation. StableId retains its original 1..=128-byte ASCII grammar:
uppercase and lowercase letters, digits, dot, underscore, hyphen and colon.

## Native ownership and admission

The kernel owns both NUL-terminated domains, field order, identifier length
prefix, all big-endian scalar widths and risk-tag emission. Rust transports
typed fields in a fixed little-endian frame. It does not construct the canonical
preimage before calling HIA. Risk variants use transport tags 13001..13003;
the HIA branch maps these tags to the original canonical bytes 0, 1 and 2.

The two frames are 584 and 616 bytes. The latter transports the profile digest
computed by the existing standard SHA2 implementation over the admitted HIA
profile bytes. The kernel does not implement SHA2 or authenticate that digest.
The typed caller first obtains it through the public profile helper and compares
the returned qualification digest field with that same value.

Every reply includes the complete input echo. The typed adapter retains the
original input, checks that it was not changed, verifies the frame, and inversely
decodes every canonical field against the original typed values. It rejects
extra payload, altered echo and changed unused output sentinel bytes. An invalid
native result fails closed; there is no host encoder fallback.

The existing per-buffer one-MiB limit remains. The largest source is 616 bytes;
the largest reply is 1,225 bytes. HIA checks the full source before dry sizing,
then checks capacity before writing. Invalid and short responses leave output
unchanged. No existing valid profile is excluded by this fixed transport.

## Evidence gates

The new raw gate is tests/test_intuition_profile_encoding_abi.py. It first
admits the original source/lock bytes, builds the original standard SHA2
dependency closure through the existing two-command bounded offline builder,
and compiles the byte-exact original helpers in two Rust 1.96 profiles.
The recorder executes real SHA2 while capturing its input, which is also checked
with Python hashlib. The two original profiles must produce identical bound
inputs, results and error order.

Its fixed corpus contains 904 cases: 768 accepted profiles/payloads and 136
original semantic rejections. The HIA gate checks both actual exports, exact
original payload bytes, input immutability, unused tails/canaries, invalid-input
precedence over capacity, scalar/identifier/size bounds and concurrent calls.
The original source dependencies, toolchain and native artifacts are rechecked
at completion. Each existing bounded subprocess keeps the original 60-second
wall/CPU budget, process-count ceiling and no-retry rule.

New typed tests execute both public helpers against complete frozen original
functions with the real Digest32 implementation. Native tests also reject every
changed reply byte and coordinated length/digest/echo changes. Existing tests
and assertions are retained.

Qualification still requires a fresh source-bound producer preparation and
complete native build, raw gate, actual default/native Intuition consumers,
and original Intelligence/Agentd consumer orchestration with its original
profiles, custody, union and fixture admission. Required scoped fix, explicit
base formatting/check and formal Bazel dependency-lock gates follow. The raw
gate is registered in the existing full validator.

No raw, native, owner or whole-product execution success is asserted by this
document. A new candidate must supply its own source-bound execution evidence.
