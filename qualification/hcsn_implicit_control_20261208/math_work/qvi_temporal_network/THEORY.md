# Temporal QVI network: proved finite-model invariants and their limits

This note concerns `neuron.py`, the new 4 + 4 cell temporal model with 166
trainable parameters. It proves properties of the declared mathematical
recurrence for arbitrary finite real parameters and finite inputs. It does
not establish task quality, a global optimal policy for the coupled network,
or a bound on gradients over arbitrarily long sequences. The independent
source review and NumPy checks are in `../temporal_audit/`; actual Torch
forward/adjoint qualification is a separate cloud gate.

## 1. Contract, coordinates, and what the boundary means

The shared local physical model has

\[
 (\mu,\sigma,r,q,a,\tau)=(-0.5,0.25,0.5,1,0.2,0.1),
 \qquad D=\frac{\sigma^2}{2}=0.03125.
\]

When active, the physical variable follows
\(dX=\mu\,dt+\sigma\,dW\). A crossing of the lower boundary triggers an
event and a refractory period of duration \(\tau\); release is at the fixed
physical point \(a\). The computational coordinate is
\(y=X-b(t)\), so its drift is \(\mu-\dot b\), not \(\mu\).
The finite model truncates the active interval to \(0<y<L=2\), records
upper-end absorption in an `escape` state, and includes the full active and
refractory law in each cell.

Define

\[
 \kappa=\frac{2r}{\sqrt{\mu^2+2r\sigma^2}-\mu}
       =0.9442719099991588,
 \quad \delta=e^{-r\tau}=0.951229424500714,
 \quad h_0=\frac{\sigma^2\kappa}{2r}.
\]

The controller keeps \(b\) in
\([B_-,B_+]=[-0.45,-0.05]\). Hence the release gap
\(g=a-b\) lies in \([0.25,0.65]\), always in the positive-gap branch of
the proved local reset QVI from `../new_free_boundary/`. Its inverse cost is

\[
 c(b)=\frac qr\left[
 (1-\delta)g+\frac{\delta}{\kappa}
       \{\kappa g+e^{-\kappa g}-1\}
 -(1-\delta)(a+h_0)\right].
\]

Because
\(c_b=-q(1-\delta e^{-\kappa g})/r<0\), the whole boundary interval
corresponds to positive costs between
\(c(B_+)=0.05109052499694805\) and
\(c(B_-)=0.3505809914007449\). For each frozen value of \(b\), this cost
makes \(b\) the genuine optimal boundary of that specified Brownian
reward/reset problem. This is an inverse-optimal local parameterization.
The time-dependent network does not solve a global coupled impulse-control
problem, and its current frozen-contract prices are not asserted to be
optimal values for future learned boundary motion.

## 2. Local Call advantage and smooth risk fields

Write

\[
 I(b)=\frac qr(b+h_0),\qquad
 C(y)=\frac{q}{r\kappa}
          \{\kappa y+e^{-\kappa y}-1\},\quad y\geq0.
\]

The frozen local value is \(U(b+y)=I(b)+C(y)\). The active Call observation
is \(C(y)/C(L)\), with
\(C(L)=2.2024075180444864\). For a refractory state with remaining waiting
time \(s\in[0,\tau]\), its Call advantage is

\[
 C_{\rm age}(s,b)=e^{-rs}\{I(b)+C(a-b)\}-I(b).
\]

For the smooth regenerative-risk construction, put

\[
 H(y)=e^{-\kappa y},\quad \psi(y)=2H(y)-H(y)^2,
 \quad D_R(b)=1-\delta\psi(a-b)
             =(1-\delta)+\delta(1-e^{-\kappa(a-b)})^2.
\]

The code uses the normalized active field
\((1-\delta)\psi(y)/D_R(b)\) and the age field
\((1-\delta)e^{-rs}\psi(a-b)/D_R(b)\). This risk is the value of an
event-plus-running-risk reward under the same frozen threshold/reset policy;
it is not the pure first-passage probability. Its running source is
\((r+\sigma^2\kappa^2)H^2/D_R\). The independently verified construction
and its distinction from an independently maximized risk objective are in
`../../weight_work/smooth_risk/`.

### Bounded local observations

Since \(C(0)=0\) and \(C'(y)=q(1-e^{-\kappa y})/r\geq0\), all active
Call values on the computational interval are in \([0,C(L)]\).
The age Call value is affine in \(e^{-rs}\in[\delta,1]\), with endpoint
values

\[
 C_{\rm age}(0,b)=C(a-b),\qquad
 C_{\rm age}(\tau,b)=c(b).
\]

Both are nonnegative. Over the stated boundary interval their maxima are
respectively \(0.32846340847287525\) and
\(0.3505809914007449\), both below \(C(L)\). Thus normalized age Call
values also lie in \([0,1]\). Moreover \(0\leq\psi\leq1\) and
\(D_R\geq1-\delta>0\), so normalized active and age risk fields lie in
\([0,1]\).

Assigning zero observation to escaped mass, the expectation of either field
under any legal full law is in \([0,1]\). These bounds apply to both the
`qvi` arm and the stated `frozen` control, whose reset-dependent pricing
boundary is fixed at the midpoint of the same interval. They do not mean the
unscaled net value \(U\) is nonnegative, nor do they turn the finite
transport chain into an exactly solved discrete Bellman model.

## 3. Boundary interval and speed for all finite parameters

For each cell, write its scalar drive as

\[
 z_i=x_i^TW_i+\beta_i-g_{Ci}\bar C_i+g_{Ri}\bar R_i
      +\sum_j L_{ij}\widetilde b_j,
 \quad g_{Ci},g_{Ri}=\operatorname{softplus}(\text{raw gain})>0,
\]

where \(\widetilde b=2(b-B_-)/(B_+-B_-)-1\). Only lower cells receive
the external features. The target, velocity, and discrete update are

\[
 T_i=B_-+(B_+-B_-)\operatorname{sigmoid}(z_i),\quad
 v_i=\alpha(T_i-b_i),\quad
 b_i^+=(1-\alpha\Delta t)b_i+\alpha\Delta t T_i,
 \qquad\alpha=1.5.
\]

If \(0\leq\alpha\Delta t\leq1\), this is a convex combination of two
points in \([B_-,B_+]\). The learned initial boundary is also a sigmoid
image of this interval. Induction therefore proves interval invariance for
every time step and any finite real weights and inputs. Consequently

\[
 |v_i|\leq\alpha(B_+-B_-)=0.6,
 \qquad \mu-v_i\in[-1.1,0.1].
\]

This bound does not depend on a gain norm or the number of time steps. At the
coarse step \(\Delta t=0.0125\), \(\alpha\Delta t=0.01875\).

The gain signs have a precise local meaning: holding the current boundary,
law, and other observations fixed, increasing Call decreases the target
boundary, while increasing risk increases it. At a fixed physical \(X\),
these changes respectively increase and decrease the safety margin
\(X-b\). They implement the intended restoring/regenerative direction of
the boundary controller. This is a statement about these partial derivatives;
it does not prove overall negative feedback or global stability after the
law, self-links, and other cells respond.

## 4. Positive finite-volume law and exact discrete mass conservation

Let \(h\) be the spatial spacing, \(m=\tau/\Delta t\) the number of age
bins, and \(p_k\) the active mass in the cell centered at
\(y_k=(k+1/2)h\). At the current velocity \(v\), define nonnegative
candidate interior rates

\[
 a_+=\frac D{h^2}+\frac{\mu-v}{2h},\qquad
 a_-=\frac D{h^2}-\frac{\mu-v}{2h}.
\]

The interior numerical flux is \(a_+p_k-a_-p_{k+1}\). The absorbing
lower and upper fluxes are \(2Dp_0/h^2\) and \(2Dp_{N-1}/h^2\),
respectively. Sufficient uniform conditions for every transport coefficient
and explicit stay probability to be nonnegative are

\[
 \frac D{h^2}-\frac{1.1}{2h}\geq0,\qquad
 \Delta t\left(\frac{3D}{h^2}+\frac{1.1}{2h}\right)\leq1.
\]

The second expression covers an endpoint's absorbing flux plus its one
interior outflow; interior total outflow \(2D/h^2\) is smaller. The code
requires strict inequalities for the first two conditions and also checks
the boundary convex-combination condition. At \(h=0.05\),
\(\Delta t=0.0125\), the minimum rate is \(1.5\) and the worst outflow
CFL is \(0.60625\). Halving \(h\) and quartering \(\Delta t\) preserves
the conditions and the physical delay.

The first remaining-age bin is released at the end of a step; each other
age bin shifts toward release. The newly absorbed lower-boundary mass
\(\Delta t(2D/h^2)p_0\) enters the last age bin. The upper-boundary
mass is added to `escape`. For a fixed current state this entire update is a
nonnegative stochastic transition, although its coefficients depend on that
state through the controller. Therefore, if the initial state is a legal
law, induction gives

\[
 p_k^n\geq0,\quad A_j^n\geq0,\quad E^n\geq0,\qquad
 \sum_k p_k^n+\sum_j A_j^n+E^n=1
\]

in exact arithmetic, at every step. This proof includes refractory mass and
the finite-domain escape state; active mass alone is not conserved.

## 5. Reset deposition, its regularity, and the repaired coordinate error

Release at the fixed physical point \(a\) uses the cardinal cubic
B-spline

\[
 B_3(s)=\begin{cases}
 2/3-s^2+|s|^3/2,&|s|<1,\\
 (2-|s|)^3/6,&1\leq|s|<2,\\
 0,&|s|\geq2.
 \end{cases}
\]

The reset weights are proportional to
\(B_3((a-b^+-y_k)/h)\), using the **new** boundary
\(b^+=b+\Delta t v\). The code checks that its complete support always
lies inside the grid. On this full uniform lattice the weights are
nonnegative, sum to one, reproduce the first moment exactly, and have
physical variance \(h^2/3\). Thus

\[
 \sum_k w_k(b^+)(b^++y_k)=a.
\]

This is a smooth approximation of a Dirac reset. The coarse-grid variance
is \(0.0008333333333333333\), and is quartered by spatial refinement.
It is not an exactly point-reset finite Markov chain.

The original draft used \(w_k(b)\) after the law had advanced to the new
coordinate frame. That changes the physical release mean to
\(a+\Delta t v\). The fixed implementation uses \(w_k(b^+)\).
The retained negative control starts with unit mass in the front age bin:
at \(v=\pm0.6\) and \(\Delta t=0.0125\), the old expression has mean
error \(\pm0.0075\), while the fixed expression preserves \(a\) up to
roundoff. Both formulations conserve total mass, so a mass-only test would
have missed this error.

## 6. Smooth finite forward map and the scope of BP

In real arithmetic the cubic spline has matching value, first derivative,
and second derivative at its piecewise boundaries. At the central knot,
the implementation retains `signed.square()` rather than differentiating
an unnecessary squared absolute value; \(|s|^3\) itself is twice
continuously differentiable. The positive normalization denominator and
the full-support guard preserve this regularity. Its third derivative is
piecewise and is not continuous at the knots.

All frozen local fields are smooth in the admitted boundary interval:
the reset gap stays positive and all risk denominators are bounded away
from zero. Interior transport is polynomial in the current law and wall
velocity; the age shift is linear. With the mathematical sigmoid and
softplus, the finite forward recurrence and logits are therefore jointly
\(C^2\) in finite parameters, inputs, and a legal initial state. First-order
BP can differentiate this recurrence without a surrogate threshold
gradient. The running diagnostics use `min` and `max`; they are not part of
the classification objective and have no asserted \(C^2\) regularity.

Floating-point execution still requires finite intermediates. Stable
`torch.nn.functional.softplus` avoids the naive exponential overflow, but
does not protect arbitrary matrix products or logits against overflow.
The library's large-input linear softplus shortcut also differs by a tiny
amount from an exactly analytic softplus at its switch; the ideal
\(C^2\) theorem is not a proof of a particular backend's derivatives at
every implementation branch. The source-matched cloud gate checks actual
Torch first derivatives, all trainable parameter groups, an independent
NumPy recurrence, input derivatives, and finite forward/backward execution.
This note does not mark that gate passed in advance.

There are two distinct adjoints. Autograd gives the derivative of the
specified finite recurrence; convergence of that derivative to a continuous
moving-boundary PDE/control sensitivity is a separate numerical analysis
question. Smooth local fields do not by themselves establish the latter.

## 7. Boundary-only topology and parameter accounting

The trainable counts are

| Group | Parameters |
|---|---:|
| Lower-cell input weights, 4 by 5 | 20 |
| Cell biases | 8 |
| Two local gains per cell | 16 |
| Eight self-boundary and sixteen lower-to-upper links | 24 |
| Initial boundaries | 8 |
| Upper-boundary readout, 8 by 10 | 80 |
| Class offsets | 10 |
| **Total** | **166** |

Each cell reads its own full active/age law. Cross-cell edges carry only a
normalized scalar boundary. Upper cells have no raw-input weights and no
access to lower-cell law or local value vectors. The head sees only the
upper boundaries' time mean and final value. If all lower-to-upper links
are set to zero, upper initial states and their complete autonomous
recursion are independent of the input; induction proves that the logits
are input-independent and their input derivative is zero. The cloud cut
check verifies this exact structural prediction.

This architecture still carries a distribution inside each cell; it is
not a one-scalar-state network, and no reduction in training time or memory
relative to an SNN or Transformer follows from the boundary-only messages.

## 8. Numerical gates and conclusions not implied by these propositions

The independent NumPy review checks 34 boundary/grid pricing contracts
(maximum price error \(4.44\times10^{-16}\)), boundary-field derivatives
(maximum finite-difference discrepancy \(1.60\times10^{-10}\)), and ten
law/velocity/grid updates (maximum mass error \(4.44\times10^{-16}\)).
These checks support implementation details; the inequalities and induction
above establish the mathematical all-parameter-domain invariants. The
review records its source hash and explicitly does not execute Torch.

For a finite sequence and a fixed finite parameter point, the real
forward derivatives exist and are finite. Bounds on probability and
boundary do not imply a time-uniform gradient bound: a recurrence Jacobian
may contain large learned gains and links, and products over many steps can
grow or decay. Gradient clipping in a training pilot is an optimization
guard, not a proof of network contraction or absence of vanishing/exploding
gradients. The earlier same-step contractive vector-layer theorem applies
to its own constrained implicit architecture; it is not inherited by this
explicit temporal network.

The following evidence remains separate:

- Source-matched Torch/NumPy agreement, actual first-order BP checks, FP32
  behavior, and boundary-cut checks are numerical qualification gates.
- Spatial, clock, reset-deposition, and upper-cap errors are finite-model
  approximation errors. Age fields use midpoint quadrature while the queue
  is first-order age transport. The finite chain's exact Bellman values are
  not identified with the sampled continuous QVI fields.
- Refinement keeps the same physical delay and input horizon: halve space,
  quarter the time step, repeat each input sample four times, copy only
  trainable parameters, and rebuild all grid/age buffers. Reporting
  successive differences and escape mass does not by itself prove a global
  convergence theorem or a converged task score.
- The original half-line QVI has no upper absorbing exit. The experiment
  must report `escape`; a small finite-horizon escape probability supports
  the numerical truncation only on that evaluated domain and horizon.
- Validation task performance, seed robustness, compute-matched baselines,
  held-out generalization, multimodal scaling, and a useful general
  replacement for BP are additional empirical or theoretical questions.

The established result is a smooth, positive, probability-conserving finite
temporal network whose local observations and admissible boundaries have a
consistent, explicitly solved Brownian reset-QVI interpretation. It is not
the original He–Xiong financial model with an added reset rule, and it is
not a proof that the coupled network is a globally optimal neuron policy.
