# Recurrent free-boundary reference and exact limitations

## 1. A solvable recurrent reset neuron

Let the active state satisfy `dY = mu dt + sigma dW`, with `sigma > 0`, discount
`r > 0`, and running reward `g(y) = kappa y - c`, `kappa > 0`. At an intervention,
pay cost `K > 0`, earn no reward during a fixed refractory time `d >= 0`, and
restart at a fixed finite state `a`. This model permits continuation or reset;
it does not add a separate permanent-abandonment action. Write

\[
D=\sigma^2/2,\quad \beta={\mu+\sqrt{\mu^2+4Dr}\over2D}>0,
\quad b_0={c\over\kappa}-{\mu\over r}-{1\over\beta},\quad s=e^{-rd}.
\]

The candidate value on `y > b` and its continuation to `y <= b` are

\[
U_b(y)={\kappa y\over r}+{\kappa\mu\over r^2}-{c\over r}
       +{\kappa\over r\beta}e^{-\beta(y-b)},\qquad
U_b(y\le b)=U_b(b)={\kappa\over r}(b-b_0).
\]

**Proposition 1.** If `(1-s)(a-b0)+rK/kappa > 0`, there is one boundary `b<a`
satisfying `U_b(b)=-K+s U_b(a)`. Put

\[
Q=\beta[(1-s)(a-b_0)+rK/\kappa]+s.
\]

Then

\[
b=a-{Q+W_0(-s e^{-Q})\over\beta}.
\]

Here `W0` is the principal real Lambert-W branch. **Proof:** writing
`z=beta(a-b)>0`, value matching becomes `z+s exp(-z)=Q`. Its derivative is
`1-s exp(-z)>0`, its value at zero is `s`, and it tends to infinity. Thus
`Q>s` gives exactly one positive solution. Rearrangement gives the displayed
principal-branch expression. The other real branch gives no positive solution.

This value solves the delayed intervention QVI

\[
\max\{\mu U'+D U''-rU+g,\ -K+sU(a)-U\}=0.
\]

Indeed, `D beta^2-mu beta-r=0` makes the differential residual zero in the
continuation region. There `U'=kappa(1-exp(-beta(y-b)))/r >= 0`, so intervention
is inferior to continuation. At and below `b`, value matching makes the second
term zero, while the first term is at most
`g(b)-rU(b)=-kappa D beta/r < 0`. The value is continuously differentiable at
the boundary because `U'(b+)=0`; its second derivative need not be continuous.
For completeness, assign value `exp(-r(d-u))U(a)` at refractory age `u`. Its
discounted drift is zero and its release value equals `U(a)`. In the active
phase, Itô's formula gives nonpositive drift to discounted value plus accumulated
running reward. At an intervention its jump, after subtracting the cost, is
`-K+sU(a)-U(y) <= 0`. Therefore this total is a supermartingale for admissible
policies with no accumulation of interventions in finite time. With a finite
fixed reset state, its terminal-value expectation vanishes under discounting:
the active state's expected magnitude grows at most linearly with time. The
supermartingale inequality bounds every such policy's reward by `U`. The
threshold policy has zero drift and zero intervention gap, hence attains the
bound. Its positive reset gap and discount give `sH_r(a-b)<1`, so its discounted
event-cost renewal sum is finite. This supplies the verification step.

This proof uses a frozen generator and this affine reward. Substituting a
general neural drift or evaluating the boundary from future unknown input does
not retain the same closed form. At sampled input changes, it is a local frozen
reference unless the full time-dependent control problem is solved.

## 2. Value, first-hit risk, and repeat count are different quantities

For `x=y-b>0`, let `tau` be the first hit of the lower boundary. Its discounted
transform at discount `r` is `H_r(x)=E[exp(-r tau);tau<infinity]=exp(-beta x)`.
The expected discounted **number of repeated events** is

\[
J_r(x)={H_r(x)\over 1-sH_r(a-b)}.
\]

This follows by summing the strong-Markov renewal series. `H_r <= 1`, whereas
`J_r` may exceed one. Refractory delay multiplies each additional cycle by
`s`; it is not equivalent to killing every active path at a larger rate.
Taking the absorbing-equity boundary `b0` and then adding a nonzero reset
payoff generally breaks its old smooth-fit optimum: the added renewal term is
proportional to `H_r`, whose boundary derivative is `-beta`, not zero.

Define `C(x)=U_b(b+x)-U_b(b)`. There is an exact identity

\[
C(x)={\kappa\over r}\left[x-{1-H_r(x)\over\beta}\right],\quad
C'(x)={\kappa\over r}(1-H_r(x)),\quad H_r'(x)=-\beta H_r(x).
\]

Consequently `C ~ kappa beta x^2/(2r)` at the boundary, while the risk has a
nonzero first derivative. Two channels can provide different gradient scales
to a restricted readout. They do not add information to a state that already
contains `x` and the generator parameters. More generally, deterministic
features `A=f(S), B=g(S)` obey `I(target;A,B | S)=0`. For fixed parameters,
`H_r` alone is an invertible function of positive `x`. A capacity-matched
comparison must distinguish feature conditioning from additional state or
information. Extending `H_r=1` below the boundary gives a derivative kink;
smooth fit of `C` does not make both channels globally smooth.

## 3. Trainable boundary and reset require identifiability and conditioning

Let `F(b,a)=U_b(b)+K-sU_b(a)`. At a solution,

\[
F_b={\kappa\over r}(1-sH_r(a-b))>0,\quad
{\partial b\over\partial K}=-{r\over\kappa(1-sH_r(a-b))},\quad
{\partial b\over\partial a}={s(1-H_r(a-b))\over1-sH_r(a-b)}.
\]

Thus implicit or explicit differentiation is well defined away from a small
renewal denominator. When `d=0` and `K -> 0`, the reset gap behaves as
`a-b ~ sqrt(2rK/(kappa beta))`; the cost gradient diverges as `K^(-1/2)`.
This is a mathematical conditioning limit. Bound the reset gap/cost or use a
parameterization that exposes it. A constant-cost reset destination cannot be
optimized freely to infinity with an increasing affine reward. A bounded reset
domain or an explicit reset cost `K(a)` is necessary for that internal objective.

With differentiable `K(a)`, joint optimality requires
`s kappa(1-H_r(a-b))/r = K'(a)`. At such a solution `F_a=0`. The second equation's
derivative in `a` is `s kappa beta H_r(a-b)/r - K''(a)`. The sufficient bound
`K''(a)>s kappa beta/r` makes the two-by-two implicit Jacobian nonsingular.
Existence, admissible reset range, and global optimality must still be checked
for the chosen cost; the condition alone does not supply them.

For known positive margin `x`, two risk observations at `0<lambda1<lambda2`
give `beta_j=-log(H_lambda_j)/x`. Then

\[
D={\lambda_2/\beta_2-\lambda_1/\beta_1\over\beta_2-\beta_1},\qquad
\mu=D\beta_1-\lambda_1/\beta_1.
\]

A positive diffusion exists exactly when `1<beta2/beta1<lambda2/lambda1`.
Arbitrary independent edits to two risk targets can violate this condition.
If the margin and reset are also unknown, event statistics are invariant under
`(Y,b,a)->(Y+t,b+t,a+t)` and under
`(Y,b,a,mu,sigma)->q(Y,b,a,mu,sigma)`, `q>0`. The associated location and scale
are unidentifiable without anchors. Multiple discounts identify standardized
distances and drift, not an absolute voltage scale. Direct weight editing must
fix these freedoms and preserve the common-generator constraints.

## 4. Resolvent evolution has a measurable partition defect

For a finite killed column generator `K` and `R_h=(I-hK)^(-1)`,

\[
R_h-R_{h/2}^2={h^2\over4}R_{h/2}^2K^2R_h.
\]

**Proof:** the denominators differ by `h^2 K^2/4`; apply the inverse-difference
identity. Thus the local defect is `h^2 K^2/4+O(h^3)`. Because these resolvents
are nonnegative contractions in the induced one-norm, the difference over
`T/h` full steps is bounded by `Th ||K^2||_1/4`. This finite-generator bound can
be loose on a fine spatial grid. It proves first-order global consistency for
fixed `K`, not accuracy of a feedback model on a task.

There is also the exact representation `R_h=integral_0^infinity exp(-s)exp(shK)ds`:
one resolvent averages the semigroup over an exponential random time of mean
`h`, while two half resolvents use a different, Gamma-distributed time. A
closed-form resolvent solve is therefore not exact physical-time propagation.

For the repository's end-of-step reset and an `L`-slot queue, physical delay
`d=Lh` gives a minimum repeat spacing `(L+1)h`. If `kappa_reset` is the reset
probability vector and the killed chain has finite mean absorption time
`M=1^T(-K)^(-1)kappa_reset`, the recurrence's exact stationary rate is
`1/(M+d+h)`, rather than the continuous renewal rate `1/(M+d)`. To see the
extra term, its active first-hit mean is
`h 1^T(I-R_h)^(-1)kappa_reset = M+h`.

Retiming the same physical task requires fixed event times and physical delay,
queue lengths `L=d/h`, and output alignment at common physical times. Reusing
the same tick indices changes the task. An Erlang refractory chain plus a
matrix exponential would have exact semigroup composition, but a different
delay law; it is not an exact finite-state representation of deterministic delay.

## 5. Architectural consequence

These results supply an auditable free-boundary/reset operator and expose
testable conditioning and time-discretization effects. Applying it as a trainable
network still needs content-dependent generators, properly transported density
when a boundary changes, retained refractory state, and independent task labels.
They do not imply an advantage over attention or that local analytic parameter
inversion solves a network's globally coupled training objective.
