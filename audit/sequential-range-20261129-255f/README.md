# Sequential reverse-DR intermediate range repair

The original reverse recurrence could reject valid final estimates because an internal suffix exceeded i64. This packet contains the actual old failures, the fixed source, its complete original package gates, two independently reconstructed stages, and exact integer proofs. It makes no claim about training efficacy, live host execution, real users, payment, or global CI success.

## Source identities and scope

Base commit: `6f8fb4ee9a3c807a99590a827dc0bffb85cb8e93`.
Stage 1: `25807cf68fed1fa4807998c767d1f082ca5ddb98`, tree `e707c5e430585164fe40f693e0e556d2daf6c7e1`, three files +323/-10 (333 changed lines).
Stage 2: `91c5b9ca0b0612d90858f276471ef1f0e0f90988`, tree `ef4aec3e7945efe2ac0b58f4e8d963d00e01cda4`, one integration test +338/-0.
The full patch is four files +661/-10, SHA256 `f5224859241d6046cf460ece7c5dd2d1c2aa70dc205ba79591b3d99c6a5e730e`.

The private signed accumulator has 13 u64 magnitude limbs, no heap bigint, unsafe code, floating point, new dependency or public API. It preserves the reverse order and both original nearest/ties-even round sites. The final per-trajectory i64 requirement remains enforced. For all previously successful inputs, results and digests are unchanged; the original point and trajectory domains are retained. Newly admitted inputs previously had Arithmetic errors rather than successful old receipts.

For Q=2^32 and the existing profile H<=128, a conservative sufficient bound is B0=Q and B(h+1)=50*B(h)+6629*Q. At H=128 the state requires at most 762 magnitude bits and the scalar-product numerator at most 794; 832 bits cover both. This is a sufficient bound, not a tight attainable maximum. The fixed arithmetic has additional constant cost, with at most 1,703,936 limb multiply-accumulates for the profile's 65,536 total steps. No speed advantage is asserted. An inclusive sum-bound wording correction, <=2^75 rather than <2^75, is preserved as a separate addendum without rewriting the original proofpack.

## Actual original gates

| Command | Actual outcome | Command seconds |
| --- | --- | ---: |
| Original public regressions on unchanged old production | 6 run, 2 passed, 4 failed, 0 skipped | 11.528855126 |
| `just test -p codex-hepta-intelligence-eval` on final source | 243 passed, 0 failed/skipped; test runtime 1.327 s | 11.778678509 |
| `just fix -p codex-hepta-intelligence-eval` | Exit 0; all 121 source/fixture files unchanged | 10.523740268 |
| `just fmt` | Exit 0; all 121 files unchanged | 0.501200998 |

Old failure log: `69f815130e790800df214f4f1613af7234a19141f569083e8e323c4ad9a6a94b`.
Final behavior log: `b22b9de0fbd934a8200a4eecf39506259c31df4359d374982124857909474c04`.
Scoped fix log: `719f0c53e2376e7da375bdbd7d457bf55f8193b4cdc9f588d22cd6095d293758`.
No behavior tests were rerun after the source-preserving final fix/format. Existing private timing-enum and test-helper reference warnings remain unsuppressed.

Each exact stage separately passed original `just fmt` and `cargo check -p codex-hepta-intelligence-eval --tests`. Check times were 8.559687040 and 4.519909192 seconds. Those are format/type gates; the 243-test runtime evidence belongs only to the final tree. `qualified/tested-before-fix/SOURCE_RESOLUTION.json` resolves all 121 actual tested byte strings to included final files or verified immutable base blobs, and an independent reviewer checked the complete set against both final source and the reconstructed tree.

## Regression coverage and remaining contract boundary

The six public tests cover signed H7 overflowing suffixes with small valid final estimates, an H6 control, an exact cap rejection, H128 zero-prefix cancellation, H128 zero discount, and H128 fully positive prefixes. Seven private tests cover old-helper equivalence, signed ties/zero, carries/borrows, distant limbs, the full conservative bound, checked capacity/final conversion, and order-sensitive rounding.

This repair preserves the original quantized cumulative-weight and quantized ESS support contract. It does not certify the ESS or cap of unrounded probability products, provide confidence intervals, or authenticate supplied probabilities. Separate strict-support work must use a new numeric identity when it changes admission semantics; it must not reinterpret these frozen width-only results. No successful final point is made to stand for a confidence or usefulness certificate.

Author mathematical packages retain their original Rust NOT_RUN status. Root's actual source-bound execution evidence is separate and included here. The independent final review found no blocking defect in the bounded arithmetic or stage dependency boundary.
