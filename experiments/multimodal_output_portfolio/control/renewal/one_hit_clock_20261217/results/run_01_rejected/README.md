# First one-hit/clock execution: retained numerical rejection

The first frozen engineering invocation ran on 2026-12-17 at 17:46:23 UTC from
research commit 0df14a7b61a2b4868a8c2a8ed2710cdb2eb15007. It exited 1 without
a timeout. The complete original verification JSON, launch, started limits,
cleanup observation, stdout, stderr and execution receipt are preserved here.

Sixteen of the eighteen quantile rows were saved before the numerical kernel
raised `ArithmeticError: computed CDF lost bracket monotonicity` in the
near-certain profile. No complete group was reported; the five later groups
were not reached. This is a failed engineering gate, not a completed cohort,
a natural-quality result or a training result.

The original resource receipt records 0.8330764459969942 seconds wall time,
0.719281 user CPU seconds, 0.059606 system CPU seconds and 29,466,624 bytes peak
child RSS. The child used Python 3.12.16 / NumPy 2.3.5, one CPU, nice 15,
256 MiB address space, CPU limits 8/9 seconds, core limit zero and a ten-second
outer wall limit. Its owned process group was already absent after exit.
All original and executed snapshot bytes matched before and after.

The implementation requires monotonicity of its computed CDF bracket even
after the requested width and residual may already have been attained.
A prospective correction is under review: stop as soon as all existing
numerical acceptance criteria hold, before requesting unnecessary further
CDF evaluations. This does not relax any threshold, clip a CDF, or turn
an observed failed evaluation into a pass. Any corrected regression must
retain this original failure and bind a separate source revision.

The reference still provides no global libm error enclosure or exact-real
time-cost guarantee. No random samples, model calls or scientific trial ran.
