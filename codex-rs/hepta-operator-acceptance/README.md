# Operator acceptance

Operator acceptance consumes a separately supplied trust policy, allowed-signer
record, and detached OpenSSH SSHSIG. The verification profile is one externally
pinned raw Ed25519 key. It does not discover or enroll keys, sign operator
statements, or infer revocation status from a signature.

## Signature verification

The verifier checks a bounded SSHSIG envelope directly with the crate's existing
Ed25519 and SHA dependencies. It accepts the existing namespace
`hepta-vnext-operator-acceptance-v1`, the SHA-256 and SHA-512 payload hash
algorithms, and the OpenSSH supported-version rule. The signature key's SHA-256
fingerprint must match the already loaded private allowed-signer record and the
validated binding. Unsupported algorithms, malformed nested fields, weak keys,
invalid signatures, and oversized envelopes are rejected.

The caller continues to enforce the exact principal, trust-policy digest,
policy scope, validity window, and revocation conditions. The allowed-signer
record is rechecked against the binding before verification. This prevents
mutable receipt metadata from substituting a verification authority.

This backend does not launch `ssh-keygen` or depend on inherited Unix file
descriptors. The caller's existing filesystem admission, locking, publication,
and recovery behavior is unchanged. Signature verification does not grant
release, unfreeze, or deployment authority. In particular, G5 retains its
`SIGNATURE_VERIFIED_NO_AUTHORITY` assessment and externally assigned revocation
responsibility.

## Controls

The signature tests include frozen signatures produced independently by
OpenSSH, both supported payload hashes, external-key and namespace mismatch,
malformed and truncated envelopes, trailing fields, weak keys, and malformed
Ed25519 signatures. Product trust controls retain the policy, principal,
revocation, and no-authority checks. Ephemeral signing keys used by unit-test
fixtures are test data; operator private keys are not included.

The ordinary package test target is `codex-hepta-operator-acceptance`. Its
current default features and dependency manifests are unchanged by this
signature-backend update.
