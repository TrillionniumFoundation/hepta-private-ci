# Constant-factor fixed-gain attempt: retained unknown result

This 53-operation version replaces mode-dependent products with constant
multiplication and selection. The six-word ABI and the complete input domain are
unchanged. Workload, objective, cost policy and contract bytes exactly match the
first fixed-gain attempt. The all-input algebraic argument and actual local
regressions are in `../../HIA_FIXED_GAIN_LINEAR_METHOD.md`.

The HIA direct backend emitted the final shared ELF; no LLVM or external assembler
was used. Core admission, reflexive Core identity and encoding reemission passed.
Independent native lowering refinement again returned **unknown**. Its final
return/abort/caller-byte query timed out; completed memory, ABI and termination
obligations do not turn the combined refinement result into a proof.

The normal evaluate call rejected the candidate with `E_HIA_CLAIM_REQUIRED`.
**Zero native workload cases executed and no candidate was adopted.** The
399/113 return/trap split is the expected workload, not a native pass count.
The alternative expression did not by itself close the qualification blocker.

The subsequent guarded-arithmetic candidate removes only internally redundant
checked-addition branches whose no-overflow bounds follow from dominating input
checks. Its bytes and qualification outcome are separate. This failed attempt
remains available in full, including the exact Core, object, final ELF, operation
identities, required claims, solver obligations and all stated assumptions.
