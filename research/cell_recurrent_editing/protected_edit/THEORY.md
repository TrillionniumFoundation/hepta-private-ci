# Minimum-cost protected readout editing

This reference answers a bounded linear algebra question: for a frozen feature map and protected feature space, can a readout implement specified output changes while preserving that space, and what is the smallest update? It does not choose the protected task distribution, learn a representation, authorize adoption, or identify recursive self-improvement.

## Exact solution

Let `D ∈ Q^(r×d)` be the update, `F ∈ Q^(d×p)` contain protected feature columns, `X ∈ Q^(d×n)` contain target feature columns, and `Y ∈ Q^(r×n)` contain desired **output increments**, not absolute labels. Include bias by augmenting features with a constant coordinate.

The problem is `min ||D||_F²` subject to `DF=0, DX=Y`. With the orthogonal projector `P=I−FF†` and `Z=PX`, it is feasible exactly when `Y=YZ†Z`. Its unique minimum-norm update is `D*=YZ†`. All feasible updates are `D=D*+A(P−ZZ†)`. The two terms are Frobenius-orthogonal, so the squared norm is `||D*||_F²+||A(P−ZZ†)||_F²`.

For a nonnegative squared budget B, a budget-feasible edit exists exactly when the constraints are feasible and `||D*||_F²≤B`. This also holds over the reals for rational inputs, since the minimum is rational.

## Exact finite algorithm and proof

The implementation uses no floating-point rank threshold or numerical pseudoinverse.

1. Select independent columns B_F of F by rational elimination.
2. Compute `P=I−B_F(B_FᵀB_F)⁻¹B_Fᵀ`. Empty and full bases correctly give I and 0.
3. Select independent columns `S=(PX)[:,J]`.
4. Form `D=Y[:,J](SᵀS)⁻¹Sᵀ`; zero target rank gives zero update.
5. Check `D(PX)=Y` exactly, then check the original constraints and compute the norm. On failure, return an original-constraint contradiction.

All selected Gram matrices are invertible. Each row of D lies in span(S), a subspace of ker(Fᵀ). For another feasible D+E, the equalities EF=EX=0 imply ES=0, hence the Frobenius inner product of D and E vanishes. This proves minimality and uniqueness.

If target column j is inconsistent, express `(PX)[:,j]=S a` and take `v=e_j−sum_k a_k e_{J_k}`. Then `PXv=0` but `Yv≠0`. A rational c satisfies `Xv=Fc`; both vectors are returned and rechecked. A hypothetical feasible update would force `Yv=DXv=DFc=0`, a contradiction.

## Capacity and differentiation

Protection leaves `d−rank(F)` directions per output. Targets consume `rank(PX)` directions, leaving `d−rank(F)−rank(PX)` free directions. These dimensions do not measure intelligence or semantic usefulness.

For one target x and increment y with Px nonzero, `D*=y(Px)ᵀ/||Px||²` and `||D*||_F²=||y||²/||Px||²`. If Px=0, only y=0 is feasible. A tiny nonzero direction can require a huge edit: F=e₁, x=e₁+10⁻¹²e₂, y=1 has minimum squared norm 10²⁴, not mathematical infeasibility.

For Hepta, these outcomes distinguish same-cell edits, other representation/routing proposals, and possible capacity expansion. They neither authorize expansion nor relax old-feature protection. Structural changes still require cost and benefit evaluation.

## Common recurrent feature space

For a finite alphabet and frozen affine matrices, augment the state and write `s_(t+1)=A_u s_t`, `h_t=C_u A_u s_t`. Close a basis V of initial states under every A_u. At most the state dimension many independent vectors enter. Concatenate all `C_u A_u V` to obtain F. An edit preserves every finite word of this exact matrix system precisely when it annihilates span(F).

Closing constant-input trajectories separately is insufficient: switching can leave their union. The actual HCSN companion experiment provides that counterexample and a symmetric construction retaining a nonzero direction. Its exact statement treats captured binary64 coefficients as rational numbers. It is not an all-time equality theorem for rounded Torch operations, changing encoders, nonlinear layers, reset-dependent branches, or unrestricted inputs.

## Stored weights and quantization

The checker uses `D_effective=W_new_stored−W_old_stored`, checks both original constraints and its squared norm. Checking the intended or separately rounded delta misses addition/storage effects. In binary32, adding representable 1 to stored 2²⁴ can round back to 2²⁴.

A rounded minimum-norm candidate can fail although another quantized point satisfies the equations. The checker therefore returns candidate_passed=false and quantized_domain_global_feasibility=not_assessed. It does not solve grid-constrained optimization or model rounding inside subsequent matrix products.

## Independent checks and HIA boundary

The independent oracle supplies hand-derived solutions and dual identities `D=LXᵀ+KFᵀ`, without the solver's projection algorithm. Any feasible difference E is orthogonal to this D. Infeasible fixtures supply `Xv=Fc` with `Yv≠0`. API tests separately cover malformed inputs, aggregate budgets, redundant bases, target ordering, storage rounding and the CLI.

Run `python -m unittest -v test_exact_edit`, then `python independent_review/crosscheck_solver.py`. See the independent review for its exact command and source identity.

The companion HIA operator compares already verified nonnegative rationals a/b and c/d. It rejects zero denominators and factors above 2³²−1 before 64-bit products; `(2³²−1)²<2⁶⁴` ensures no product overflow. It does not solve the matrix problem, establish completeness of F, or evaluate model quality. Full matrix and stateful-loop HIA integration remains separate.
