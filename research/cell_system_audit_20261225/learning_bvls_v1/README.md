# One actual BVLS generation and independent numerical verification

The new bounded experiment completed 16 actual parent Reader calls, all 256 original-order T1 HIA eligibility calls, one BVLS solver call, and one complete candidate head. An independent process then verified the retained originals and exact-rational numerical bounds. The subsequent complete V1 evaluation rejected the candidate under the unchanged utility threshold; see [paired validation](../paired_validation_v2/README.md).

## Actual execution

| Item | Observed value |
| --- | --- |
| Integration job | `1a2ac0298f6-d253-24104` |
| Integration source members | 90 |
| Parent Reader calls | 16 |
| HIA eligibility calls | 256 |
| Solver attempts / returns | 1 / 1 |
| Observed integration wall time | 30.570887481 s |
| Observed complete-tree CPU time | 23.187085000 s |
| Recorded phase peak memory | 377,229,312 bytes |
| Retained unit output at the recorded observation | 12,342,539 bytes |
| Original outer completion | exit 0, complete and durable output |
| Cold verifier job | `1a2ac128058-d253-242f9` |
| Cold verifier result | `ALL_BOUNDED_ORIGINALS_VERIFIED` |
| Cold engineering verification wall / process CPU | 4.024255519 / 3.845303454 s |
| New Reader / native / solver / E calls by cold verification | 0 / 0 / 0 / 0 |

The cost ledger contains four settled phases and no unresolved phase. Its generic `recorded_costs_complete` and `scientific_completion_established` fields remain false. Physical writes are unknown. The last internal samples exclude final publication and exit tails; the actual external exit/witness completes the process evidence. Historical failed runs remain separate costs and outcomes.

The cold verifier read all 256 × 12 original native files, the original complete source closure, exact feature decoding, original solver return, parent/profile/candidate bytes, method chain, phase costs, and original terminal records. It did not reconstruct missing historical dispatch/return records from an output buffer. It imports neither SciPy nor NumPy, calls no solver or native library, and leaves the original study files unchanged.

## Objective and exact bounds

For the 256 retained rows and 25 coefficients, the verified objective is

\[
J(x)=\frac{1}{2n}\|\Phi x-y\|_2^2+
\frac{\lambda}{2}\|x-p\|_2^2,\qquad n=256,\quad\lambda=1/1024.
\]

The first 24 coordinates lie in \([-1,1]\); the bias lies in \([1/4,3/4]\). The final feature column is exactly one and the targets are binary. The augmented least-squares design uses \(\Phi/16\) and \(I/32\), consistent with these coefficients.

Let \(z\) be the exact box projection of the retained binary64 solver vector, and \(g=\nabla J(z)\). Define the minimum normal-cone residual componentwise by

\[
r_j=\begin{cases}
\min(g_j,0)&z_j=\ell_j,\\
\max(g_j,0)&z_j=u_j,\\
g_j&\ell_j<z_j<u_j.
\end{cases}
\]

Then \(r\in\partial(J+I_{\mathrm{box}})(z)\). Strong convexity gives a unique continuous constrained optimum \(x_*\) and

\[
0\le J(z)-J(x_*)\le\frac{\|r\|_2^2}{2\lambda},
\qquad \|z-x_*\|_2^2\le\frac{\|r\|_2^2}{\lambda^2}.
\]

The first bound follows by minimizing the strong-convexity tangent lower bound over its displacement. The second follows from strong monotonicity of the subgradient at \(z\) and the zero subgradient at \(x_*\).

For the actual Q24 vector \(q\), set \(Q=2^{24}\) and \(e=q-z\). Exact ties-to-even projection gives \(|e_j|\le 1/(2Q)\). Every box boundary is grid-aligned, so a boundary coordinate has zero displacement. With \(H=\Phi^T\Phi/n+\lambda I\), the verifier computes the exact signed change

\[
J(q)-J(z)=g^Te+\tfrac12 e^THe.
\]

For \(L=\lambda+n^{-1}\sum_i\|\phi_i\|^2\), an additional uniform bound is

\[
J(q)-J(x_*)\le\frac{\|r\|_2^2}{2\lambda}
+\frac{\|r\|_1}{2Q}+\frac{25L}{8Q^2}.
\]

The original output retains numerator/denominator hexadecimal strings for every rational quantity. The following decimal values are display approximations to those original rationals, not replacement exact bounds.

| Exact original-feature quantity | Display approximation |
| --- | --- |
| Continuous objective at retained feasible vector | 0.1248476807412103 |
| Continuous objective-gap upper bound | 1.1887950766195953e-30 |
| Continuous squared-distance upper bound | 2.4346523169169313e-27 |
| Actual Q24 squared displacement | 8.905769243071730e-15 |
| Q24 gap upper bound using the actual displacement | 1.530208999193635e-17 |
| Q24 gap upper bound using the uniform rounding bound | 1.111417590723579e-14 |
| Uniform whole-box objective discrepancy between feature designs | 6.144315387704866e-19 |

The checker directly evaluates both the exact original-feature design and the exact rational interpretation of the retained binary64 design. Transferring a gap from only one design would require twice the uniform objective discrepancy; direct evaluation avoids that looser transfer. The residual diagnostic computed as `x - clip(x - g)` in binary64 has cancellation and is not an exact stationary-point argument. Subtracting printed rounded objective values likewise cannot reproduce the separately retained exact Q24 objective change.

The solver's status 3 and zero active-set iterations mean that its unconstrained least-squares solution was already inside the box. The original solver call still occurred. Its `lsq_solver="exact"` option does not mean rational arithmetic.

## Evidence and source layout

`runtime/` contains the complete actual 90-member source closure and its exact original manifest. Eighty-six unchanged Git blobs are reused; only the four reviewed integration source files are new here. `cold_check/` contains the five actual independent checker modules and their manifest. `evidence/` preserves the actual small original integration, candidate, control, and cold-result records. The large native-original inventory and exact-rational output stay at their retained host paths and are pinned by the original cold result.

The result establishes the specified convex surrogate computation and its original process evidence. Actual Reader rounding, task utility, parameter publication, later task consumption, the complete 56-unit study, and generalization are separate checks. The following V1 result records that distinction with an actual rejected candidate.
