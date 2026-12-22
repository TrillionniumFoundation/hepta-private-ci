# Complete finite-tree NDU gradients and an integer-output route

## Result

A finite recursive NDU graph has a complete shared-parameter reverse rule containing both continuation-value and conditional-probability paths. The supplied executable core implements these paths, including raw-weight normalization, fixed coverage floors, softmax centering, shared nodes, and the external average over dataset roots. Independent exact and numerical calculations detect omission of either path.

A second result gives a path-score estimator for a fixed-support stochastic output kernel, with a finite-budget magnitude bound and an explicit bias bound when conditional values are approximated. This is a useful route to optimizing actual serialized outputs without inventing a codec derivative. It does not make the current R3 shadow objective equal to the serialized objective.

The executable native connection is a separate, source-only finite joint-catalogue decoder using the real original NeuralMedia initializer, policy, flow, four heads, feedback and codecs. Its full-byte support is independent of the trainable parameters. It has not been run, admitted, populated with a new catalogue, or used to change a frozen study.

Reference: published finite-budget proof ff91bf0378059ce39be377721ef6d3e8669b5903. The actual cubic and STOP convention are retained throughout this supplement.

## 1. Problem and differentiability domain

Fix a finite acyclic graph of public information states and terminal marks. A continuing edge consumes positive budget; its maximum path depth is B. At node n, the joint conditional kernel p_ni(theta) covers controls, correlated output/innovation marks and successor public states together. It is not an assumption of independent modality marginals.

All occurrences use one common parameter vector theta. This vector may include the actual encoder, controller, flow and decoder parameters. The initial encoder state and subsequent observable-history updates may depend on theta. Their derivatives must be included in the local primitive laws and terminal values; branches do not receive separate private parameter copies.

On an open parameter neighbourhood assume:
1. the finite support and the declared public-information partition are fixed;
2. local normalized probabilities and terminal/state maps are differentiable;
3. every successor utility/value is in [0,1];
4. each control is measurable with respect to the public history available before its innovation, and targets enter training utility rather than controller inputs;
5. every conditional law uses the actual information state or a proved sufficient compressed state;
6. the external root weights are fixed and sum to one.

These conditions are substantive. The source graph can check topology and declared key consistency, but cannot infer encoder sufficiency or prove that an arbitrary caller's data preparation was target-free. For a finite public-history model, the complete visible history itself supplies an adapted state. A private simulator state does not automatically qualify as public information.

For a decision node,
mu=sum_i p_i y_i,
v=sum_i p_i(y_i-mu)^2,
h(U)=mu-v/4,
h(u)=9u/8+u^3/64.
A successor y_i is either the next decision value or its specified terminal payoff. A STOP mark is inside its current node operator; a terminal graph boundary receives no extra inverse.

The eight-root objective is J(theta)=sum_r U_r(theta)/8. It is not a newly inserted NDU stage over the dataset. Equal public roots may share one graph node and receive their combined external weight, but the shared parameter constraint remains.

No Bellman maximization is differentiated here. A shared neural policy is generally a nonrectangular family. A gradient of its common objective is not a proof of unrestricted Bellman optimality.

## 2. Exact local differential

Let kappa=1/4, m2=sum_i p_i y_i^2, and C=mu-kappa(m2-mu^2).
Then
dmu=sum_i p_i dy_i + sum_i y_i dp_i,
dm2=sum_i 2p_i y_i dy_i + sum_i y_i^2 dp_i.

Hence

dU = [sum_i A_i dy_i + sum_i B_i dp_i] / h'(U),

A_i=p_i[1-2kappa(y_i-mu)],
B_i=(1+2kappa mu)y_i-kappa y_i^2,
h'(U)=9/8+3U^2/64.

This follows by the ordinary differential of the polynomial C and the inverse function theorem; h' is strictly positive. It includes every dy and dp dependency of the declared finite graph.

On the simplex, sum_i dp_i=0, so adding a common baseline to B_i does not affect the probability differential. A convenient centered form is

B_i - E_p B =
(y_i-mu) - kappa[(y_i-mu)^2-v].

The variance term is essential. Replacing this centered quantity by terminal reward or by y_i-mu alone is a different gradient.

On the value cube, A_i>=p_i/2, sum_i A_i=1 and h'>=9/8. These facts give the previous monotonicity and local 8/9 value stability. They do not eliminate the probability term.

### Raw weights and public conditional mixing

If p_i=w_i/W, W=sum_i w_i>0, then
dp_i=(dw_i-p_i dW)/W,
and the raw-weight cotangent is

dU/dw_i = (B_i-E_p B)/(W h'(U)).

This formula must be used for public-class conditional laws. If a fixed visible class g contains underlying joint masses m_j, its parent mass is M_g=sum_{j in g}m_j and its internal weights normalize to m_j/M_g. Both M_g at the parent and the normalizer M_g inside the child depend on theta. Holding either contribution fixed loses a genuine gradient path. A common scaling of all original masses must leave the conditional objective unchanged.

If hidden histories need a theta-dependent posterior, its derivative belongs in this normalization as well. Choosing a separate hidden-state policy instead would alter the information problem.

### Softmax and coverage floors

For r_i=softmax(z)_i,
dr_i=r_i(dz_i-sum_j r_j dz_j).

For an unconstrained softmax law, the logit cotangent is
r_i(B_i-E_r B)/h'(U).

For constant coverage floors rho_i with alpha=1-sum_i rho_i and
q_i=rho_i+alpha r_i,
the local moments A,B,U must be evaluated under q, while the logit derivative is

dU/dz_i = alpha r_i [B_i-E_r B]/h'(U).

The centering distribution in this final expression is r, not q. The coverage scale alpha is not optional. For five uniform floors 1/16, alpha=11/16.

If floors, temperature, allocation maps or other kernel parameters are trainable, their additional derivative paths are required. The implemented profile treats floors as constants.

## 3. Reverse graph rule and complete shared gradient

Let lambda_n=dJ/dU_n. Initialize it with each external-root weight (1/8 for the eight actual contexts), adding weights if the same root node occurs more than once.

At each node, in reverse topological order:
- add lambda_n A_ni/h'(U_n) to each successor-value adjoint;
- send lambda_n B_ni/h'(U_n) through the actual normalized probability map;
- equivalently use the raw-weight or coverage-softmax cotangents above;
- continue through terminal utility, costs, latent flow and encoder primitives;
- sum all contributions to every reused node and parameter leaf.

Proof: process one node using the local differential. Every first-order perturbation of that node is the displayed sum. Reverse topological substitution exhausts the finite graph, while summing incoming adjoints accounts for every parent. No term is discarded and no independent parameter is introduced. This proves the rule by finite induction.

For a real encoder z_r=E_psi(x_r), its contribution includes
sum_r (1/8) [D_psi E_psi(x_r)]^T grad_z U_r,
plus any later encoder uses or parameter-dependent beliefs. This equation only becomes an actual encoder VJP when the native encoder graph or its verified VJP is present.

The JS core returns full primitive cotangents. Its dense sharedGradient helper accepts explicitly supplied Jacobians for bounded fixtures; that API does not authenticate a Jacobian's origin. The native adapter retains actual tensors so existing autograd can perform the real shared VJP without a dense Jacobian.

## 4. Fixed-support likelihood-ratio rule

Suppose every conditional probability is positive on a parameter-independent finite support. Let
s_ni=grad_theta log p_ni(theta)
be its total derivative at the public state. It includes dependencies through that state's latent representation. For a joint action/output kernel p(a,c)=pi(a)K(c|a), s=grad log pi+grad log K. Decoder and encoder contributions are therefore present, not only action-policy credit.

Define
R_ni=[1-(y_ni-mu_n)/2]/h'(U_n),
D_ni=[B_ni-E_p B_n]/h'(U_n).

For a sampled path n_0,i_0,n_1,i_1,..., let Z_0=1 and
Z_{t+1}=Z_t R_{n_t i_t}.

A single path estimator is

G_hat =
sum_{visited nonterminal n_t} Z_t D_{n_t i_t} s_{n_t i_t}
+ Z_terminal grad_theta G_terminal.

For an externally sampled root r with probability omega_r, the estimator above is already for the global externally averaged objective. Alternatively enumerate all roots and weight each root's independent estimator by omega_r exactly once.

**Proof.** In the unrolled graph, the value adjoint along a prefix is the product of p_ni R_ni. Its ordinary sampling probability is the product of p_ni. Their ratio is Z. At a node,
E[D_i s_i]=sum_i (B_i-E B) grad p_i / h',
which is exactly the probability differential. The leaf term has the corresponding adjoint ratio. Summing over all finite paths proves E[G_hat]=grad J. Shared nodes are handled by summing their incoming path contributions; the same argument holds after a correct public-state DAG coalescing.

This is not ordinary terminal-reward REINFORCE. Each level uses its own conditional mean, variance, inverse derivative and risk multiplier. The exact conditional continuation values are part of the theorem.

When implementing a score-gradient loss, these currently evaluated coefficients are held fixed during that first-order VJP. Differentiating the coefficient-times-log-probability expression again would add unintended terms. Holding such analytically derived first-order cotangents fixed is distinct from assigning a fictitious derivative to an integer codec. Full exact enumeration can instead backpropagate the actual recursive objective directly, as the native adapter does.

A learned or Monte Carlo critic substituted into D and Z generally introduces bias. Independent samples do not, by themselves, remove bias through inverse h or products of conditional estimates. The supplied path expectation routine enumerates the full finite support using its actual computed conditional values; it makes no learned-critic unbiasedness claim.

## 5. Finite-budget score and critic-error bounds

The value cube gives
1/2 <= 1-(y_i-mu)/2 <= 3/2,
9/8 <= h'(U) <= 75/64.
Thus 0<R_i<=4/3.

The function B_i=(1+mu/2)y_i-y_i^2/4 ranges over an interval of length at most 5/4 for fixed mu. Therefore |D_i|<=10/9.

If the total local score norm is bounded by S and the terminal derivative norm by G, then every path of depth at most B obeys

||G_hat|| <= (10/9) S sum_{t=0}^{B-1}(4/3)^t + (4/3)^B G.

For actual fixed candidate bytes and parameter-independent exact fees, G=0: the codec payoff is a constant of its category. At budget B=2 this is (70/27)S. A finite score bound is an explicit hypothesis, not a measured property of the 744M-parameter encoder.

For a coverage-softmax law, if every logit gradient has norm at most L, then
grad log q_i=(alpha r_i/q_i)(grad z_i-E_r grad z)
and alpha r_i/q_i<=1, so its score norm is at most 2L. Joint action/decoder score bounds add. This offers a way to obtain S from an actually justified logit-Jacobian bound.

With independent trajectories and a fixed exact-value oracle, the second moment is bounded by the square of the displayed magnitude, yielding the usual sample-mean variance bound. A fixed-sample coordinate concentration bound may be used only with its stated independence and boundedness assumptions. This delivery does not invent a sequential stopping rule or claim native sampling was performed.

### Explicit conditional-value approximation bias

Assume at each visited node that true and approximate successor vectors y and yhat are in the cube and differ by at most epsilon, while p and its total score are unchanged. Recompute Uhat=h^-1(C_p(yhat)) consistently.

The previous finite proof gives |U-Uhat|<=8epsilon/9. The nonnegative Jacobian row sum of B_i is 1+mu/2<=3/2, so
|B_i(y)-B_i(yhat)|<=3epsilon/2
and the centered numerator changes by at most 3epsilon.

Since h''<=3/32 on the cube,
|1/h'(U)-1/h'(Uhat)|<=16epsilon/243.

Consequently
|R_i-Rhat_i| <= (80/81)epsilon,
|D_i-Dhat_i| <= (668/243)epsilon.

Let b=4/3, a=10/9, L_R=80/81 and L_D=668/243. A product telescope yields
|Z_t-Zhat_t|<=t b^(t-1) L_R epsilon.
For a pure fixed-output likelihood gradient (G=0),

||E[Ghat_critic]-grad J||
 <= S epsilon sum_{t=0}^{B-1}
       [b^t L_D + t b^(t-1) L_R a].

At budget two, the coefficient is exactly 5476/729.
This is a quantitative bias envelope conditional on a uniform bounded critic error, not a claim that the present model already satisfies that error. If smooth terminal derivatives are included, add B b^(B-1)L_R G epsilon when those derivatives themselves are exact.

The bound suggests a principled next optimization step: bound the conditional-value error, then combine this bias envelope with a justified stochastic-gradient sampling error. It does not permit accepting an update because an unqualified critic predicts improvement. Final candidate acceptance must still use the declared true output objective and feasibility constraints.

## 6. Strict counterexamples and executed reference checks

### Omitted probability or value path

The prior exact fixture has
p=(1/2,1/2),
y=(227/512,355/512),
U=1/2,
h'(U)=291/256.

For dy=(1,-2), dp=(-1,1):
value contribution = -104/291,
probability contribution = 64/291,
complete derivative = -40/291.

Dropping dp gives the wrong -104/291. Dropping dy gives the wrong 64/291. Dropping the inverse derivative is also different. This is exact rational arithmetic.

### A nested shared-parameter example

Set a=227/512, b=355/512, delta=1/16 and c=h(a)+delta^2/4.
The child has equal base probabilities and outcomes c-delta,c+delta, so its value is exactly a. The root mixes a,b equally, so its value is exactly 1/2.

For a shared scalar t:
child probabilities=(1/2-t,1/2+t),
child terminal slopes=(1/3,-2/5),
root probabilities=(1/2+2t,1/2-2t),
right terminal slope=3/7.

The complete derivative at t=0 is

-1295820712 / 5873027475.

The checker derives it by exact local differentials at both rational inverse points. The implementation agrees numerically. Centered differences at 2^-8,2^-12,2^-16,2^-20 are enclosed using an independent 104-bit rational inverse grid; every finite comparison is retained. Their checked finite tolerances are not misrepresented as a uniform third-derivative theorem.

### Coverage centering

Take r=(1/2,1/8,1/8,1/8,1/8), rho_i=1/16,
q=rho+(11/16)r and y=(0,1/4,1/2,3/4,1).
The correct CE-logit gradient sums to zero under a common logit shift. Centering the same expression using E_q B instead of E_r B produces a nonzero sum. Omitting the factor 11/16 also changes the derivative. The complete exact rational vectors are in the result.

### Conditional normalization

For unnormalized weights (1,2), multiplying both by a common parameter must leave the law invariant. The full normalized-weight rule gives zero. Differentiating them as though they were already independent probabilities gives a nonzero derivative. The executable partition fixture additionally links group masses at the parent and normalized child laws.

### Integer-output straight-through

For deterministic nearest-integer utility Q(theta), theta=1/4 has a neighbourhood with Q=0. Its true local derivative is zero. Assigning dQ/dtheta=1 and applying the inverse cubic gives 8/9. At the rounding threshold the classical derivative need not exist. A straight-through proposal may be useful numerically, but it is not the derivative of that deterministic integer objective.

### Executed comparisons

The complete JS checker ran 1,501 assertions, including 14 forward/reverse cases and 420 fully enumerated paths. It used:
- reverse graph accumulation;
- independent dual forward differentiation, using second moments and a Newton inverse;
- complete path-score expectation;
- centered parameter differences at three fixed steps;
- exact rational point derivatives and inverse intervals.

Maximum observed reverse/independent-dual difference: 1.3877787807814457e-16.
Maximum reverse/complete-score difference: 8.847089727481716e-17.
Maximum centered-difference discrepancy over all fixed steps: 8.742032320263604e-8.

These are finite functional results. They are not a model-quality experiment, native kernel qualification, proof of arbitrary supplied Jacobians, or a global optimizer result.

## 7. What the existing R3 source does

The actual r3_proxy_context source in 27a83e4f1de683f6315143cc554983ebfd31b722:
- calls the real policy for byte replay but builds objective weights as constants from accepted fine64_q masses;
- fixes allocation words and byte feedback;
- fixes public classes;
- uses terminal=a_Q32+(soft-soft.detach());
- preserves the external /8 average.

The existing encoder split diagnostic correctly propagates that graph to three real provider parameter leaves. It does not supply the omitted dp paths or remove value anchoring. Its corrected receiver and native-profile work remain valid in that scope; none is overwritten here.

The original fine64/Hamilton/argmax/deterministic-codec objective is not a differentiable real-kernel model merely because the underlying neural network contains differentiable layers. On cells where all hard choices, serialized outputs and represented probability counts are fixed, that literal objective is locally constant. At boundaries it may jump. Binary32 parameter words themselves also form a discrete space.

This observation does not prove that better checkpoints do not exist. Finite parameter changes can cross cells, and validated candidate search can improve the exact objective. It means a smooth shadow gradient cannot be relabeled as its classical exact derivative.

There are two honest routes:
- keep the old discrete criterion and optimize it by explicitly evaluated finite changes/search, retaining all actual acceptance gates; or
- preregister a differentiable stochastic output law whose actual integer categories have a known score, then optimize its declared expected recursive objective.

The new native adapter supplies a bounded starting point for the second route, not a retroactive reinterpretation of the first.

## 8. Minimal real-generator implementation and remaining distance

The source-only adapter binds original NeuralMedia/model, codecs, joint NDU and the allocation interface. It calls the actual initializer, policy, control/flow, four heads and byte-derived feedback. It defines four fixed interior simultaneous allocations and two preregistered joint full-byte outputs per allocation.

The action distribution remains a smooth covered neural policy. Actual head outputs score all four components of each joint candidate; a joint categorical softmax provides a parameter-dependent integer-output law with fixed support. The full finite tree is enumerated, and actual decoded Q32 terminal utilities enter the original recursive operator directly. There is no value-anchor substitution.

Public histories include visible original inputs, chosen allocations and emitted bytes. They exclude future marks, targets and theta-dependent latent fingerprints. Shared theta still changes later latent states and probabilities through the actual flow, so both policy and decoder paths return to the common parameters and retained encoder graph.

One/two decisions give 1/9 decision nodes, 9/81 joint edges and 9/73 terminal paths. Eight roots continue to receive /8. The complete catalogue must be fixed from public inputs before targets are exposed, and every payoff must satisfy the cube gate; failing outcomes cannot be pruned by target quality.

This decoder is deliberately a new finite-support family. Its catalogue restriction does not solve unrestricted generation. A full learned joint output density, actual CPU/Colab execution, catalogue provenance, genuine encoder VJPs, arithmetic fidelity, constraints and same-budget strong baselines still need qualification. The native Python source here has not been compiled or executed.

The numerical reverse rule and finite likelihood theorem remove a method-definition blocker. They do not close the project's full training, inference, multimodal-quality or global optimality blockers.
