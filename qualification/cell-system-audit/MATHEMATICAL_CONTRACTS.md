# Mathematical contracts for Cell differentiation, credit and RSI

These conditional derivations concern the audited design. Executed packages identify their smaller claim scopes; a fixed linear recurrence is not a general agent efficacy result.

## 1. Partitioning a computation into Cells

Take a finite population, specified event order, fixed parameters and random stream. Concatenate all Cell states, queues, scheduler position and random-stream cursor into one augmented state H. Applying the same operations in the same order defines a combined transition `H_next=F(H,x)`.

Induction on events proves identical states/messages/outputs: initial states agree; the next operation reads identical inputs and random draws and makes identical writes. Bit equality additionally requires preserving arithmetic order. An asynchronous model must include its actual scheduling/event order; communication delays cannot silently disappear.

Thus seven role labels alone do not establish greater computational expressiveness than a combined implementation capable of those operations. This is not an equivalence of resource cost, training bias, fault recovery or learned representations. Those mechanisms can improve a practical quality/cost frontier and require equal-information, equal-parameter and measured-total-work controls.

## 2. Exact recurrent credit

For a smooth reference with theta fixed throughout the trajectory and exogenous inputs,

$$h_{t+1}=F_\theta(h_t,x_t),\qquad S_t=\partial h_t/\partial\theta,$$

the chain rule gives

$$S_{t+1}=J_h(t)S_t+J_\theta(t).$$

For terminal loss `ell(h_T,theta)`, the total derivative is `S_T^T grad_h ell + partial_theta ell`. Non-diagonal Jacobian blocks include cross-Cell effects, including paths that leave a Cell and return. Discarding them changes the estimator and requires bias/efficacy measurement.

The frozen reference uses

$$A=\begin{pmatrix}1/2&3/8\\-3/8&1/2\end{pmatrix},\qquad h_{t+1}=Ah_t+\operatorname{diag}(\theta)x_t,$$

and `S_next=A*S+diag(x)`. Here `||A||_infinity=7/8`, `A^T A=(25/64)I`, and `||A||_2=5/8`. The [reference package](../cell-coupled-credit/README.md) contains the exact wrong-sign example and fixed-step decrease proof, with every observed approximation failure retained.

A scalar reward is not inherently inadequate: a correct score-function or output-sensitivity eligibility can use a scalar multiplier. The invalid shortcut is assuming an arbitrary local trace already equals the required sensitivity.

## 3. Fixed-point recurrence error

Let Q=2^24, with exactly the same represented theta/inputs and exact A. Round each complete next coordinate once, nearest ties-to-even. The local rounding residual is at most 1/(2Q). For the state and, separately, every sensitivity column,

$$E_{t+1}\le qE_t+1/(2Q),\qquad q=7/8,$$

hence

$$E_t\le q^tE_0+\frac{1-q^t}{2Q(1-q)}=q^tE_0+\frac4Q(1-q^t).$$

The executed native qualification uses zero initial error. If theta changes within a trajectory, retaining S does not automatically remain a derivative with respect to one fixed theta. Quantized inputs/coefficients introduce additional driving terms. For example,

$$|\hat\theta\hat x-\theta x|\le|\theta|\epsilon_x+|x|\epsilon_\theta+\epsilon_\theta\epsilon_x.$$

Coefficient error adds a state-dependent term. All such terms must be bounded before the geometric argument applies. A larger q retains signals longer but amplifies worst-case accumulated error. Hard clipping can enforce a range while losing useful distinctions; it is not a contraction proof.

Native S approximates the smooth model's derivative. It is not the ordinary derivative of the discontinuous rounded program. No hidden straight-through differentiation assumption is used.

## 4. A future gradient readout

This is a next-stage derivation: the current coupled kernel does not implement loss, gradient readout or optimizer. For squared terminal loss, write `e=h_(T,2)-r`, `s=S_(T,2,:)`, `g=e*s`. If `|ehat-e|<=E_h` and `||shat-s||_infinity<=E_s`, expansion gives

$$\|\hat g-g\|_\infty\le E_h\|s\|_\infty+|e|E_s+E_hE_s.$$

For `|h_(T,2)|<=8`, `|r|<=R`, `||s||_infinity<=8` and common bound E,

$$\|\hat g-g\|_\infty\le(16+R)E+E^2.$$

A native gradient multiplication rounded to Q24 adds its own 1/(2Q) error; target quantization adds another declared term. A coordinate's sign is guaranteed only if its true magnitude exceeds the complete error bound. Near-zero gradients need special care even when state arithmetic is correct.

For the two-parameter vector, `||delta_g||_2<=sqrt(2)||delta_g||_infinity`, so

$$g^\top\hat g\ge\|g\|_2(\|g\|_2-\|\delta_g\|_2).$$

Coordinate sign errors and full-update ascent remain different endpoints. For the fixed linear model, the Hessian is exactly `s*s^T`, giving

$$L(\theta-\eta\hat g)-L(\theta)=-\eta g^\top\hat g+\frac{\eta^2}{2}(s^\top\hat g)^2.$$

If `||delta_g||_2<=epsilon*||g||_2`, epsilon<1, and `L_s=||s||_2^2`, a sufficient strict-decrease condition is

$$0<\eta<\frac{2(1-\epsilon)}{L_s(1+\epsilon)^2}.$$

At epsilon=0 this recovers eta<2/L_s. The existing `L_s<=64/9` bound justifies eta=1/4 for exact nonzero gradients, not arbitrary noisy ones. An unprojected decrease guarantee also does not ensure theta stays in the kernel's admitted interval; a future learner must enforce feasibility or separately specify a projected update.

## 5. Native probabilities and complete action ranking

For a fixed represented head, raw-input host logit z and native raw accumulator `zhat=A/Q^2` satisfy

$$|\hat z-z|\le B=\sum_i|\theta_i|\,|\hat x_i-x_i|\le\sum_i|\theta_i|/(2Q),$$

with exactly represented bias. The real sigmoid has derivative at most 1/4, so `|phat-p|<=B/4`. Floating sigmoid/reduction error remains a separate implementation allowance; this is not a complete floating-point proof.

Using rounded display logit L/Q instead adds at most 1/(2Q) and can turn a tiny positive margin into a tie. The provider must bind the actual logit choice to its numeric identity.

The binary goal/outcome controller uses

$$V_a(p)=(1-p)q_{a,0}+p q_{a,1},\qquad q_{a,i}\in[0,1].$$

Therefore `|V_a(phat)-V_a(p)|<=|phat-p|`; two action values' difference can change by at most twice that error. A strictly larger host action-value margin guarantees preserved ordering. Head class agreement alone does not. This assumes PRED probabilities are unchanged; replacing or quantizing PRED requires adding their errors.

## 6. A finite RSI estimand

Freeze improvers I0/I1, inner compute/tool budget B, target protocol, cost convention and disjoint outer target families. Let `U(I,tau)` be a preregistered bounded net-quality measure of the target produced by I on family tau. Hard feasibility is checked separately and cannot be purchased by a higher score. Compare

$$\Delta=\mathbb E_\tau[U(I1,\tau)-U(I0,\tau)].$$

Improvers receive equal task information, tools and total inner budget. Search, compilation, failures, rejected candidates and evaluation count, not only final training. Outer outcomes cannot be used to tune the candidate before this frozen comparison.

For one conservative finite test, normalize U to [0,1] by a fixed rule and take m independent target-family clusters. Paired differences are in [-1,1]; Hoeffding yields the one-sided lower bound

$$\Delta\ge\bar D-\sqrt{2\log(1/\alpha)/m}$$

with probability at least 1-alpha under those independence assumptions. Correlated episodes within a family do not become independent clusters through a larger row count. For K preregistered candidates, alpha/K gives a simple union-bound adjustment. This is not an optimal sample-size claim; other valid procedures may be more efficient.

After actual adoption, the next generation must again improve fresh outer targets against an appropriate frozen improver control. Adaptive use of prior results requires fresh data and valid conditional evaluation; an alpha counter alone does not justify optional stopping. Repeated positive results support bounded recursive improvement in those environments and budgets, not unlimited growth or dominance over every agent architecture.

The current 16-case consumption checks are engineering qualifications. They do not instantiate this outer comparison and are not relabeled as RSI samples.
