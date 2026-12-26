# Current AWS DPoP interoperability controls

This isolated workspace restores the four original migration tests against the
actual retained aws-config 1.12.0 implementation. The original test file and all
its assertions are unchanged. Production still uses P-256 0.14; P-256 0.13.2 is
only the independent verification oracle in this test workspace.

src/lib.rs includes the real current login token types. build.rs copies the
complete current DPoP source and removes only its port_tests module declaration:
that suite needs the full provider crate and remains unchanged and registered
there. No production function is edited or replaced. The isolated workspace
runs all five local upstream tests from the current module plus the four
original interoperability tests. The separate product provider suite is not
claimed to have run here.

The four original controls verify JWK and POST/endpoint/time claims, UUID v4,
64-byte signatures accepted by the independent legacy verifier, rejection of
message/signature/wrong-key mutation, pre-epoch rejection and malformed SEC1
input rejection. Public upstream fixture keys are test material.

Direct current dependencies are pinned to the accepted production lock
identities. The standalone legacy entropy dependency uses the same retained
getrandom 0.2.17 path owner as the current standalone bridge. This workspace
does not alter the product Cargo dependency graph.

## Execution

The standalone lock must first be resolved and reviewed by the single authorized
Cargo queue. No old 1.8.12 qualification lock or old execution receipt qualifies
this source. Once that current lock is committed, run from codex-rs:

    just test --manifest-path ../qualification/aws-dpop/Cargo.toml \
      --config-file ../qualification/aws-dpop/.config/nextest.toml --locked \
      --no-tests=fail --retries 0

Expected scope is nine tests: five current local module tests and four original
migration controls, with all original assertions. No execution success is
claimed by this source restoration. The former 1.8.12 campaign, logs and fixed
source receipts remain in the original Git parent history.
