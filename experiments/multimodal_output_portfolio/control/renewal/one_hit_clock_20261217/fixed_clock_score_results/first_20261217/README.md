# Original fixed-clock joint-score engineering result

The one frozen run completed with supervisor exit0 and all four groups passed. It used three fixed drift profiles, two fixed Gauss–Legendre orders, 48 fixed-observation finite differences, six broadcast VJP and four two-segment state-path differences, plus 21 domain/boundary rejections. No random draw, sampler, Torch/model call or training step occurred.

Maximum observed independent integral/identity disagreement was 1.4432899320127035e-15. Maximum absolute fixed-observation score difference was 2.4591058078726746e-9; the corresponding VJP/state-path maximum was 5.7645832551855847e-11, within the original fixed criteria. In the first-hit two-segment example the correct shared-barrier derivative is -0.8580048117291486, matching finite difference -0.8580048116879623. Detaching the reset gap would instead predict +1. This demonstrates the required reset-state path on that declared likelihood/state function.

The receipt records wall0.3220465870035696 seconds before final receipt publication, CPU0.277574 seconds and maximum RSS26,890,240 bytes. The final receipt deadline check also passed. Actual one-CPU affinity, nice15, 256MiB address space, CPU8/9 seconds, numeric threads1 and CORE0 were observed. The owned process group was absent without a signal, no timeout occurred, and all source/snapshot identities remained unchanged. stdout and stderr were empty.

All 11 original files (102,167 bytes), including the 49,990-byte verification SHA256 `39d374cde6e166f26cfacc258e9fc914e3cb76240570442c0938ab2e7c4d9caa`, are preserved verbatim. Root summary and external execution records are separate from those original files.

The exact rational bounds cover omitted ideal-law tails only. Quadrature refinement and observed numerical agreement are not a uniform libm/F64 error theorem. The result closes the declared fixed-clock score/reference engineering gate; it does not establish the exact score of the finite-precision inverse-CDF sampler, learned-clock training, general nonconvex training optimality or natural-media quality.
