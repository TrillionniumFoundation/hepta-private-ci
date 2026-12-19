# 固定支持的 Reset 联合概率律与生成效用梯度

这份推导解决此前线性 rN+qV 解析梯度与一般下游 decoder 效用之间的接口缺口。
它给出精确联合状态采样、概率律梯度及自动微分接法；尚未替换原训练 Core，
也尚未产生新的多模态质量实验。实现是 NumPy/F64 参考，不是 HIA/GPU 后端。

## 1. Model and joint density

Within one interval fix b>0, v<b, sigma>0, t>0 and let

\[
X_s=v+\mu s+\sigma W_s,\quad M_t=\sup_{s\le t}X_s,\quad
N=\max(0,\lfloor M_t/b\rfloor),\quad V=X_t-bN.
\]

This is repeated instantaneous reset, including negative initial voltages. It
differs from the trained Core's interval-end soft write. Replacing that Core
requires new training and quality evidence; the existing frozen checkpoint
diagnosis never applied such a replacement.

Use the fixed-support coordinate U=b-V>0. Write s²=sigma²*t,
d_n=(n+1)b-v, and let phi_s denote the centered normal density of variance s².
Relative to counting measure times du, for n=0 or 0<u<b,

\[
p_n(u)=\phi_s(d_n-u-\mu t)(1-e^{-2d_nu/s^2}).
\]

For n>=1,u>b, put d_0=nb-v; then

\[
p_n(u)=\phi_s(d_n-u-\mu t)e^{-2d_0(u-b)/s^2}
 (1-e^{-2b(u+d_0)/s^2}).
\]

Derivation: N=n restricts the unreset maximum to [nb,(n+1)b), with only the
upper bound for n=0. Subtract the two reflected/killed endpoint densities;
the lower killed density is zero when the endpoint exceeds nb. The formulas
keep the original drift and count/voltage dependence. They agree at u=b,
but the barrier derivative generally has a kink there for n>0. The reference
implementation rejects that measure-zero derivative point.

## 2. Moving-support variance obstruction

Let a=b-v>0. Denote the terminal-voltage density by rho_0(y), so
rho_0(b-u)=p_0(u) in the gap notation of section 1. As u decreases to zero,

\[
\rho_0(b-u)=C u+O(u^2),\qquad
C=\frac{2a}{s^2}\phi_s(a-\mu t)>0.
\]

At fixed terminal voltage y, differentiating rho_0(b;b)=0 gives
partial_b|y rho_0(b-u)=C+O(u). Consequently

\[
\int_{b-\epsilon}^b(\partial_b\log\rho_0(y))^2\rho_0(y)\,dy=\infty.
\]

The raw fixed-voltage barrier score has infinite second moment. A
likelihood-ratio estimator whose multiplier does not vanish at that boundary
inherits the obstruction. This is not a claim about every possible estimator:
a tailored boundary control variate can cancel the singularity. A count-dependent
baseline is not automatically valid because its score expectation need not vanish.

At fixed u, partial_b|u p=partial_b|y p+partial_y p=O(u). The no-reset
score has the finite limit 1/a-(a-mu*t)/s². The 1/u term cancels by changing
coordinates, without clipping gradients or changing the physical law.

## 3. Stable scores and finite moments

Both branches have

\[
\log p_n=-\tfrac12\log(2\pi s^2)-\tfrac{z^2}{2s^2}-c+
 \log(1-e^{-k}),\qquad z=d_n-u-\mu t.
\]

In the first branch c=0,k=2*d_n*u/s². In the second,
c=2*(nb-v)*(u-b)/s² and k=2*b*(u+nb-v)/s². Therefore

\[
D\log p_n=D\log\phi_s(z)-Dc+\frac{k}{e^k-1}D\log k.
\]

The code uses -expm1(-k) and k*exp(-k)/(-expm1(-k)), without subtracting
nearly equal densities or constructing overflowing exp(k) or 1/k.
The five score coordinates hold (N,U) fixed. The diagnostic fixed-voltage
barrier score adds partial_u log p to the fixed-gap barrier score.

**Finite-moment proposition.** On every compact subset of the open physical
parameter domain above, every fixed-gap score has all finite polynomial
moments, uniformly on that compact set.

Proof: 0<k/(exp(k)-1)<=1. In the first branch d_n>=b-v is uniformly
positive. In the second, b and u+nb-v are uniformly positive. Thus D log k
has no denominator singularity at u=0. The displayed formula bounds each
score by C*(1+n+u)^2. Gaussian endpoints and Brownian maxima have uniform
sub-Gaussian tails, while N<=max(M_t,0)/b and
U<=b+abs(X_t)+max(M_t,0). These inequalities give every required polynomial
moment. Continuity of the density at u=b cancels the two interface terms
when differentiating its integral; the undefined single-point derivative
has zero probability.

Bounded utilities with bounded payoff derivatives therefore admit
finite-variance score estimators on such parameter sets. Unbounded utilities
require their corresponding exponential moments; linear rN+qV has them
by Gaussian tails. These uniform bounds do not extend to sigma=0, t=0,
or v=b. They do not enclose F64 evaluation error.

## 4. Exact endpoint/maximum sampling

For independent Z~Normal(0,1) and E~Exp(1), set

\[
X=v+\mu t+\sigma\sqrt t\,Z,\qquad
M=\frac{v+X+\sqrt{(X-v)^2+2\sigma^2tE}}2.
\]

Conditionally on X, drift cancels from the bridge, and
P(M>m|X)=exp(-2*(m-v)*(m-X)/(sigma²*t)) for m>=max(v,X).
Inversion gives the formula. Compute N,V,U as in section 1, with no Euler
grid, count truncation, or independence between N and V. Exact describes the
continuous-path probability law; finite-precision RNG/evaluation still apply.

For delta=X-v<0, compute the maximum offset using
s²*E/(sqrt(delta²+2*s²*E)-delta), avoiding cancellation. Domain loss is an
explicit error, never silent clipping or resampling. The implementation uses the algebraically equivalent scaled form
(radicand/radical)/(2*(1-delta/radical)), checks intermediate finiteness, and
uses half-delta plus half-radical on the positive branch. This avoids overflow
of radical-delta or delta+radical. The sampled floor is not the law-gradient API.
The divergent fixed-voltage diagnostic is optional; it is not computed on the
production score path, including for representable subnormal positive gaps.

Primary reference: Martin Haugh, Simulating Stochastic Differential Equations,
Columbia IEOR E4703, slides 28–29, equation (23):
https://www.columbia.edu/~mh2078/MonteCarlo/MCS_SDEs_MasterSlides.pdf .
The reference describes locally frozen bridge interpolation for general SDEs;
for the globally frozen interval here, that bridge law is exact. The gap-density,
boundary-variance argument and gradient interface are derived here for the
explicitly stated model.

## 5. Downstream entropic utility and automatic differentiation

For R_theta(N,U)=utility(decoder_theta(N,b-U),context), define

\[
J_\eta=-\eta^{-1}\log E_{p_\theta}[e^{-\eta R_\theta}],\qquad
S_\theta=D_\theta\log p_\theta(N,U).
\]

All partial payoff derivatives hold (N,U) fixed; in particular D_b V=1.
Under the integrability conditions above,

\[
D_\theta J_\eta=\frac{E[hD_\theta R_\theta+k_R S_\theta]}{E[h]},\quad
h=e^{-\eta(R_\theta-c)},\quad k_R=\frac{1-h}{\eta}.
\]

Here c is a deterministic scalar baseline, or one fixed by information before
the sampled interval. Differentiate the partition function and use E[S]=0
to obtain the formula. At eta=0 its continuous limit is E[D R+(R-c)S].
Using -expm1(-eta*(R-c))/eta avoids a near-zero subtraction. A baseline
fitted to these same samples requires a separate control-variate argument.

If R lies in [c,c+D], then h lies in [exp(-eta*D),1] and 0<=k_R<=D.
Even the empirical denominator has that positive lower bound. Combined with
finite score moments and bounded payoff derivatives, this yields finite
moments of the ratio estimator. It does not make positive-risk ratios
finite-sample unbiased. The implementation reports a consistent ratio
estimate and an IID delta-method standard error, not a rigorous confidence
bound. At eta=0 the sample mean is unbiased under the stated assumptions,
apart from finite-precision/RNG approximation.

An automatic-differentiation integration is:

1. Compute the five physical parameters from encoder/context/current state.
2. Draw and detach (N,U) using detached physical parameters.
3. Reconstruct V=b-U with the trainable barrier. Evaluate the decoder utility
   and log p_theta(N,U); the latter's VJP is the five-coordinate score.
4. Detach h, k_R and their empirical mean for this backward pass, then
   differentiate mean(h*R+k_R*log_p)/mean(h). This gives the empirical
   payoff-plus-law gradient. Report the empirical entropic utility as the
   forward scalar using a value/gradient attachment.
5. Propagate scores through the encoder/Core parameter Jacobian. Do not also
   backpropagate through the sampled floor or through the detached weights.

This defines a general downstream gradient interface, not a semantic-quality
improvement guarantee. If eta is learned, its separate derivative is needed,
as already derived in JOINT_LAW_VJP_ZH.md.

For several cells, conditional log densities may be summed if their innovations
are conditionally independent given parent states and controls. Shared context
and the downstream decoder can still couple outputs. Hold all random (N,U)
coordinates fixed and differentiate deterministic conditional-state dependencies.
Arbitrarily correlated Brownian innovations require a joint kernel; multiplying
scalar kernels changes that model. Conditional factorization avoids enumerating
all count combinations, but retains sampling/decoder cost and variance.

## 6. Evidence boundary

The derivation specifies nonlinear downstream law gradients, resolves the
moving-boundary score's second-moment obstruction, and supplies joint sampling
without a time-grid approximation. The prospective verification checks density,
scores, boundary behavior, quadrature versus the frozen eight-coordinate VJP,
and sampling diagnostics. Its analytic nonlinear test payoff is not a trained
multimodal decoder. HIA lowering, stochastic-Core training, OOD semantic quality
and full deployment-budget control remain separate requirements.

At source freeze the local execution environment and H remote reads are
unavailable. No numerical result for this new interface is claimed until a
recorded execution and independent inspection actually occur.
