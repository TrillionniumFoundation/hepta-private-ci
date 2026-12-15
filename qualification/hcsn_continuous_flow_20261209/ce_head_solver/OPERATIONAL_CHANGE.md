# Operational correction v2: contiguous PyTorch LBFGS parameter

The first actual study exposed an implementation error in the ordinary LBFGS
arm. Both original H48 lambda 1e-6 and lambda 1e-4 attempts raised PyTorch's
view/stride RuntimeError after one closure and one real backward. Their measured
solver wall costs were approximately 1.71310 and 1.19142 seconds respectively. These
are retained failed operational attempts, not evidence of optimizer convergence
failure or an algorithmic speed advantage.

The original coordinate map can produce a Fortran-contiguous NumPy array.
`torch.tensor(start)` preserves a non-contiguous parameter layout; LBFGS's
internal gradient flattening requires view-compatible storage. Version 2 changes
only this construction to `torch.tensor(start, dtype=float64).contiguous()`.
All represented starting values, objective, regularizer, input hashes, lambdas,
budgets, line search and final gradient gate are unchanged. The original four
source files and all prior outputs remain immutable.

The independent toy qualification now calls the actual LBFGS entry with a
Fortran-contiguous copy of the same synthetic start. It requires real backward,
the same external gradient gate, and the same optimum as explicit Newton.

Run v2 under a fresh source/output root. The parent coordinator decides the
explicit attempt lineage before real execution. Repeated successful v1 work is
not free: retain its computation and process/transport costs in the final report.
No public-test result or validation outcome motivated this operational repair.
