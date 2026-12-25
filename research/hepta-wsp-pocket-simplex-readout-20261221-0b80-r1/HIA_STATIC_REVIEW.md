# Independent static review — stored simplex readout

Reviewed by `/root/hia_runtime_audit`, 2026-12-21. No scientific branch, model, optimizer, score, or native function was executed by this review. The complete earlier source and the final changed blocks were read. Final source: `run.py`, 32,482 bytes, SHA256 `3a46ae6f8ae9c41af3e5ef4ab0ff3bb0c2c2ee0893abc04501e3df54c0543df0`.

The two fixed 1,024-iteration methods share saved F64 H/A/constant, initialization and regularization. BCD uses the column subproblem; PGD uses the conservative exact absolute-row-sum Lipschitz bound, with outward divisor and downward step conversion. This does not claim exact positive semidefiniteness of a rounded Gram or equal work per BCD sweep and PGD step.

The original-row objective uses exact normalized original F32 inputs, exact labels, prior `(count+1)/39`, and coefficient `1/224`. Its exact statistics are separate from saved F64 coefficients. The feasible dyadic T has nonnegative entries and exact column sum one. The gap `dot(gradient,T)-sum(column minimum gradient)` is a valid convex Frank–Wolfe upper bound on suboptimality over the product of simplices. The code checks original-row versus exact-Gram objective identity. Near-simplex unrepaired F64 matrices receive exact polynomial objective comparisons, not a feasibility or gap certificate.

Final F32 word and safetensors files are fsynced, read back, checked against expected encoding, decoded again to Fraction, and checked for exact feasibility. The gap consumes these decoded stored words and embeds file SHA, tensor, shape and dtype. It therefore binds actual serialized grid parameters.

Both final F64 parameter files and their freeze record are fsynced before opening exposed480 probability and label files. Original candidate metadata is read earlier and explicitly disclosed. Audit data remain previously exposed. Root-directory fsync occurs at final completion; earlier file fsync does not establish a completed crash-durable directory transaction.

CPU, address-space, descriptor and per-file limits are installed; the Python alarm remains armed through artifact fsync and terminal stdout flush. Durable supervisor exit is required. Aggregate 2 MiB is checked after files have been written, including the proposed manifest: a completion acceptance condition, not a shared write-before-reservation bound on failure paths. RLIMIT_FSIZE is per file. This scope must remain explicit in the frozen protocol and report.

With that resource scope disclosed, no mathematical or data-flow blocker was found. This is static review only, not execution approval, model-quality evidence or production admission.
