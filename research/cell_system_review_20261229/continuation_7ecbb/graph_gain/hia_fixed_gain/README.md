# Fixed-gain HIA attempt: frozen unknown result

This directory retains the first six-word fixed-gain candidate, its exact Core,
object/final ELF, request arguments and completed worker reports. The generated
input and all 512 cases are in `../hia_fixed_gain_inputs/`; the mathematical
contract is reviewed in `../../HIA_FIXED_GAIN_REVIEW.md`.

The HIA direct backend emitted the final shared ELF. Core admission and exact
Core identity were proved. Encoding reemission matched. Independent native
`lowering_refinement` returned **unknown**, because its final all-input
return/abort/caller-byte equivalence query reached the validation deadline.
The preceding caller-contract, memory-bounds, SysV preservation and terminal-model
obligations completed. The incomplete combined claim is not treated as proved.

The ordinary evaluate call rejected the candidate with `E_HIA_CLAIM_REQUIRED`.
**Zero native workload cases executed; no candidate was adopted.** The 399
expected returns and 113 expected traps describe the frozen workload, not an
observed native result. The initial interpreter/oracle regressions passed; they
do not substitute for machine-code qualification.

The mode-dependent products are subsequently rewritten as constant products and
selection in a separate candidate with the same ABI, complete input domain,
workload, objective, cost policy and required claims. Its outcome is recorded
separately; this attempt remains unchanged. No installed checker, opcode policy,
proof budget or authority was modified to accept this attempt.

`RETAINED_BYTES.json` binds the locally decoded actual bytes to the server-issued
artifact hashes. `RETAINED_READS.json` preserves the original read operations and
responses. `NATIVE_EVIDENCE.json` records the exact five solver obligations,
source/model identities, object-to-ELF binding and explicit assumptions.
