# Generator owner-policy coverage validation

A caller could previously remove a learnable parameter from both its claimed expected set and its explained gaps, recompute every public receipt digest, and pass coverage verification. The active source now requires the expected set to cover every LearnableParameter rule in the authenticated owner mutation policy. Protected Authority rules do not become required learnable parameters. Existing duplicate-gap and other error ordering is retained.

The new sibling regressions exercise direct subset omission, a fully rehashed incomplete receipt, and the protected-rule boundary. The initial test harness used a macro dependency absent from this crate; its compiler error is recorded separately. Removing that import produced the real behavioral red at `2f2b477d5a62591f9d78af037428e2764cdb2f16`: two omission cases failed and the protected-rule case passed. The production correction plus that same harness at `647be9e2277e33b5dbed7489ad0215641088be02` passed all three regressions and the complete **79-test package, 0 skipped**, on native macOS arm64/Rust 1.96.0.

The published two source blobs match `f05e4fbec3b8da2836632ebb40cf9a6a99262a4a`. Scoped Clippy succeeded, removing one last-use clone from an existing test; final rustfmt changed layout only. The actual 79-test result remains bound to the earlier tested commit. No dependency manifest, lockfile, public error variant or effect authority changed.

## Evidence

`VALIDATION.json` records exact source and command identities. `history.pack.b64` decodes to the complete 20,042-byte Git object pack above base `5a6238abdadaac59898468ba0d4c84eebbf3e069`, SHA256 `e890d63d6b771b04454860109e654deb15bcbc128cda4232544f43251d273517`. Import the decoded bytes with `git index-pack --stdin --strict` in a repository containing the base.

`complete-evidence.tar.gz.b64` decodes to the exact 7,805-byte deterministic archive, SHA256 `aecad07292710b47db6e750014f51bde8ec3d7e85ff80fbf461ca151e0de610c`. It contains the manifest and 16 original files: compiler failure, actual behavioral red, targeted/full-package passes, scoped Clippy and formatting records. Every member's size and SHA256 was independently verified before publication. Native Windows and repository-required CI are separate gates.
