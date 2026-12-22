# The resource Hamiltonian: a precise Merton-like subproblem

## Scope and relation to previous work

The fixed-law probability-mixture theorem in MIXTURE_AND_RESOURCE_ALLOCATION.md applies to q over fixed output laws. A simultaneous resource control w changes a generation process itself. This note derives its local optimization conditional on a smooth value function. It is a proposed controlled-model interface, not an assertion that the current NeuralMedia fixture, foundation encoder or HIA kernel already implements this diffusion.

The historical finite-budget cubic operator is unchanged. A physical-clock model uses the separately studied h_dt(u)=u+dt*k(u), k(u)=u/8+u^3/64. The clock/diffusion proof supplies consistency and regularity assumptions. A local allocation optimum does not prove an optimal shared-parameter neural policy.

## 1. Controlled latent state and correlated resource fractions

Let X include public encoder features, emitted-output state, uncertainty and remaining budget. Choose a predictable w in the M-resource simplex. Consider

dX=[b_0(X)+sum_m w_m b_m(X)]dt+[sum_m w_m G_m(X)]dW,

where each G_m is d by r and W is shared r-dimensional Brownian motion. This explicitly models simultaneous correlated innovations. Independent module noises can instead occupy distinct block columns; that changes the covariance. Running score is r_0(X)+ell_0(X)^T w. Transition/covariance estimates must depend on available information; hidden reference answers cannot enter inference state.

Assume a classical value v satisfies the conditional recursive-utility equation

v_t+sup_w{b_w^T grad v+(1/2)tr(G_w G_w^T Hess v)
          +r_w-k(v)-lambda||G_w^T grad v||^2}=0,

with lambda>=0, stated terminal/stopping data and admissibility constraints. Existence, sufficient smoothness and comparison for a general neural model are separate questions. This note uses the displayed equation conditionally.

At fixed (t,x), write g=grad v, H=Hess v and

ell_m=b_m^T g+(ell_0)_m,
K_ij=lambda(G_i^T g)^T(G_j^T g)-(1/2)tr(G_i^T H G_j).

The entire w-dependent Hamiltonian is exactly F(w)=ell^T w-w^T K w. K is symmetric. Proof: expand G_w=sum_m w_m G_m in both quadratic terms. Cross-modal covariance is retained; b_0^Tg+r_0-k(v) is independent of w.

## 2. The risk coefficient depends on future-value curvature

If H is negative semidefinite, K is positive semidefinite. Indeed, for z in R^M and G_z=sum_m z_m G_m,

z^T K z=lambda||G_z^Tg||^2-(1/2)tr(G_z^T H G_z)>=0.

Hence F is concave. This is a sufficient conditional test; arbitrary learned latent-state values need not be concave. A covariance matrix being positive definite alone is insufficient.

For scalar X, put Sigma_ij=sigma_i sigma_j^T, where G_i=sigma_i is a row. Then

K=A Sigma,       A=lambda v_x^2-(1/2)v_xx.

The effective risk coefficient combines the NDU penalty with future-value curvature. A fixed variance penalty generally changes this Hamiltonian. With wealth-like loading G_i=x sigma_i, it is x^2 A Sigma. A>0 and Sigma positive definite give strict concavity; A=0 gives a linear subproblem; A<0 and Sigma positive definite give a convex objective with a maximizing simplex vertex.

This is the useful mathematical connection to Merton's controlled allocation problem. It is not an identification of media bytes with tradable assets, nor a universal closed form for the value function.

## 3. Local global optimum, active sets and singularity

For positive-definite K and an interior solution,

w*=(1/2)K^{-1}(ell-nu*1),
nu=(1^T K^{-1}ell-2)/(1^T K^{-1}1).

This expression is admissible only when all components are positive. For a candidate support S, solve

2K_SS w_S+nu*1=ell_S,       1^T w_S=1,

set other weights to zero and require w_S>0 and ell_i-2(Kw)_i<=nu for i outside S. This bordered system can remain nonsingular when K itself is singular.

For PSD K, define eta=nu*1-(ell-2Kw*)>=0. Complementarity gives eta^T w*=0. For every feasible w,

F(w)-F(w*)=-(w-w*)^T K(w-w*)-eta^T w<=0.

This proves global optimality of the local quadratic subproblem, with no inference about global neural-training optimality.

For four resources the 15 nonempty supports are a small exact reference. Singular bordered systems must not be inverted. There is a PSD optimum with a nonsingular bordered system on a minimal positive support: if the bordered matrix is singular, a nonzero zero-sum tangent d has d^T K_SS d=0. At an interior optimum on that face, stationarity also annihilates its linear term, so F stays constant along d. Move until one positive coordinate vanishes, contradicting minimality. A singleton's bordered system is nonsingular even when its scalar K entry is zero. Thus finite support enumeration is complete in exact arithmetic. Floating-point implementations still require numerical conditioning and feasibility/residual analysis.

If a different feasible set is defined solely by w>=0 and c^T w=b, with finite c_i>0 and finite b>0, replace the normalization column/row 1 by c and the right-hand side 1 by b in the bordered equations. Strictly positive costs make this set nonempty and compact: 0<=w_i<=b/c_i. The same PSD KKT gap proof applies, with eta=nu*c-(ell-2Kw*)>=0. The minimal-support argument uses c^T d=0, and a singleton's bordered determinant is -c_i^2, so nonempty-support enumeration remains complete. At b=0 the sole feasible point is w=0 and is handled separately; zero-cost directions are not covered by this compactness claim.

If instead a cost equality or inequality is added to the original simplex, retain 1^T w=1 and include every active budget constraint in the KKT system. For c^T w<=b its multiplier must be nonnegative and complementary to the budget slack. A solver for a sole cost equality does not implement this combined feasible set. Inequality budgets cannot silently become equalities. An explicit idle action is one way to represent unspent resources.

## 4. A real generation budget supplies a shadow price

Augment X with remaining budget B satisfying dB/dt=-c^T w. Then

ell_m=(latent drift)_m^T grad_latent v-c_m v_B+(ell_0)_m.

The -c_m v_B term values the future opportunities lost by using resource now. A separate latency/energy penalty in r is an additional declared preference. Hard budget bookkeeping remains necessary; at B=0 only zero-cost or stop actions are admissible. A discrete near-terminal step also has a remaining-budget constraint that an interior formula cannot override.

An output portfolio can therefore mean allocation of inference/refinement work among processes with correlated effects on joint output quality. Final text, audio, images and video remain decoder outputs; their raw bytes are not averaged.

## 5. Consequences for training, inference and HIA

A concrete new model family may use bounded latent generation/refinement drifts b_m and loadings G_m, choose w, evolve public state, then decode. Encoders supply the initial state. If encoder, decoder, controller and value parameters are shared, derivatives must include every dependency; the completed finite joint-law dy+dp implementation supplies one relevant chain-rule component. Changes in active support can create nondifferentiability. A local KKT solution does not remove that issue.

Learning v, its gradient/Hessian and conditional innovations is a separate estimation problem. Projecting an estimated K onto the PSD cone may stabilize a numerical controller, but it changes the estimated Hamiltonian unless K was already PSD. State that approximation and test it under identical budgets against mean-value, fixed-allocation and learned-allocation baselines. The fixed-law mixture theorem does not rule out improvement when learned parameters also change candidate outputs or transitions.

For HIA, four-resource active-set enumeration, scalar implicit utility, bounded adjoint accumulation and budget accounting are plausible small native kernels. A contract should distinguish exact K, an estimated K and a modified K and return admissibility/residual observations. Current qualified HIA evidence concerns the previously tested image-head arithmetic, not this solver, whole-foundation-model differentiation, four-modal training or a GPU throughput advantage. The real tensor/device ABI, decoder state and end-to-end empirical comparison remain necessary.

## Attribution

Merton, “Optimum Consumption and Portfolio Rules in a Continuous-Time Model”, Journal of Economic Theory 3(4), 373–413 (1971), DOI10.1016/0022-0531(71)90038-X, supplies the portfolio-control background. Duffie and Epstein, Econometrica60(2), 353–394 (1992), DOI10.2307/2951600, supplies recursive stochastic-utility background. The particular cubic k and the declared Hepta model are not results about neural implementations from those articles. No empirical superiority is claimed by this algebra.

## Revision provenance

This revision preserves the original proof fc0652b9cd72d48d8591dc0d41701dfb477d7162 and addresses the sole-cost versus added-budget clarification in independent peer aadafde986b77bf092948171b47289804f726882. No historical finite-budget protocol or implementation is changed.
