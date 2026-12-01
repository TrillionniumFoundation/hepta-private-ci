# One public native homogeneous-belief compiler run

The frozen Rust source compiled once and both declared public controls passed. This evidence is a finite exact-rational mechanism check, not an original Hepta checkpoint, Q147/B49 repair, hardware floating-point qualification, training comparison, or deployment result.

## Execution and immutable source

- Source: `42ff003acdb4a5216e316070e42aa4267b894125`.
- Official run `46636919878`, job `142605744892`, run number 1 and attempt 1; final conclusion `success`.
- Exactly two controls: 3 compiled programs, 11 circuit queries, 333 complete policy values, and 5 intentional refusal subcases. No other control, circuit query or policy evaluation was run; toolchain setup and compilation are recorded separately.
- Every legal Q slot, value and lowest-ID action matches the independent policy-tree reference for all 10 positive-scale queries. The zero cone is checked separately. The reference shares the checked rational primitive but independently implements legal/due/state/probability recursion; it does not call the compiler's branch or ReLU evaluator.

## Results and boundary cases

The one-tick half-prior query selects READ with value `9/32`. The two-tick non-normalized transition example preserves the independent scale coordinate and selects READ with value `81/128`. For its broken-sensor initial state, READ is illegal, REPAIR has value `-5/32`, and STOP wins the zero-value tie. The retained raw files contain every Q and policy value.

Checked i128 overflow, a compiler budget failure (five attempts and two retained nodes), a forward budget failure (two attempts and one retained value), a negative transition entry, and an invalid homogeneous-cone input all refuse with their original prefixes. These are deliberately failing subcases inside the two successful controls.

## Costs and acceptance

Final observed controlled cost is 8.129251215 CPU seconds and 8.735119891 wall seconds, including toolchain setup, compilation, controls, ZIP compression, full ZIP read and SHA-256. The two native controls account for 0.00858 waited child CPU seconds inside that total; costs are nested, not additive. The final receipt/write/upload/job-exit tails and external transport costs remain unmeasured. `FINAL_ACCEPTANCE.original.json`, successful official termination and independent whole-archive readback are all required; the internal `RESULT.complete` flag alone is not enough. No P_ALL tree-cleanup certification is claimed.

## Complete original evidence

`OFFICIAL_ARTIFACT.zip` is the original 544402-byte official artifact (SHA-256 `89bd25aeeb5840dd5f766fd11e6a07c72171cc0700fd8ee5507c50c86b0f382f`). Its lossless UTF-8 base64 companion supports connector readback; decode it to recover the same ZIP. The original artifact contains `FINAL_ACCEPTANCE.json` and the 74-member `RESULTS.zip`, including the actual 1241368-byte ELF, all seven compiled source files, command logs, full programs/traces, all policy values and every refusal prefix. Both ZIP layers passed whole-member CRC/SHA checks, and all retained source bytes matched the frozen source. No program or reference was rerun during readback.
