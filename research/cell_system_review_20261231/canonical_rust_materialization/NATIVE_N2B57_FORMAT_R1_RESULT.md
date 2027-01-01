# 57-source FORMAT R1: actual formatting and difference review

The unique approved formatting invocation completed with authoritative outer exit 0. Both original `just fmt` and `just fmt --check` returned 0. This result qualifies formatting only: Rust compilation and tests remain 0.

The immutable input contains 57 Rust files (814,596 bytes). The actual output has the same 57 paths (838,149 bytes): 36 changed by formatting, 21 are byte-identical. The complete output capsule is Git blob `23f218b826cab468756a70749ae03fcfbc7553d5`; the complete 159-hunk diff is `3387ad48ac0923a0845ee9cf57c4c98bc6640594`. Both were read back from Git byte-for-byte after collection. The input was `8c83be927452e964168a7fe333158bdcbaef71bd`.

## Observed custody and scope

All 16 process phases returned 0. The authoritative outer stdout is complete (931 bytes), stderr is empty, and runtime records report durable complete output without truncation or timeout. `FORMAT_RESULT.json` exists; an exact read of `FAILURE.json` returned ENOENT. Original held-child supervision observed EOF, NOTE_EXIT, the original zombie, no other original group members and successful reap. These normal-exit observations do not qualify every failure branch of the supervisor.

The actual formatter phase took 1.322191 seconds; its check took 0.337815 seconds. The result's elapsed value before publication is 11.670409 seconds, while the final outer stdout records 11.670701 seconds. Full raw host records and timestamps remain private. A value recorded before publication is not represented as an after-custody total-wall measurement.

The verified 10,803-entry base, including the exact original `docs/modules/MODULES.json`, and its Git metadata remained byte-identical before and after. No source outside the frozen 57 paths changed, no modes changed, and the unused independent build target stayed empty. This base is the verified fixed-57a Rust workspace and required roots, not an assertion of a complete main checkout.

## Complete difference checks

All 57 files preserve the sequence of comments and literal bytes. Of the 57 files, 25 preserve the full non-whitespace token sequence, including the 21 byte-identical files. The review also compared all 430 explicit attributes and 962 macro invocations; every token sequence in those constructs is unchanged.

The remaining differences consist of contiguous import/re-export sorting, trailing commas, expression blocks added around match arms and closures, and semicolons after diverging returns. All non-comma rewrites were read in their complete changed blocks. No old binding, scope, field, identifier, string, numeric literal, operator, policy check, durable ordering or test assertion was added or removed.

An independent JavaScript unified-diff interpreter applied all 36 changed-file patches to the exact frozen input and reconstructed the actual formatted output byte-for-byte. This was a literal patch check, not `git apply`. The lexical comparison is not a Rust parser, type checker or formal semantic-equivalence proof.

## Next gate

A new, independently reviewed envelope will pin these exact formatted bytes and the original 10,803-entry base. It will build both `codex` and `hepta-infer-worker` from that same source and explicitly pass their paths to the original fixtures. The planned scope is all five selected library suites plus both complete original durable capture integration targets, with 54 mandatory new library cases and zero test retries.

No compile/test invocation has been dispatched by this formatting result. N2b.2 remains a separate source candidate and is excluded. Any later formatter or linter mutation must retain its own output identity and cannot inherit a test result for earlier bytes.
