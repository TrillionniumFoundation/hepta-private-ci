# V8 feature unification regression

The old assertion equated a crate forwarding feature with the features of its
linked dependency. Cargo can unify the dependency feature through another selected
package. The corrected assertion requires the linked sandbox whenever this crate
requests it. The production code-mode runtime sandbox requirement is unchanged.

Both actual repository-default nextest commands passed all six tests with zero
skips: explicitly enabling `sandbox`, and enabling `v8/v8_enable_sandbox` without
the forwarding feature. The second case exercises the original configuration
mismatch. These are scoped native tests, not a full remote CI claim.

The first build attempt tried the upstream Deno asset name, which has no sandbox
variant for this version and returned 404. The successful builds use the existing
Codex packaging resolver to retrieve the official archive and matching Rust
binding together and verify both hashes. No sandbox environment variable or
production requirement was weakened. Artifact hashes, source hashes and exact
compressed test logs are retained in `result.json`.
