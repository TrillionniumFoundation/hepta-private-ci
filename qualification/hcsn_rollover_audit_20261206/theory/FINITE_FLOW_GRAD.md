# Differentiating the exact finite-time reset flow

## Scope and complete state

The forward law is the constant-coefficient Brownian active process with fixed
lower boundary, positive reset margin g, fixed deterministic delay d>0, and an
initial active atom at x>0. Broadcast tuples are independent evaluations, not
an implicit discretization of a density. A finite active mixture is a weighted
sum of these laws. A continued population must retain its full active measure
and refractory age measure, as established in FINITE_RENEWAL.md.

The modules do not replace that full state by count, rate, boundary or call
moments. They provide differentiable observable kernels to integrate against a
declared full state. Frozen-block coefficients may change between blocks only
with explicit incoming-state transport. No claim of an exact closed-loop
network solver follows from this point-start kernel.

## 1. First-passage derivatives

Let
\[
A={-x-\mu t\over\sigma\sqrt t},\quad
B={-x+\mu t\over\sigma\sqrt t},\quad
E=e^{-2\mu x/\sigma^2},\quad W=E\Phi(B).
\]
The reflection formula is F=Phi(A)+W. Since E phi(B)=phi(A), the two Gaussian
terms share a stable exponent. The exact partials at t>0 are
\[
F_t=f,\qquad
F_x=-{2\phi(A)\over\sigma\sqrt t}-{2\mu W\over\sigma^2},
\]
\[
F_\mu=-{2xW\over\sigma^2},\qquad
F_\sigma={2x\phi(A)\over\sigma^2\sqrt t}
          +{4\mu xW\over\sigma^3}.
\]
The implementation evaluates W using erfcx where the separate exponential
would overflow. It does not subtract normal tails from one.

For the first-hit density f, logarithmic derivatives are
\[
\partial_t\log f=-{3\over2t}+{x^2\over2\sigma^2t^2}
                         -{\mu^2\over2\sigma^2},\quad
\partial_x\log f={1\over x}-{x+\mu t\over\sigma^2t},
\]
\[
\partial_\mu\log f=-{x+\mu t\over\sigma^2},\qquad
\partial_\sigma\log f=-{1\over\sigma}
                         +{(x+\mu t)^2\over\sigma^3t}.
\]
Density derivatives are f times these factors. At nonpositive time the
positive-margin first-hit CDF, density and all their derivatives extend by zero.

## 2. Why an integer number of terms does not create a derivative jump

On any neighborhood with x>=epsilon>0, sigma bounded away from zero and
infinity, and bounded drift, every mixed derivative of F(t;x) and f(t;x) as
t decreases to zero is bounded by a polynomial in 1/t times exp(-c/t), for
some c>0. The bound follows from the Gaussian exponent with a strictly
positive starting margin. Such a product tends to zero faster than any power.
Consequently their zero extension is C-infinity across t=0.

For k>=0 set t_k=t-kd and x_k=x+kg. The event count and rate are
\[
M(t)=\sum_k F(t_k;x_k),\qquad j(t)=\sum_k f(t_k;x_k).
\]
For t,d in a compact neighborhood with d>0, only finitely many terms can be
nonzero. A term crossing t=kd is flat there because x_k>0. Thus the total is
smooth in all six inputs (t,x,mu,sigma,g,d) on the admitted domain, including
integer count-transition surfaces. The code chooses how many zero-extended
terms to evaluate, but the derivative is of this mathematical finite sum,
not of ceil or a branch decision. This argument is not uniform as x or g
approaches zero, as d approaches zero, or as sigma becomes unbounded.

For any first-hit observable h equal to F or f,
\[
\partial_g\sum_k h(t_k,x_k)=\sum_k k h_x(t_k,x_k),\qquad
\partial_d\sum_k h(t_k,x_k)=-\sum_k k h_t(t_k,x_k).
\]
The other partials sum directly. With R(t)=M(t)-M(t-d),
\[
R_d=M_d(t)-M_d(t-d)+M_t(t-d).
\]
The last term is required; omitting it differentiates the wrong delay law.
Every active-mass derivative is the negative refractory-mass derivative.

## 3. Link to the endogenous boundary

ContinuousResetFlow first solves the independently qualified QVI boundary b
and differentiates it with the implicit-function theorem. It then uses
x=y-b and g=a-b. Directional derivatives therefore obey
\[
\dot x=\dot y-\dot b,\qquad \dot g=\dot a-\dot b.
\]
They combine with the six primitive derivatives above. The implementation
copies input arrays into a frozen derivative tape and reduces VJP dimensions
back to each input's original broadcast shape. All nine boundary-model inputs
and physical observation time participate.

The auxiliary output is explicitly named initial_call_excess:
\[
C(y)={\kappa\over r\beta}
       [\beta(y-b)+e^{-\beta(y-b)}-1].
\]
It is nonnegative and derived from the same state and parameters; it is not
a second freely programmable risk curve, not full U, and not a future
population expectation. Differentiation uses the same b and beta derivatives
as the financial-style value operator. It adds no independent degree of
freedom.

Public FP32 uses FP64 internal evaluation and then casts. This is a CPU
reference implementation with analytic JVP/VJP, not an accelerator benchmark
or a claim of custom-framework higher-order autodiff support. VJP currently
contracts analytic columns; this prioritizes correctness over kernel fusion.

## 4. The initial-age atom exception is real

For a unit initially refractory with fixed age alpha in [0,d), its release
time is ell=d-alpha. Just before ell the initial refractory mass is one.
At ell it becomes an active atom at g, and no future spike has yet occurred.
Thus refractory mass jumps from one to zero at ell, even though the expected
future event count has a flat zero extension through ell.

At fixed t=ell, changing d or alpha across the release surface changes that
indicator discontinuously. There is no finite classical derivative to return.
A smooth age density may admit parameter derivatives after integration with
the appropriate endpoint term, and weak measure derivatives are possible,
but neither follows by returning zero through the hard indicator. The
point-active training interface excludes initial age atoms instead of silently
softening the deterministic delay. The general forward population API retains
them explicitly.

Moving a boundary across an arbitrary incoming active distribution has its
own transport and possible atom-crossing effects. The IFT derivative of b
does not supply those missing population terms. Full-state training must
differentiate them under its declared density/atom conditions.
