# General affine HIA attempt: retained unsupported result

The frozen five-word ABI computes the declared rounded affine update for general
bounded coefficients. Its Core and 512-case workload are in `../hia_inputs/`.
The direct HIA backend emitted a shared ELF without LLVM code generation or an
external assembler; a linker was used. Core admission, reflexive Core identity
and same-implementation encoding reemission completed.

Independent native lowering refinement returned **unsupported** at
`int.mul.checked`, which the installed Safe Core profile does not admit.
Inspection also found that the profile does not admit the shifts used later in
this general program. Emission support and independent refinement support are
separate capabilities.

The ordinary evaluate call rejected the attempt with `E_HIA_CLAIM_REQUIRED`.
**Zero native workload cases executed; no candidate was adopted.** The retained
ELF is evidence of emission, not a verified or adopted production kernel.

The later fixed-coefficient implementation has a distinct six-word ABI and two
specified gain modes. Its quotient witnesses are checked inside the candidate.
That narrower mathematical task does not close this general-affine limitation,
the Temporal V2 borrowed-state limitation, ordinary Agentd integration or RSI.

`WORKFLOW.json`, `NATIVE_EVIDENCE.json` and `SUMMARY.json` preserve the failure and
exact context. `RETAINED_BYTES.json` verifies the actual retained Core, build
receipt and emitted ELF. Discovery and installed checker observations are
included so support claims can be checked against the same installation.
