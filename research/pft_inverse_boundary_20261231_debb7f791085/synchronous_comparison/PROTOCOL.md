# Synchronous full-vector fixed-A comparison — awaiting root review

One bounded clean_d2 run with the same original graph, exact target, Q radius1e-5, scales, maturity, coupon, original fixed A, grid2^-48, q=.3, coordinate error cap1e-14 and final normalized root tolerance1e-10 as the actual async and structured candidate.

Reuse the identical new binary-q proof and its center observation intervals, charging the q setup separately as in the structured candidate. Recompute target center admission. Begin z=0.

At each step form all seven T_i(z)=z_i+[A(y-f(z))]_i using the same current state. Round interval midpoints to exact2^-48, check each stored error against the whole interval and require the point in Q. Invoke the original strict point_observer once per complete vector. Reuse that strict returned vector for both final validation and the next update. Stop when complete transformed residual/(1-.3)<=1e-10; at most10 full-vector updates. No BP, new derivative computation, Hessian rerun, old solver call or truth file.

Record each interval, point, error, update and original observer counts, complete-child wall/CPU/RSS and parent CPU. Exact stopping precision may differ below the common tolerance; report observed posteriors as well as the threshold.

Limits:512MiB address space, one CPU affinity,90/91 CPU seconds,120 wall seconds,8MiB per file,one attempt,no automatic retry. This control is necessary because comparison only against a single-worker intentionally stale async schedule would not establish improvement over a straightforward synchronous solver. Do not claim general model-training speedup.

Root review is required before running this concrete frozen version; user authorization for the research is already present.
