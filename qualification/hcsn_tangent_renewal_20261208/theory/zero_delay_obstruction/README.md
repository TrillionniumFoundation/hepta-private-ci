# A finite-time obstruction to universal continuous zero-delay population flow

## Result

The instantaneous-feedback guarded continuum cannot have a nonnegative
classical solution with continuous finite absorption flux for **every**
admissible initial law. The exact example below admits no such solution on
the entire interval [0,1/100]. The contradiction is analytic; no numerical
PDE time stepping or smoothing of a singular event is used.

This changes the status of the universal claim from "not yet proved" to
"false in the stated solution class." It does not show that the frozen audio
initial law fails, identify a singular time or jump size, or rule out a suitably
defined discontinuous physical/weak continuation.

The candidate argument was proposed by root and independently derived and
checked by the theory agent, including both boundary terms, the reflected
diffusion comparison, and initial compatibility. The logit guard and upper
reflection calculations below belong to this particular model; no theorem for
a different neuronal model is substituted for the proof.

## 1. Exact model and initial conditions

Use one population with

\[
D=\tau=w=1,\quad \ell=-1,\quad u=1,
\quad a=3/2,\quad L=2,\quad d=1,
\quad \delta=0,
\]

\[
q(0)=0,\quad b(0)=0,\quad
b(t)=\tanh(q(t)/2),\qquad
\dot q(t)=1-b(t)+J(t).
\tag{Z1}
\]

The controller baseline is 1; it is distinct from the initial physical
boundary 0. The number ell=-1 is a **guard endpoint**, not an additional
reflecting particle boundary. Active particles are absorbed at b(t) and
reflected at the fixed upper endpoint L=2.

The active density equation and boundary conditions are

\[
p_t=p_{yy}+J(t-d)\delta_a,
\quad b(t)<y<L,
\quad p(t,b(t))=0,\quad p_y(t,L)=0,
\quad J(t)=p_y(t,b(t)+).
\tag{Z2}
\]

Let the flux history on [-1,0] be identically zero, and let all initial mass
be active. Put

\[
\epsilon=T=1/100.
\]

The original proposed density is

\[
p_0(y)={30y^2(\epsilon-y)^2\over\epsilon^5}
          {\bf1}_{[0,\epsilon]}(y).
\tag{Z3}
\]

It has mass one, mean epsilon/2, and zero value and first derivative at both
support endpoints. In particular J(0)=0 is compatible with its history. It is
C1, but its second derivative at zero is nonzero. It is admissible for the
usual positive-time classical solution class with continuous initial flux;
one should not claim that it satisfies every second-order corner condition.

For an exact rational **C2-compatible witness**, replace only the initial
profile by

\[
\widetilde p_0(y)={140y^3(\epsilon-y)^3\over\epsilon^7}
          {\bf1}_{[0,\epsilon]}(y).
\tag{Z4}
\]

This profile still has mass one and mean epsilon/2. Its value, first derivative,
and second derivative vanish at both endpoints. It is globally C2 and has a
Lipschitz second derivative. At the initial absorbing corner it satisfies

\[
D\widetilde p_0''(0)+\dot b(0)\widetilde p_0'(0)=0,
\qquad \dot b(0)=1/2.
\]

At L the profile and its derivatives are zero. Thus the obstruction is not
merely a failure to impose the usual second-order initial corner compatibility.
All subsequent estimates apply identically to (Z3) and (Z4).

In fact, the proof only needs mass one, support in [0,epsilon], and initial
mean at most epsilon. A nonnegative normalized C-infinity bump supported in
[epsilon/4,3epsilon/4] also works. That version is identically zero near the
absorbing endpoint and satisfies corner compatibility to every order. No
claim depends on the polynomial profile having support all the way to zero.

## 2. Assumed solution class

Suppose for contradiction that a solution exists on [0,T] with nonnegative p,
the boundary traces in (Z2), continuous finite J, and q,b continuously
differentiable. Require p to solve the heat equation classically for positive
time in the moving active interval, to be continuous up to its absorbing
boundary, and to have the integrability and boundary derivatives needed for
the mass and first-moment identities below. On this finite interval these are
the standard properties of a classical solution. The initial trace is (Z3) or
(Z4); the latter also admits the stronger corner convention just discussed.

The initial history and T<d imply **no reinjection at any time in [0,T]**.
The reset position remains legal, but no particle that fires in this interval
can return before T. Thus positive refractory time does not by itself stop
this first-wave obstruction.

## 3. Mass and the guarded boundary speed

Let

\[
\Lambda(t)=\int_0^tJ(s)\,ds,\qquad
M(t)=\int_{b(t)}^Lp(t,y)\,dy.
\]

Nonnegative p with p(b)=0 has J=p_y(b+)>=0. Differentiating the active mass
uses the moving endpoint term -b' p(b)=0 and the upper Neumann condition:

\[
M'(t)=p_y(t,L)-p_y(t,b(t)+)=-J(t),
\qquad M(t)=1-\Lambda(t)\ge0.
\tag{Z5}
\]

Consequently 0<=Lambda<=1. Since -1<b<1 and J>=0, (Z1) gives q'>0.
Starting from q(0)=0, it follows that q>=0 and b>=0. Integration then gives

\[
0\le q(t)=t-\int_0^tb(s)\,ds+\Lambda(t)
\le t+\Lambda(t)\le101/100<2.
\tag{Z6}
\]

The logistic mobility is

\[
m(q)={db\over dq}={2\over e^q+e^{-q}+2}.
\]

For 0<=q<2, use e^q<e^2<9 and e^(-q)<=1. These give m>1/6>1/8.
The weaker convenient rational bound therefore yields

\[
\dot b(t)=m(q(t))[1-b(t)+J(t)]\ge J(t)/8.
\tag{Z7}
\]

The elementary estimate e<3 suffices for e^2<9; it follows directly from
the factorial series. The arithmetic script additionally supplies a rational
Taylor upper bound for e, rather than relying on a floating-point comparison.

The contradiction will occur with q<2 and b strictly inside its guard. It is
not caused by the boundary reaching either guard endpoint or the reset point.

## 4. The exact first-moment identity

Define the nonnegative distance-to-boundary moment

\[
Q(t)=\int_{b(t)}^L(y-b(t))p(t,y)\,dy\ge0.
\]

Differentiating and integrating by parts twice gives

\[
\begin{aligned}
Q'(t)
&=\int_{b(t)}^L(y-b(t))p_{yy}(t,y)\,dy-\dot b(t)M(t)\\
&=[(y-b(t))p_y(t,y)]_{b(t)}^L
  -[p(t,y)]_{b(t)}^L-\dot b(t)M(t)\\
&=-p(t,L)-\dot b(t)[1-\Lambda(t)].
\end{aligned}
\tag{Z8}
\]

The upper-reflection contribution is **-p(t,L)**. Its sign helps the
contradiction; it must not be dropped with the opposite sign. The lower
moving-endpoint term from the weighted integral is zero because y-b(t)=0
there. Substituting (Z7), integrating, and using Q(T)>=0 gives

\[
Q(0)\ge {1\over8}\int_0^TJ(t)[1-\Lambda(t)]\,dt
      ={1\over8}\left[\Lambda(T)-{\Lambda(T)^2\over2}\right].
\tag{Z9}
\]

The last equality uses the assumed continuous, absolutely continuous
cumulative flux. It is not an unmodified chain rule for a jump process.
Both exact polynomial witnesses have Q(0)=epsilon/2=1/200.

## 5. A lower bound on absorbed mass, including upper reflection

The assumed b is a prescribed C1 curve once a putative solution is fixed.
The linear absorbing/reflecting heat problem then represents the law of
Brownian diffusion reflected at L and killed on first hitting b. This can be
verified by stopped Ito against smooth test functions with the corresponding
boundary conditions; uniqueness follows from the energy identity for the
difference of two linear density solutions. The same reflected heat-kernel
construction is given in the linear lemma of `transmission_delayed_guard`.
Using that **prescribed-boundary linear** fact here does not assume existence
of the nonlinear zero-delay problem being contradicted.

For initial position x in [0,epsilon], construct the upper-reflected process
before killing as

\[
Z_t^x=x+\sqrt2 W_t
 -\sup_{0\le s\le t}(x+\sqrt2W_s-L)^+.
\tag{Z10}
\]

It is pathwise no larger than the unreflected Brownian path x+sqrt(2)W_t.
As b(t)>=0, whenever that unreflected path has reached zero, the continuous
reflected path must already have hit the moving absorbing boundary. Therefore

\[
\Lambda(T)\ge
\int_0^\epsilon p_0(x)
  \mathbb P\!\left(\inf_{0\le t\le T}(x+\sqrt2W_t)\le0\right)dx
\ge\operatorname{erfc}\!\left({\epsilon\over\sqrt{4T}}\right).
\tag{Z11}
\]

This is a lower bound on actual absorption, not the unreflected survival
probability used with a reversed inequality. The Brownian reflection principle
gives the displayed erfc expression. Here epsilon/sqrt(4T)=1/20. Since

\[
\operatorname{erfc}(z)
=1-{2\over\sqrt\pi}\int_0^ze^{-v^2}\,dv
\ge1-{2z\over\sqrt\pi},
\]

we obtain the strict, sufficient bound

\[
\Lambda(T)\ge\operatorname{erfc}(1/20)
>9/10>1/2.
\tag{Z12}
\]

Only pi>1 is needed for this last rational comparison. The numerical value
of erfc is included in the receipt only as a diagnostic, not as a premise of
the proof.

## 6. Rational contradiction

The function z-z^2/2 is increasing on [0,1]. Equations (Z5), (Z9), and (Z12)
therefore require

\[
{1\over200}=Q(0)
\ge {1\over8}\left({1\over2}-{1\over8}\right)
={3\over64},
\]

which is impossible. The strict rational gap is

\[
{3\over64}-{1\over200}={67\over1600}>0.
\tag{Z13}
\]

For the more general smooth profile supported in [0,epsilon], the weaker
bound Q(0)<=epsilon=1/100 is still strictly less than 3/64. Thus fully smooth
initial laws with a positive initial gap from the threshold also contradict
the putative universal guarantee.

## 7. What has, and has not, been excluded

This proves nonexistence of a solution in the stated continuous-flux classical
class on the entire fixed interval [0,T]. It refutes a global guarantee for
arbitrary admissible initial laws in this zero-delay guarded family. A guard
that protects the reset gap and finite cumulative event mass do not suffice
to make the instantaneous population flux a globally regular signal.

The proof does not independently establish a local-existence theorem,
identify the maximal classical existence time, prove a particular asymptotic
blow-up rate, or calculate a jump size. If a local classical solution is
available, it cannot remain in this class through T. Without a separate
continuation criterion it would be stronger than this argument to assert a
specific divergence J(t)->infinity at a particular time.

A discontinuous physical/weak continuation is a different question. An upward
boundary jump can sweep a positive density mass, and the first-moment jump
contains the swept-region correction. Consequently the continuous-chain-rule
argument in (Z9) cannot simply be imposed on a jump solution. Existence,
uniqueness, and a physical cascade convention for that weak solution are not
proved by this counterexample.

The frozen audio prototype uses different parameters and a different initial
law; no failure of that particular numerical experiment follows. Likewise,
a fixed discretization can remain finite even when it no longer approximates
a classical continuous solution, so successful time stepping cannot overturn
the contradiction. No artificial smoothing or long simulation has been used
to hide or locate such an event here.

For positive transmission delay the controller contains J(t-delta), not J(t).
The lower bound b'>=J/8 no longer follows, so the moment contradiction does
not transfer to that modified model. The separate positive-delay global
construction explicitly uses this causal difference. Its existence theorem
does not supply a uniform limit as delta decreases to zero.

## 8. Reproduction and evidence

`verify_witness.py` uses exact rational polynomial integration to check both
initial profiles, their boundary derivatives, the mass and initial moment,
the mobility comparison constants, and the final rational contradiction.
It also reports the ordinary erfc value as an inessential numerical diagnostic.
It runs no PDE, particle simulation, learning task, or
Monte Carlo experiment. `RESULTS.json` contains the complete arithmetic receipt.

From this directory:

```bash
python verify_witness.py --output RECHECK.json
```

The output file must not already exist. The argument is in this document;
the arithmetic script is a reproducibility aid, not a formal proof assistant.

## Primary research context

Hambly, Ledger and Sojmark, *A McKean--Vlasov equation with positive feedback
and blow-ups*, [arXiv:1801.07703v4](https://arxiv.org/pdf/1801.07703), already
uses a first-moment contradiction: Theorem 1.1 on printed pp. 4-5 excludes
all-time continuous loss when its constant feedback exceeds twice the initial
mean. Its introduction explicitly relates financial default contagion to
neuronal firing and reset, while distinguishing the particle rules. Thus
neither the first-moment method, positive-feedback singularities, nor the
finance/neuroscience connection is a novelty claim here. The present work
checks a finite horizon, nonlinear logit mobility, an upper reflecting wall,
the pre-refractory window, and explicit compatible initial laws in this
particular guarded model. The theorem for the different constant-feedback
model is not being applied without these additional calculations.

Delarue, Inglis, Rubenthaler and Tanre, *Particle systems with a singular
mean-field self-excitation. Application to neuronal networks*,
[arXiv:1406.1151v3](https://arxiv.org/pdf/1406.1151), discusses the distinction
between classical mean-firing rates and physical solutions with synchronized
jumps. See Definition 2.2 and Theorems 2.3-2.4 on printed pp. 4-5, the
finite-particle cascade convention on pp. 11-12, and Proposition 3.5 on p. 15
for their delayed model. Theorem 2.3 explicitly attributes its prior blow-up
result to Caceres, Carrillo and Perthame; it is not presented here as a new
general observation or as a theorem already covering this logit-reflection
model. The authors' companion
[global-solvability paper](https://arxiv.org/pdf/1211.0299) establishes a
small-interaction regime for its own model, rather than an all-initial-law
guarantee at arbitrary excitation.

These references motivate the classical-versus-jump distinction. The exact
parameters, reflected first-moment identity, logistic mobility bound, and
rational contradiction (Z1)-(Z13) are the present model-specific calculation.
