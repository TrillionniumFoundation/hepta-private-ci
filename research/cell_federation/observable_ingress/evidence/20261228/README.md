# Observable text capture qualification

The adapter now returns a sealed observable text turn from its private
connection state after exact submitted-input observation, complete final text
items, a successful matching terminal event and current output ownership.
It refuses delta-only output, started-only items, post-final deltas without a
replacement final, turn ambiguity, failure, interruption, disconnect and stale
ownership. A new submission clears previous capture evidence. Public event text
and a caller-supplied scope cannot manufacture private observation.

The capture preserves item boundaries, first-text-observed ordering and
domain-separated input/content/provenance identities. It records observable
text, not a provider's hidden reasoning or a complete multimodal trajectory.

## Actual qualification

The corrected locked/offline adapter package gate ran on Rust 1.96.0 and passed
44 tests, including ten new observable-capture controls and four existing HMI
controls. The loopback peers are synthetic protocol fixtures; no external
teacher or live production Agentd was invoked.

The original compilation attempt failed before tests because Digest32 does not
implement Serialize. Its complete source, compiler output and failure receipt
remain in observable-capture-qualification-v2/. The correction serializes the
three capture digest fields and digest preimages as canonical hexadecimal
strings locally; it changes no shared digest type or dependency. The earlier
preparation-only version probe and sparse/formatting attempts are also retained.

The successful original gate is observable-capture-qualification-v3/. Its
command wall time is 10.539509208 seconds, including build and test overhead.
OS wait4 for its owned direct process reported 13.172480 user CPU seconds and
4.534888 system CPU seconds. These scopes are not end-to-end learning cost.
The retained JUnit has 44 passed, zero failed and zero skipped cases.

Required scoped Clippy fix and formatting then passed. All 10661 inventoried
source files remained byte-identical to their tested form. No tests were run
after those style commands. HMI.md was subsequently updated only to report the
observed qualification result. Dependency manifests and lockfiles are unchanged.

## Original evidence

EVIDENCE.zip contains hash-bound original sources, controls, command plans,
compiler/test logs, JUnit, source inventories, independent reviews, correction
deltas and the original matching test executable. MANIFEST.json inside the
archive maps each payload to its original file, byte length and SHA-256. The
separate INDEX.json binds the archive and principal receipts. Archive creation
checked every payload against the original bytes before and after packaging.

## Remaining integration work

Authenticated production owner wiring, Memory source ingestion and Replay
authorization, current revocation checks, actual model training/adoption,
independent useful-work evaluation and multimodal capture remain separate
requirements. A sealed observation grants none of those authorities by itself.
The measured gate establishes bounded adapter behavior, not a new foundation
model or a training-time advantage.
