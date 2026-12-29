# Native HIA binary64 division: actual qualification

All 118 fixed native division cases and both compiler-contract cases passed. The result preserves 568 journal entries, including each native intent/return and the floating-point environment checks.

## Implemented behavior

The research-profile opcode emits direct binary64 division with round-to-nearest, ties-to-even semantics. The native path saves and restores MXCSR, uses the declared floating-point mode, and canonicalizes NaN output. The raw leaf accepts two u64 words; the checked leaf adds denominator and numeric-domain guards. Their return-word and ABI behavior are recorded separately.

The division reference uses integer arithmetic to derive correctly rounded results. It does not compute a floating-point reciprocal and multiply. Case D13 demonstrates why the distinction matters: direct 5/3 gives word 3ffaaaaaaaaaaaab, while the separately audited rounded reciprocal product gives 3ffaaaaaaaaaaaaa. That identity audit uses integer reference arithmetic and does not replay the prior multiplication kernel.

| Fixed work | Actual count |
|---|---:|
| Raw native division cases | 53 |
| Checked native division cases | 65 |
| Compiler contract cases | 2 |
| Independent integer-reference calls | 76 |
| Integer-reference operations | 346 |
| Maximum integer bits | 1,024 |
| Assembly / verification / emission / compilation calls | 4 / 8 / 4 / 2 |
| Linked leaves / environment helper | 2 / 1 |
| Native journal events | 568 |

The 68 deployed source identities and the preflight/runtime file identities matched before and after. The original compiler closure remains frozen; the five changed compiler files are represented by the exact delta and the complete qualified source bundle. The official profile catalog was not changed.

## Execution and original artifacts

The original ROG job was `1a2c1d1cedd-49c7-15e9d`, exited zero, and was read through complete stdout/stderr EOF. Its scientific wall time was 1.28997332900326 seconds. This run qualifies semantics and ABI behavior; it is not a speed comparison against another backend.

A separate read-only collector verified the 36 original output files twice and saved them with its plan and index: 38 archive members, including the complete 568-entry journal. Collection invoked zero compilers, zero native leaves, and zero scientific entries.

- `RESULT.original.json` is the complete 418,874-byte result.
- `QUALIFICATION_BUNDLE.original.json` retains all 120 frozen source and provenance members, including the compiler closure.
- `H_REQUEST.original.json` is the exact executed request and payload.
- `RUN_SUMMARY.json` joins the source, process, output, collector, and Library identities.
- `Hepta_NDU_HIA_FP64_Division_Evidence_R343.zip` in the user's Library contains the complete original archive and collection records.

## Integration boundary

These cases use fixed inputs and ABI fixtures. The next integration stage must bind an actual forward's law, event values, driver, implicit root, accepted residual, slope, numerator, and vector--Jacobian product to the same record. This qualification supplies the native division primitive for that stage. It does not assert an end-to-end native NDU solver, a native transcendental implementation, or neural training.
