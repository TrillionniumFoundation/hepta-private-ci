# Arithmetic correction; original source and results retained

NumPy 2.3.5 internally promotes float32 QR and linear solves to double before
casting returned values to float32. The archived `qr32` arm therefore uses FP32
stored factors with FP64 factorization. Its `gram32` builds FP32 statistics but
uses an internally promoted solve. The original protocol/source text is preserved
because its bytes were sealed before evaluation; its arithmetic description is
superseded by this correction and the independent post-run review.

`../explicit_lapack_v2/` repeats the unchanged fit/selection design with checked
LAPACK sgeqrf/sgesv, saved pre-cast coefficients, and newly sealed evaluation
seeds. Neither run claims all-FP32 QR training: the final small QR solve is FP64.
No original candidate, source seal, measured outcome or failed claim was deleted.

The archive relocation changes directory names only. Each recorded experiment
source hash still matches its original file. The independent verifier records
the original execution paths; set its ROOT/OUT/SRC constants for another machine.
