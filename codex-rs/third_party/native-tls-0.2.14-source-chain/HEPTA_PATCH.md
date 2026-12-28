# Windows error source compatibility

Published native-tls 0.2.14, identified by the original archive checksum and all 20 published file hashes in HEPTA_SOURCE.json. Package version, dependency constraints and licenses are unchanged.

The Windows backend exposes its owned std::io::Error as Error::source, allowing inspection of exact Schannel status without formatted-text fallback. Certificate validation, TLS negotiation, connector policy and request replay are unchanged. Added sibling tests check typed sources and existing Display/Debug behavior.

The original Rust files follow the workspace formatter. Comparing with the same formatter applied to the published sources leaves one production change, Some(&self.0), and the new test module. Non-Rust published files remain byte-for-byte unchanged except removal of one trailing blank line from LICENSE-APACHE required by the repository whitespace check; all license text is preserved. The vendor Cargo.lock is retained as published provenance; the enclosing workspace lock selects actual build dependencies. The nested upstream .github files are retained source metadata, not root repository workflows.

Cargo resolves the workspace path override. Actual Bazel lock generation and dependency materialization resolve the same vendor source. The std-only public and platform error wrappers were compiled and tested together on Linux, and the full native-tls library was checked for x86_64-pc-windows-gnu. These checks do not claim Windows native execution; the Windows runtime regression remains a separate CI obligation.
