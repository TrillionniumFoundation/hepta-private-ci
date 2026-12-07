# Matched compiled kernels: an implementation experiment

`clock_kernel.c` implements fixed-width FP64 kernels: the three-point
transition, the complete T2/T3 fixed-rate polynomial, and the Thomas solve used by
the ordinary double-step control. Both are compiled together, with the same
compiler and flags. No compiler, toolchain or account configuration is
installed or changed. A missing compiler is an explicit failure.

The build disables fast math and multiply-add contraction. Each output
performs the original NumPy multiplications/additions in their original
order; the Thomas elimination and back substitution preserve their original
scalar operation sequence. Coefficients, rate bounds, mass/minimum checks,
physical refractory queue and feedback remain in the existing Python path.
The compiled functions do not clamp, renormalize, change substep counts or
omit invariant checks. The native control receives the same paired-rate
calculation as the candidate.

The complete polynomial also checks every transition diagonal for finiteness
and nonnegativity, inside the compiled loop. Failure returns an explicit
error; partially computed output is discarded. Coefficient and event
operation order matches the reference for every admitted substep count.

The small independent replay check compares the kernels bitwise with their
NumPy reference, including a strided 26-state view of the ordinary larger
state. A full cached train/validation replay is required before using old
heads without refitting. Such observed equality applies to the recorded
compiler, NumPy, machine and data, not all compilers or arbitrary inputs.
Fresh environments must run the kernel checks before their study shard.

The receipt records exact C source, compiler binary/version/flags, resulting
library hash and one-time build duration. The study records build work as
well as inference; it must not hide an expensive compiler/search pipeline
inside a claimed cheap forward. Comparing with the equally compiled
ordinary control prevents crediting the candidate merely for using C.
This is a numerical implementation experiment, not evidence of RSI.
