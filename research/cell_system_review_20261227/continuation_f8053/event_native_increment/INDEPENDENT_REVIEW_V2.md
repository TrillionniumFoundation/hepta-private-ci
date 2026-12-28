# Independent v2 mathematical review

Root-owned independent proof/recomputation artifacts are in
`continuation_r2_f8053/LOW_RMS_BOUND_REVIEW.md`, `verify_low_rms_bounds.py`
and `LOW_RMS_BOUND_REVIEW.json`. They do not read model outputs.

The exact local RMS error outer bound is 8001.0000153q <8192q. Every signed
64-bit intermediate in the 30-bit square decomposition, base-2^60 sum and
binary root search has been independently bounded, including search candidates
up to 16Q. The root is exactly floor(sqrt(S/D)); epsilon stays positive.

The frozen Lipschitz value 9001 can be improved independently to 1964 for
D=64. With s=||x||^2/(D r^2), a Jacobian row's absolute sum is bounded by
(1+3.5s)*sqrt(1-s)/sqrt(epsilon), maximized at s=4/7. Thus the global Lipschitz
constant is at most 3*sqrt(3/7)/sqrt(epsilon) <1964. This is a theoretical
strengthening only; it does not change any frozen v2 acceptance threshold.

An exact-rational upward enclosure of the original 9001 recurrence gives
0.6730561466292784 for the 16-event seven-head error. The independent 1964
recurrence gives 0.03806821336365829, a 17.68-fold improvement. Neither proves
1e-6 precision for every possible input. The preregistered 1e-6 objective is
separately evaluated on the retained test cases.
