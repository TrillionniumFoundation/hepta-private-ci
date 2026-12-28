# Published RunStart view: ordinary native qualification

Code commit: 85106b014693abe0828b0da7a2cb3db0dacefe2d
Tree: 9481dfc4bd418cb8e0953053a0dd54974129dc58
Qualified parent: d647eb3333f1a248d1e54ed06e41b260165320fa
Branch: fix/agentd-published-runstart-view-20261222-518996

Ordinary authenticated submit now retains its real serialized RunStart append
receipt and exact readback record in a host-constructed immutable borrowed view.
Subject, requested run ID, generation, scope/fence and full host identity are
checked before canonical provider handoff. Existing current-run checks and
policy finalization remain. External providers must migrate build to the view.

One native test invocation ran six selected tests: 6 passed, 268 skipped.
Two exercise actual durable-journal publication/replay facts; four reuse the
existing signed control socket and objective-input/replay paths. The affected
codex-hepta-agentd binary cargo check also returned zero. This is a compile
check, not a newly linked binary or production deployment.

Normal fmt and scoped just fix preceded testing. Initial fix failed E0432
because a new test imported undeclared pretty_assertions. That single import
was removed; failed source and full 87,892-byte log remain. A prior shared-target
absence failed before native fix. Only the two known unrelated Clippy closure
rewrites were restored after exact hash checks. No source changed after tests.

Actual codex-rs toolchain: Rust/Cargo 1.96. Committed root Cargo config was
materialized unchanged. The task-specific target used 2 CPU / 16 GiB and the
normal 1800-second controller limit. No cancellation policy was changed.

Gate 1a29d004e8a-d253-9156 succeeded/0, complete/durable. Full H streams are
reassembled by lossless byte offsets. H stderr exactly equals the two command
stderr files. Final six source files and Git index/tree remain unchanged.

Only live publication transport is qualified. Six other production owners,
native operation intent persistence, cold original-input reconstruction,
current owner authority, real model use, two-host adoption and quality
improvement remain separate. Cancelled Stage A source/gates remain unqualified.

## Provider API migration

AgentdIntelligenceOwnerProviderV1::build now receives the host-constructed
AgentdPublishedRunStartV1 view. Adapters can borrow its identity, durable record
and original publication receipt. External adapters must update their method
signature; absence of an in-tree implementation does not qualify external
compatibility. The view cannot grant new model-use or publication permission.

This evidence-only descendant retains the six source files of the qualified
code commit unchanged. No new native test is attributed to the evidence commit.
