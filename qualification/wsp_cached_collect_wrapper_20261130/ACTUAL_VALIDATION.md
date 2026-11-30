# Actual runtime qualification

The completed two-group qualification used Python3.14.4, NumPy2.4.1 and
Torch2.11.0+rocm7.13.0 on CPU. CUDA remained uninitialized. The actual installed
contextlib source SHA matched the reviewed upstream2.11 source. The original
no_grad wrapper and original collect body each ran once. Six-direction metrics,
paired index binding, all30 state words, namespace and RNG restoration passed.
The five forbidden wrapper variants all failed before head/rank work.

The first attempt failed in a new test receipt-index expression, before the
helper or any head/rank evaluation. Its failure and cost remain retained.
The helper bytes did not change. The corrected test then passed both groups;
the old five-control qualification was not rerun. Full child cost was1.268965
CPU seconds and1.870027 wall seconds for the passing attempt, in addition to
1.54298 CPU seconds for the failed test harness.

PROTOCOL.json retains the separate CPU2.6 CI design; that proposed extra run was
not executed. ACTUAL_PROTOCOL.json and ACTUAL_VALIDATION.json record the actual
CPU2.11 run. This PR's workflow performs source-pin/syntax/format checks only.
Private evaluation resumes by reusing the already completed CCA outputs.
