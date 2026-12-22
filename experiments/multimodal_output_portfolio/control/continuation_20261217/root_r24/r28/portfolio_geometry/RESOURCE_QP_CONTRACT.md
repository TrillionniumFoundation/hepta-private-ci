# Exact four-resource Hamiltonian reference: contract and proof obligations

## What is implemented

The JavaScript factory createExactResourceHamiltonianReference returns a bounded exact reference for
F(w)=ell^T w-w^T K w, with one to four resources, rational symmetric K, and either:

1. w>=0, 1^T w=1; or
2. w>=0, a^T w=b, where every a_i>0 and b>0 are finite rationals.

It does not implement a resource inequality added to a normalized simplex. The corrected Hamiltonian proof explains why such a problem must retain normalization and introduce the active budget constraints and multipliers.

All numerical quantities use normalized BigInt rational pairs. JavaScript Number is used only for bounded loop indices, masks and counts, never for objective/weight/residual arithmetic. There is no floating tolerance or pseudoinverse. The nonempty positive-support algorithm restricts b>0; the sole-cost b=0 point is the separate trivial w=0 case. floorTransform restricts nonnegative floors with positive residual mass; a zero residual mass is a separate fixed allocation, not an infeasibility theorem.

The input arrays and returned rational records are ordinary values. The reference assumes caller-owned inputs are not mutated during its synchronous invocation.

## PSD admission is an exact sufficient route

The solver first verifies symmetry and enumerates every nonempty principal minor, including non-leading minors. Four resources give 15 minors. A real symmetric K is PSD exactly when all principal minors are nonnegative.

Necessity follows by restricting the quadratic form to each principal subspace. For sufficiency, for every epsilon>0 and principal set S,
det(K_SS+epsilon I)=sum_{J subset S} epsilon^(|S|-|J|) det(K_JJ)>0,
where the empty determinant is one. Hence every leading principal minor of K+epsilon I is positive, so it is positive definite by Sylvester's criterion. Taking epsilon down to zero gives K PSD.

This PSD requirement is deliberately sufficient for the optimization route. A non-PSD K can still define a solvable or even concave-on-the-feasible-tangent problem. Rejection means this reference declines to supply its PSD certificate; it does not mean the constrained problem has no maximum.

## Exact active sets and continuous allocation optimality

For each nonempty support S the solver forms the bordered system

[2 K_SS  a_S] [w_S] = [ell_S]
[a_S^T     0] [ nu]   [    b].

For a simplex a=1 and b=1. A recursive Laplace determinant and a separate rational Gauss-Jordan solve check nonsingularity. Singular systems are recorded as nonunique or inconsistent and skipped, without division by a zero pivot. A unique solution is accepted exactly when all supported weights are strictly positive and every inactive component satisfies ell_i-2(Kw)_i<=nu a_i. Active stationarity and the equality are checked with zero exact residual.

Let eta=nu a-(ell-2Kw*)>=0. Complementarity eta^T w*=0 and a^T(w-w*)=0 yield

F(w*)-F(w)=(w-w*)^T K(w-w*)+eta^T w>=0

for every feasible real w. This identity, not a finite grid, certifies the maximum over the entire continuous allocation set at the fixed state.

Enumeration is complete for PSD K and the stated compact positive-cost feasible set. Choose an optimum with minimal positive support. At a relative interior point of that face, the gradient equals nu a on the support. If its bordered matrix were singular, a nonzero tangent d would satisfy a_S^T d=0 and d^T K_SS d=0. The objective is constant along the resulting feasible line segment. Positive a gives mixed signs in nonzero d, so moving to an endpoint eliminates a positive coordinate, contradicting minimal support. A singleton border has determinant -a_i^2 !=0. Thus at least one nonsingular support is enough even when K itself is singular.

The reference reports every support, determinant, rank, rejection reason, candidate weights, multiplier, active residuals, dual slack and objective. It chooses the first accepted mask deterministically and confirms every accepted objective is identical.

## Lower bounds

For the simplex with w_i>=rho_i>=0 and s=1-sum rho_i>0, write w=rho+s v, v in the simplex. The exact transformed objective is

F(rho+s v)=C+ell'^T v-v^T K' v,
C=ell^T rho-rho^T K rho,
ell'=s(ell-2K rho), K'=s^2 K.

The checker validates the original and transformed objectives and gaps at the optimum and every finite comparison point. This transformation as implemented is specifically for a normalized simplex; it must not be silently reused for a sole-cost equality.

## Frozen exact examples

The 2-state/2-noise example uses g=(1/2,1/4), H=[[-1/4,1/16],[1/16,-1/2]], lambda=1/4 and G=(E11,E21,E12,E22)/4. The common state metric lambda gg^T-H/2 is diag(3/16,17/64). Independent trace and state-metric expansions both give

K=diag(3/256,17/1024,3/256,17/1024).

For ell_i=1/16, w*=(17/58,6/29,17/58,6/29), F*=877/14848. For ell=(1/4,0,0,0), w*=e1, F*=61/256.

The two-resource anticorrelated K=[[1,-1],[-1,1]]/16 is singular, but its full equality-bordered matrix is nonsingular; ell=(1/8,1/8) gives w*=(1/2,1/2) and F*=1/8.

For K with every entry 1/16 and ell_i=1/8, the objective is flat on the simplex. Four singleton certificates remain and the 11 larger supports have singular borders. For K=0 and ell=(1/8,1/8,0,0), two singleton certificates remain; all larger borders are singular. This explicitly tests a minimum-support route instead of K inversion.

For rho_i=1/16 and s=3/4, C=2019/131072. The uniform-reward transformed solution is v=(107/348,67/348,107/348,67/348), with transformed F*=165961/3801088 and original F*=877/14848. The concentrated reward yields v=e1, original w=(13/16,1/16,1/16,1/16), original F*=25587/131072.

For the sole equality (1,2,3,4)^T w=1 and uniform ell_i=1/16, w*=e1 and F*=13/256. A second case ell=(1,2,3,4)/64 makes the linear part constant on that cost set and gives

w*=(17/410,12/205,51/410,24/205),
F*=1589/104960, sum w*=14/41.

The weight sum explicitly distinguishes the cost-only feasible set from the simplex.

The requested counterexample K=-I/16 is negative definite, not indefinite. With ell=0, the center has F=1/64 and satisfies equality stationarity, while a vertex has F=1/16: a strict gain 3/64. The PSD route rejects it before enumerating optimality candidates.

## Finite verification and full evidence

The complete fixed protocol was saved before the checker ran. There are 10 cases: nine admitted PSD problems and one non-PSD rejection. The checker enumerates 123 support systems in the admitted problems, including 22 singular supports and 13 accepted certificates.

It also checks all denominator-eight simplex compositions: 165 per four-resource case and nine for the two-resource case. For a sole-cost equality these are cost-share coordinates v, mapped to w_i=b v_i/a_i; for floors they are transformed v coordinates. Thus there are 1329 PSD feasible-point gap checks and 165 non-PSD comparison values. The full original/transformed weights, objectives and gap components are retained, not summarized away.

7247 exact assertions passed in the recorded execution. Counts describe algebraic/structural checks. These grid points are not scientific samples, and no runtime performance claim is made. The grid is not used to select or approximate the optimum.

## Remaining implementation boundary

This is a pure JavaScript/BigInt reference and a conditional finite-dimensional optimization proof. It is not a native HIA kernel, a numerical tolerance/conditioning policy, a solved global continuous-time value PDE, a foundation encoder update, an optimizer step, or multimodal model superiority. No H, Python, model, provider, GPU, budget mutation, branch or workflow mutation occurred.

Any later numerical/HIA implementation must state input approximation, PSD decision, finite precision, residual tolerances, active-set ties and physical budget feasibility, and be checked against this reference under its own authentic execution evidence.
