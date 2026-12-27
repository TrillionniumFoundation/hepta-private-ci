# From recursive utility to cell credit and numerical margins

## Repository anchor

The frozen baseline is hepta-private-ci@26eb2d635916be55600fdd1c47cc4d07d24e2805. `codex-rs/hepta-ndu/src/recursive.rs` implements the finite scalar path
`U[k] = clip(instant[k] + discount[k] * U[k+1])`, with 1–512 events. Its multiplication uses Q32 **nearest/ties-to-even**, and addition/projection use i128. The fixed terminal outcome and input references need external authentication. The actual implementation is a deterministic path evaluator, not a stochastic FBSDE or a parameter-gradient API. Exact source hashes are in PROTOCOL.json.

The utility-to-parameter contract in `docs/learning/NDU_FBSDE_SPEC.md` correctly distinguishes U and Z from parameter gradients and requests justified unrolls, adjoints or likelihood ratios. This note supplies two bounded mathematical bridges. It does not register a new production utility profile.

## 1. Finite-state recursive-utility gradient

Fix finite state/action spaces, horizon T, parameter-independent initial distribution mu, transition kernel P and terminal utility h. The objective, reward r and aggregator F are fixed. Let the policy pi_theta(a|s) be differentiable. Define

V_t(s) = F_t(s, c_t(s), z_t(s)),
c_t(s) = sum_a pi_theta(a|s) r_t(s,a),
z_t(s) = sum_(a,s') pi_theta(a|s) P_t(s'|s,a) V_(t+1)(s').

Write q_t(s,a)=sum_(s') P_t(s'|s,a)V_(t+1)(s'), f_t=partial F/partial c and k_t=partial F/partial z. All derivatives are evaluated on the same actual parameter trajectory, not a different critic revision. Finite sums and differentiability give

g_t(s) = b_t(s) + k_t(s) sum_(s') P_pi,t(s,s') g_(t+1)(s'),

b_t(s) = sum_a partial_theta pi_theta(a|s) [f_t(s)r_t(s,a)+k_t(s)q_t(s,a)].

Here g_T=0 because h is fixed. Define alpha_0=mu and

alpha_(t+1)(s') = sum_s alpha_t(s) k_t(s) P_pi,t(s,s').

Multiplying the gradient recurrence by alpha_t and summing telescopes:

partial_theta sum_s mu(s)V_0(s) = sum_(t,s) alpha_t(s)b_t(s).

This identity is exact for this finite model. Alpha is a recursive-utility sensitivity weight; its sum need not equal one. Normalizing it as an ordinary occupancy distribution, or dropping k, changes the derivative. Nonlinear aggregators generally do not permit a single universal discount factor.

If the terminal, initial distribution, reward, environment, or aggregator explicitly depends on theta, its corresponding direct derivative must be added. Parameter-dependent transitions contribute sum_a pi sum_(s') (partial_theta P)V to partial_theta z; their direct contribution to g_t is that expression multiplied by k_t(s). Differentiable state dynamics require their own state Jacobians. Fixed clipping is differentiable away from the clipping boundary, with zero derivative strictly outside the interior; boundaries need directional/generalized analysis. This note does not silently differentiate through discrete tools, unsupported latent-state compression, or fixed-point rounding.

For a policy whose theta components belong to different cells, the component of b for each parameter group is the exact cell credit in this model. That conclusion presupposes the correct values, transition and feedback derivatives. It does not say that any cell's private prediction error estimates the global derivative.

## 2. Behavior support and an exact finite off-policy identity

Assume target pi is positive on its chosen actions and behavior beta has positive probability wherever pi does. The environment kernel and initial law are unchanged. Along a behavior trajectory define

W_t = product_(j=0..t) pi(a_j|s_j)/beta(a_j|s_j),
D_t = product_(j=0..t-1) k_j(s_j).

Then the expectation under beta of

sum_t W_t D_t [partial_theta log pi(a_t|s_t)]
       [f_t(s_t) r_t(s_t,a_t)+k_t(s_t) q_t(s_t,a_t)]

equals the gradient above. Proof: W_t changes the finite prefix measure from beta to pi; conditional expectation over the current action gives b_t, and the weighted state distribution is alpha_t. No asymptotic approximation is used.

This is a model-based identity using the correct q and recursive derivatives. An estimated critic introduces error and potentially dependence; an arbitrary observed reward cannot replace q. Missing target support invalidates the ratio. A prediction distribution is not the behavior policy. Long products may have high variance even when the identity holds. The exact enumerator checks finite expectations, not sample efficiency or unobserved real-world feedback.

The rational validation profile F(c,z)=c+beta0*z+gamma*z^2 is a declared research example. The identity also covers gamma=0. It is not presented as the repository's deployed general NDU aggregator.

## 3. Q32 recursive-utility error bound

Set S=2^32 and let c_k,d_k,U_T,L,H be the exact real values represented by accepted raw Q32 inputs; 0<=d_k<=1. Compare the production-style integer recursion with the real recursion using these identical represented inputs and identical fixed clipping bounds.

Nearest/ties-to-even multiplication has error at most 1/(2S). Addition before projection is exact in i128 for accepted input bounds. Projection onto the same interval is 1-Lipschitz. Therefore

e_T=0,  e_k <= d_k e_(k+1) + 1/(2S).

Induction yields

e_0 <= (1/(2S)) sum_(j=0..T-1) product_(k=0..j-1) d_k <= T/(2S).

For a common d_k<=rho<1 this is at most (1-rho^T)/(2S(1-rho)); no rho<1 assumption is required for the finite T bound. Intermediate utilities remain inside i64 limits; multiplication by a discount in [0,1] cannot round outside their signed range. i128 holds the sum of two i64 quantities before clipping.

For candidate A and baseline B with arithmetic envelopes E_A,E_B,

true_real_gain >= measured_Q32_gain - E_A - E_B.

Thus measured gain strictly greater than E_A+E_B establishes its positive sign **for these real arithmetic recursions**. It does not account for model bias, sampled outcomes, incomplete costs, unsupported propensity, altered objectives, or fabricated references. Those errors and governance checks remain separate. With equal horizon T, the coarse paired margin is T/S.

The bound concerns already represented inputs. Comparing to an ideal coefficient before quantization needs extra terms, for example e_k <= epsilon_c + M epsilon_d + d_k e_(k+1) + 1/(2S), when both continuation values are bounded in absolute value by M and the clipping interval is shared. Different bounds or parameter-dependent projections require additional terms.

The plasticity primitive uses toward-zero sequential multiplication, whereas this utility evaluator uses ties-to-even. Their profiles are distinct. The integer utility as a function of quantized inputs is a discrete map; the derivative of a real relaxation is not an exact derivative through rounding. Candidate utility still requires actual integer evaluation and the separately qualified adoption path.

## 4. Validation scope

PROTOCOL.json freezes the finite rational policy families, transitions, rewards, horizons, support checks, small-scale exhaustive arithmetic domain and Q32 path families before execution. Three gradient constructions are compared exactly: dual-number unroll, recursive adjoint, and full behavior-prefix enumeration. The negative controls retain the correct local b_t and replace only the alpha propagation factor by one or by the linear coefficient; they are not presented as derivatives of another complete aggregator. Zero behavior support is rejected.

One-step rounding is exhaustively checked only over the explicitly declared small domains. Longer Q32 paths and the repository's NDU-GV-001 golden are exact rational checks. The algebra above provides the general finite-horizon envelope; the finite test inventory does not prove all Rust instructions or authorize execution. No native invocation or production mutation is part of this research slice.
