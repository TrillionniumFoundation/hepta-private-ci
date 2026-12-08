# A constructive nonlinear diffusion with value, risk and actual force channels

This is an exploratory existence construction. It answers a narrower question
than the original architecture proposal: can a nonlinear diffusion, an optimal
reset boundary, elementary value and risk functions, and a restorative/risk
force decomposition all be made consistent with **one generator**? The answer
is yes for the engineered family below. Its running reward is constructed from
the chosen diffusion and value shape. This is not the original He-Xiong cash
flow model, a biological calibration, or a proof that arbitrary learned force
coefficients preserve a closed form.

The earlier bounded zero-drift population, its transmission-delay theorem and
the frozen audio network remain unchanged. This family has a half-line state
space and a nonzero drift, so it does not inherit those different models'
continuum or spectral theorems.

## 1. Fixed stochastic control problem

Choose D,kappa,r,d>0, a lower reflector ell, an anchor beta, and a reset a with
ell<beta<a. Require r>D*kappa^2. While active the neuron follows

\[
dY_t=\mu(Y_t)dt+\sqrt{2D}\,dW_t,
\quad \mathcal L=D\partial_{yy}+\mu\partial_y,
\]

on [ell,infinity), reflected at ell. An intervention pays a positive cost K
immediately, suspends the running reward for deterministic time d, and then
restarts at a. Policies are nonanticipating stopping rules while active; each
intervention includes that full refractory interval. No reward accrues during
refractoriness. Discounting continues in physical time. Thus the intervention
operator is M V=exp(-rd)V(a)-K.

Put x=y-beta and define

\[
u=\tanh(\kappa x/2),\qquad
F(y)={2\over\kappa}\log\cosh(\kappa x/2),\qquad
H(y)=1-u={2\over1+e^{\kappa x}}.
\tag{N1}
\]

Fix the physical drift and reward **before varying b**:

\[
\mu(y)=D\kappa u-{r\over\kappa}(1+e^{-\kappa x})
       =D\kappa u-{2r\over\kappa(1+u)},
\tag{N2}
\]

\[
g(y)=rF(y)-\mathcal LF(y)
 =rF(y)-{D\kappa\over2}(1+u^2)
       +{2r\over\kappa}{u\over1+u}.
\tag{N3}
\]

This inverse construction of g is an explicit modeling decision, not a claim
that an empirical neural reward or the financial cash flow has this form.
The drift and its derivative are bounded on [ell,infinity). In fact

\[
\mu'(y)={D\kappa^2\over2}(1-u^2)+r e^{-\kappa x}>0,
\quad
\mu(y)<D\kappa-r/\kappa=-c<0.
\tag{N4}
\]

There is no deterministic stable voltage equilibrium or deterministic
bistability in this example. Diffusion, threshold intervention and delayed
reset supply repeated spiking. For a fixed b>ell, comparison with (N4), stopped
before b, gives E_a[tau_b]<=(a-b)/c. Hence the regenerative cycle has finite
mean d+E_a[tau_b] and positive stationary firing rate. This statement concerns
the fixed-boundary renewal process, not a coupled population network.

## 2. Elementary risk and free-boundary values

The identities H'=-(kappa/2)H(2-H) and
H''=(kappa^2/2)H(2-H)(1-H) imply

\[
(\mathcal L-r)H=0.
\tag{N5}
\]

For ell<b<a let

\[
A(b)={\sinh(\kappa(b-\beta))\over\kappa},\qquad
U_b(y)=F(y)+A(b)H(y),\quad y\ge b.
\tag{N6}
\]

Then (L-r)U_b+g=0 and U_b'(b)=0. If u_b=tanh(kappa(b-beta)/2),

\[
U_b'(y)={(u-u_b)(1+uu_b)\over1-u_b^2}>0\quad(y>b),
\qquad U_b''(b)={\kappa\over2}(1+u_b^2)>0.
\tag{N7}
\]

Let s=exp(-rd) and define the matching cost

\[
K(b)=sU_b(a)-U_b(b).
\tag{N8}
\]

Only intervals on which K(b)>0 are admitted as the positive-cost intervention
problem. This is checked, not assumed for every b<a. Because U_b'(b)=0,

\[
K'(b)=-\cosh(\kappa(b-\beta))[H(b)-sH(a)]<0.
\tag{N9}
\]

Consequently every target b in such an interval compiles into a unique K, and
the inverse map is differentiable with db/dK=1/K'(b). The fixed anchor beta is
not silently moved when b changes; (N2) and (N3) remain the same functions.

## 3. QVI verification over all admissible stopping policies

Extend V_b(y)=U_b(b) for ell<=y<=b and V_b(y)=U_b(y) for y>b. This function is
C1, piecewise C2, has at most linear growth, and has zero normal derivative at
the lower reflector. Smooth fit removes the local-time term at b in the
generalized Ito formula. Equation (N8) and (N7) imply V_b>=M V_b, with equality
on the entire proposed intervention region.

The reward derivative is

\[
g'(y)=r{1+u^2\over1+u}
       -{D\kappa^2\over2}u(1-u^2)>0.
\tag{N10}
\]

For u<0 both terms in the displayed difference are positive. For 0<=u<1,
(1+u^2)/(1+u)>=1/2 and u(1-u^2)<1, so r>=D*kappa^2 suffices for strict
positivity. Thus, in the action region,

\[
(\mathcal L-r)V_b+g
 =g(y)-rU_b(b)
 \le g(b)-rU_b(b)=-D U_b''(b)<0.
\tag{N11}
\]

Together with the continuation equality this proves

\[
\max\{(\mathcal L-r)V_b+g,\ M V_b-V_b\}=0.
\tag{N12}
\]

For completeness, this is not merely a local smooth-fit calculation. During
refractory age v in [0,d], use the augmented value
W(v)=exp[-r(d-v)]U_b(a). Its discounted value is constant along the deterministic
age motion, and a new intervention is permitted only after return to the active
state. Apply discounted Ito on every active interval, use the constant-value normal
derivative at ell, and insert the refractory value s V_b(a) at each intervention.
The two inequalities in (N12) bound the reward of every admissible policy by
V_b. Under the threshold policy both relevant inequalities are equalities.
The refractory time bounds intervention counts by 1+T/d. Bounded drift,
constant diffusion and bounded reset location give a polynomial-in-T bound on
E|Y_T|, uniformly over such policies; the same follows from the one-dimensional
reflected diffusion construction and at most 1+T/d bounded upward reset jumps.
Since V_b and g have at most linear growth on [ell,infinity), the discounted
terminal expectation tends to zero and the discounted absolute reward is
integrable. Localization can therefore be removed. This establishes the
optimality claim for this specified impulse-control problem on the half-line.

No terminal boundary at a finite upper L is part of that theorem. The far-field
conditions in the numerical checks below approximate the half-line problem;
they are not reflecting upper boundaries.

## 4. Dual operators and a direct cost compiler

For y>=b define the nonnegative call-like surplus, first-passage transform,
and discounted repeated-spike count:

\[
C_b(y)=U_b(y)-U_b(b),\quad
h_b(y)={H(y)\over H(b)},\quad
N_r(y)={H(y)\over H(b)-sH(a)}.
\tag{N13}
\]

The first-passage transform is E_y[exp(-r tau_b)]. It has value 1 at b and
decays at infinity. The same r also appears in the fixed physical drift (N2).
Replacing r by an arbitrary Laplace frequency would therefore change that
generator; this formula does not provide the complete frequency resolvent of
one fixed diffusion. Independence of the fixed-reset renewal cycles gives
N_r=h_b/[1-s h_b(a)]. This risk operator is a discounted event count, not an
undiscounted probability and not a literal European put payoff. Differentiating
along the matched free-boundary family gives an exact envelope identity:

\[
{dU_{b(K)}(y)\over dK}=-N_r(y),\qquad
{dC_{b(K)}(y)\over dK}
 ={H(b)-H(y)\over H(b)-sH(a)}.
\tag{N14}
\]

These derivatives hold at a fixed physical y in the continuation domain.
Moving-coordinate sampling would need its additional chain-rule term. The
implementation supplies fixed-geometry value/risk functions and the scalar
target-boundary compiler; it does not supply gradients for arbitrary learned
D, kappa, r, reset or refractory duration.

## 5. Actual forces, and exactly what their interpretation buys

The same drift admits the identity

\[
\mu(y)=D\kappa C_b'(y)-R_b(H(y))-{r\over\kappa},
\tag{N15}
\]

where

\[
R_b(H)={rH\over\kappa(2-H)}
       -{D\kappa^2 A(b)\over2}H(2-H).
\tag{N16}
\]

Here C_b' is a restoring contribution towards the safe side, R_b is a
downward risk contribution, and -r/kappa is a fixed background drift. The
term "restoring" refers to recovery of safety margin; it does not assert
restoration toward a stable deterministic fixed point.

For b>=beta, y>=b, and

\[
0\le A(b)\le {r\over2D\kappa^3},
\tag{N17}
\]

we have 0<=H<=1 and

\[
R_b'(H)={2r\over\kappa(2-H)^2}
        -D\kappa^2 A(b)(1-H)
\ge {r\over2\kappa}-D\kappa^2A(b)\ge0.
\]

Since R_b(0)=0, R_b is nonnegative and increases with the risk coordinate.
The frozen examples satisfy the stronger strict inequality. Because H=H(b)h_b,
the force is a known elementary function of the risk operator and boundary.

This construction gives an **actual algebraic force decomposition**, with the
same value and risk equations verified above. Its limitation is essential:
the b-dependent terms in (N15) cancel exactly. Changing b changes the stopping
rule and the two displayed channels, while the net physical drift stays (N2).
It therefore does not demonstrate independently tunable competing force gains,
a new nonlinear phase transition, or exact closed forms after changing either
gain independently. A truly time-varying b also does not make U_b the true
nonstationary future value; the missing time derivative and delayed future reset
value must still be included in that different control problem.

## 6. Independent numerical checks and retained truncation error

The protocol was written and hashed before the first calculation. Parameters
are D=kappa=1, r=2, beta=0, a=1, d=0.2, ell=-0.5. Costs for b=0,0.1,0.25 are
0.16103032366764142, 0.09948427019568513, 0.015326921443186259, all positive.

The first complete verification passed all seven fixed gates:

| Check | Maximum observed error |
|---|---:|
| Same-generator value residual | 1.78e-15 |
| Same-generator risk residual | 4.45e-16 |
| Actual force identity | 8.89e-16 |
| Unknown free boundary from independent two-domain BVP | 1.78e-15 |
| BVP value on the full truncated interval | 7.70e-9 |
| Independent BVP discounted renewal count | 5.92e-8 |
| Finite-difference dU/dK against -N_r | 4.35e-10 |

The free-boundary BVP solves for b and both value branches, using smooth fit,
nonlocal reset value matching, continuity and derivative matching at a, and
U(18)=F(18). It starts all three cases at b=0.15. The latter far-field condition
omits A(b)H(18), which accounts for the maximum value error. The independent risk
BVP uses h(18)=0; its retained error is of the expected exponential-tail size.

A separate CTMC Howard solver permits intervention independently at every
spatial state. It is not told a threshold policy. At b*=0.25, all four grids
recover the same lower intervention interval. Maximum value errors for
261/521/1041/2081 points are 4.9244e-5, 1.2309e-5, 3.0772e-6, 1.8828e-6. The last
value reaches the fixed endpoint-12.5 truncation floor 1.88278997e-6. That
plateau is retained; the endpoint was not moved after seeing the result to
manufacture another factor-of-four improvement. The finest CTMC QVI residual
is 1.64e-10. These are consistency checks supporting the proof, not replacement
proofs or training benchmarks.

Run from this directory:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python -B verify_nonlinear_channels.py --output nonlinear_recheck.json
```

`RESULTS_INITIAL.json` is the unmodified first result, tied to the preserved
`history/nonlinear_channels_initial.py`. Independent review found an API-domain
defect: the initial physical risk function accepted b below the reflector, where
the process cannot reach that boundary, and the model accepted nonfinite
parameters. The current API rejects all nonfinite model parameters, unreachable
boundaries, coordinates below b, nonpositive compiler costs, and inputs outside
the certified positive-risk-force range. A second review found that finite but
extreme b=1000, reset=2000 inputs could produce inf-times-zero and zero-divided-by-zero.
Physical APIs now catch overflow, division and invalid arithmetic and reject
nonfinite outputs explicitly with ArithmeticError. This is a declared float64
arithmetic limitation, not a promise to evaluate every mathematically finite
parameter. The force-boundary range check is evaluated before any large sinh.
`verify_domain.py` independently checks 36 domain rejections, three explicit
arithmetic rejections and a valid example. The low-level `value` formula
is explicitly an algebraic continuation expression; the full control value has
the constant extension below b described in section 3.

`RESULTS.json` reruns the unchanged scientific protocol with these guards. All
seven original gates pass and all scientific numbers remain identical; only
the source identity and elapsed time differ. The initial and corrected checks
took approximately 0.43 and 0.41 seconds, respectively, in the local verification
environment. Neither accessed a learning, development or test dataset, and no
training-time claim is made.

## Research positioning

The design follows the original research program's use of value matching,
smooth pasting, a common diffusion generator and an endogenous stopping
boundary. [He and Xiong, Rollover Risk and Credit Risk](https://www.princeton.edu/~wxiong/papers/rollover.pdf)
is the financial motivation, not a theorem that makes arbitrary neural
interactions analytically solvable. Inverse construction of a running source
from a selected value shape is already present in this repository's prior
research. No priority claim is made for that general technique. The limited
contribution here is the explicit internally consistent family and its checked
force/envelope identities, together with an accounting of what they do not
establish.
