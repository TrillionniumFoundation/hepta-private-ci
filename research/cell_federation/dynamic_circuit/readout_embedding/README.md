# Sparse readout embedding: proof and review

DERIVATION_V2.md is the clarified mathematical statement. V1 is retained unchanged. V1_TO_V2.patch contains only the version heading, closed-box condition and query-dependent neighbor-readout cost clarification.

The two independent reviews and original byte bindings are included. This is a construction about an already available learned readout. It does not learn that readout or implement the current native feedback profile.

The physical/statistical error bound retains its cross term. Sparse arithmetic and message counts exclude evaluating the readout and do not prove wall-time speedup. There was no new model call, circuit transition or numerical control for this proof.

Evidence files preserve their original absolute paths and bytes. The adjacent compressed binding expands to the original JSON. REVIEW_METADATA.zip contains the read-only binding scripts and original metadata job records; those jobs did not execute model code.
