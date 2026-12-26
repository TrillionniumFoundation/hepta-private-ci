# Four hidden rows and the output row: a real-valued reachability outer bound

Scope: four already-used training snapshots, without labels. No new holdout, accuracy, NDU or trading claim. No training, optimization or new model execution is involved.

## Model and exact-family budgets

For fixed cached post-LayerNorm x_j in R^768, let P be the actual configured-parent first four scorer.1 rows and p its complete scorer.3 row, each merged F32 matrix interpreted as real coefficients. Biases are fixed. The real center h_j^0 uses g(P x_j+b) in its first four coordinates; other 764 hidden coordinates are fixed at their authenticated cached values. For a shared four-row D and output-row v,

e_j[0:4] = g((P+D)x_j+b)-g(Px_j+b),
score_j = (p+v)^T(h_j^0+e_j)+output_bias.

Write q_l for exact squared norms of complete configured-parent matrices and N_ACT for the fixed source ACT delta. The protocol's additional layer/global rational bounds are 1/200 and 1/400. First require 40000 N_ACT<=q_ACT. Set

S=(q_1+q_3+q_ACT)/160000-N_ACT,
r_1²=min(q_1/40000,S),   r_3²=min(q_3/40000,S).

S<0 is infeasible; S=0 gives the parent singleton for the two editable effective layers. Every feasible pair satisfies ||D||F<=r_1 and ||v||2<=r_3. Using these radii independently drops r_1_actual²+r_3_actual²<=S and enlarges the set. Rows outside [0,4) have zero source/parent difference under the actual RowLoRA structure. If that invariant were false, their fixed squared changes would also need deduction from layer/global budgets. The underlying candidate BA has rank at most 2; its difference from a rank-2 parent may have rank up to 4. We relax candidate rank and do not incorrectly assume rank(D)<=2.

The result covers the existing effective first-four-row and output-row ranges, including factor A/B changes. It is not limited to the earlier A3-only native mask. It covers the additional exact rational family, not every floating-only trainer boundary acceptance.

## Exact GELU constants

g(t)=t Phi(t), g'(t)=Phi(t)+t phi(t), g''(t)=(2-t²)phi(t).

Since sup |t|phi(t)=1/sqrt(2 pi e)<1/4 (pi>3 and e>8/3 suffice), |g'|<=L=5/4. For t²<=2, |g''|<=sqrt(2/pi)<1. For s=t²>=2, (s-2)exp(-s/2) reaches its maximum at s=4, which is less than 2. Thus |g''|<=M=1 globally. These bounds refer to exact GELU, not a tanh approximation.

## Shared-D hidden difference

Let a_j=P x_j+b, dx=x_j-x_k, and ||D||F<=r. Two bounds are

T_triangle = L r (||x_j||+||x_k||),
T_shared = r [L||dx|| + M||a_j-a_k||infinity min(||x_j||,||x_k||)].

For the second, split
e_j-e_k =
[g(a_j+Dx_j)-g(a_j+Dx_k)]
+[g(a_j+Dx_k)-g(a_j)-g(a_k+Dx_k)+g(a_k)].

The first term is bounded by L r||dx||. Integrating the second term along the common translation Dx_k and using the M-Lipschitz derivative bounds it by M||a_j-a_k||infinity r||x_k||. Interchanging j/k gives the minimum. This proof keeps the same D across classes and samples; it does not construct an independently optimized perturbation per input.

Use T=min(T_triangle,T_shared), fixed before numerical results.

## Joint margin, including the cross term

Let m_jk=p^T(h_j^0-h_k^0). The margin perturbation equals

p_first4^T(e_j-e_k) + v^T(h_j^0-h_k^0) + v_first4^T(e_j-e_k).

Hence all real-valued pair margins lie in m_jk plus/minus

B_jk = r_3||h_j^0-h_k^0|| + (||p_first4||+r_3)T_jk.

The r_3*T term must not be omitted. If the saved source winner w satisfies m_wk>B_wk for all six k, the outer real family cannot change that winner. Failure only means not excluded: it proves no feasible factorization, shared edit, joint-budget solution or improvement.

## Missing exact parent block and numerical illustration

The snapshot provides base rows and parent factors, but not the actual Torch merged parent first-four words. We do not assert their bit identity to a NumPy reconstruction. The numerical reference is Pbar=base+B_parent A_parent in real algebra, evaluated in binary64. Standard finite RN-even FP32 two-term matmul and addition, with no overflow and gradual underflow (FTZ/DAZ off), give a conservative parent-center error bound under that operation model. This is not an attestation of an arbitrary BLAS implementation.

For u=2^-24, eta=2^-149, gamma2=2u/(1-2u), C=||abs(B_parent)abs(A_parent)||F, n=3072:

epsilon_P <= u||base||F + [u+(1+u)gamma2] C
             +(1+u)*3sqrt(n)eta + sqrt(n)eta/2.

The dot error is bounded by gamma2 C with a conservative 3eta per-entry underflow allowance; the last add supplies u times its input norm and eta/2 per entry. We use the enlarged radius r=r_1+epsilon_P about Pbar. At S=0 this is only an uncertainty outer ball around the unique actual parent, not genuine edit freedom. The output parent row is separately reconstructed as merged32 and checked against its captured SHA.

The first four reference hidden values are analytically evaluated at Pbar with 112 exact-GELU formula calls; cached F32 parent_hidden is not silently substituted for real g(Pbar x+b). Its residual is reported as observation, never used as a uniform rounding bound. Other 764 coordinates are fixed cached constants, so this is a stated cached real-operator surrogate, not an encoder replay.

All numeric norms, erf calls and interval endpoints are binary64 without outward rounding. Parent padding covers only the stated weight-merge model, not FP32 hidden dot products, GELU rounding, arbitrary factor gauges or full-network execution. Thus reported stability counts are floating diagnostics, not physical FP32 or exact-family numerical certificates. The symbolic theorem is distinct from its approximate evaluation. No conclusion extends from these four training states to 935 states, new data or economic outcomes.
