# Registry active-profile reopen consistency proposal

Status: static proposal only. Not applied to a repository tree, not compiled, and no Rust tests were run.

Preimage: `codex-rs/hepta-prompt-registry/src/durable.rs`, Git blob `a7cae3ecdab8cc78032e20401f57fbf02a02a9f5`, frozen commit `9b849ab60cb26677831b3fcac409317093e9585e`.

Registration in `delivery.rs` uses `v2::same_profile`, whose identity includes both `model_id` and `model_version`. Restore in `durable.rs::validate_restored` constructs an active-profile uniqueness tuple that omits both fields. A normally admitted factor can consequently register separate active realizations for distinct model IDs or versions with otherwise identical profile content, while the restore validator classifies that same persisted state as corrupt.

The proposal adds those two fields to the restore tuple. All other profile fields, lifecycle checks, payload checks, final-use authority requirements and persistence operations remain as already implemented.

The regression fixture exercises normal in-crate test admission, three payload-backed registrations (base, different model ID only, different model version only), durable close/reopen, exact profile compatibility lookup and exact payload dereference. A separate same-complete-profile registration still has to return RealizationProfileConflict without explicit supersession.

This is a functional persistence consistency test, not a cryptographic or offensive test. ROOT must independently inspect the exact patch and run the bounded relevant Rust regression before claiming the fix closed. The scientific package and all runtime budget limits are unaffected.
