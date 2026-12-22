# Finite-grid semidiscrete ODE and the fully discrete step

This result is separate from the half-line theorem in `README.md` and from
numerical convergence. It includes the finite spatial cap and escape state.

## 1. State and rates

For each cell retain spatial cell masses \(p_0,\ldots,p_{N-1}\), remaining
age compartment masses \(A_0,\ldots,A_{m-1}\), escape mass \(E\), and
boundary \(b\). Let \(h=L/N\), \(d=\tau/m\), and
\(D=\sigma^2/2\). The local observations and boundary controller are
exactly the finite-grid fields and finite-weight feedback described in
`../qvi_temporal_network/THEORY.md`.

For \(v=\dot b=\alpha(T-b)\), put

\[
 a_+=D/h^2+(\mu-v)/(2h),\qquad
 a_-=D/h^2-(\mu-v)/(2h),\qquad r_0=2D/h^2.
\]

Internal spatial transitions go right at \(a_+\) and left at \(a_-\).
The left endpoint transfers to the last age compartment at rate \(r_0\),
and the right endpoint transfers to escape at the same rate. Escape is
absorbing. Each age compartment shifts toward release at rate \(1/d\).
The front compartment releases at rate \(1/d\), deposited into active
cells with the nonnegative unit-mass cubic B-spline weights \(w(b)\)
at the **current** boundary, as required for a continuous-time generator.

The semidiscrete age equations are

\[
 \dot A_j=(A_{j+1}-A_j)/d\quad(j<m-1),\qquad
 \dot A_{m-1}=r_0p_0-A_{m-1}/d.
\]

The active equation has the conservative spatial flux divergence, minus
endpoint absorption, plus \((A_0/d)w(b)\); \(\dot E=r_0p_{N-1}\).
Together these define a conservative finite Markov generator \(Q(b,v)\).

Assume the full reset spline support remains inside the grid and

\[
 D/h^2-(|\mu|+\alpha(B_+-B_-))/(2h)\geq0.
 \tag{S1}
\]

Then every off-diagonal rate is nonnegative. At the current grid,
\(h=.05\), \(d=.0125\), the minimum interior rate is \(1.5\).

## 2. Global existence and uniqueness of the semidiscrete ODE

For fixed finite parameters and locally bounded piecewise continuous input,
the finite-dimensional vector field is measurable in time and locally
Lipschitz in state. In fact its state dependence is C2 on the admitted domain:
local field denominators stay positive, the spline is C2 on its full
support, and the ideal sigmoid/softplus functions are smooth. The explicit
dependence of \(Q\) on \(v=F(b,\rho)\) creates no implicit algebraic
equation; substitute the controller into the rate formulas.

Local Carathéodory/Picard existence and uniqueness follows. The product of
the boundary box and probability simplices is invariant:

- At \(b=B_-\), \(\dot b\geq0\), and at \(b=B_+\),
  \(\dot b\leq0\).
- At any zero probability coordinate, its outgoing term vanishes and all
  incoming terms are nonnegative.
- The derivative of the sum of active, age, and escape masses is zero.

Equivalently, sufficiently small forward Euler steps are stochastic maps
and preserve the box; their local limit has the same invariance. Thus the
solution remains in a compact set. Its vector field and local state
Lipschitz constants remain bounded there on each finite time interval, so
the local solution cannot have a finite maximal lifetime. It extends
uniquely to every \(t\geq0\).

For completeness, after this law is solved the associated finite-state
inhomogeneous Markov chain has uniformly bounded exit rate

\[
 \Lambda_h\leq
 \max\left\{3D/h^2+(|\mu|+M)/(2h),\,1/d\right\},
 \quad M=\alpha(B_+-B_-).
\]

Uniformization by a Poisson process of rate \(\Lambda_h\) proves
nonexplosion. This finite-grid argument does not require a small feedback
gain or a time-step CFL, only (S1) for nonnegative centered spatial rates.

### The age ODE is not an exact fixed delay at finite m

The semidiscrete compartment chain has an Erlang-distributed refractory
residence time, with mean \(md=\tau\). It does not have the pathwise
inter-event lower bound \(\tau\) enjoyed by the continuum deterministic
delay model. Its nonexplosion follows from bounded finite-state rates.
Asserting the strict-delay event-count bound for this finite ODE would be
incorrect. The deterministic age queue in the fully discrete implementation
has a different finite-time interpretation, described next.

## 3. Fully discrete positivity and interval invariance

For an explicit step of size \(\Delta\), sufficient conditions are

\[
 \alpha\Delta\leq1,\qquad \Delta/d\leq1,\qquad
 \Delta\{3D/h^2+(|\mu|+M)/(2h)\}\leq1.
 \tag{S2}
\]

First update the spatial masses with the conservative endpoint fluxes.
Transfer newly absorbed lower mass into the last age bin and upper mass
into escape. Shift age mass with Courant number \(\Delta/d\), and
release \((\Delta/d)A_0\) into a unit-mass positive reset stencil.
All coefficients are nonnegative, and total mass is unchanged.

The implementation takes \(\Delta=d\), for which the age update is an
exact shift of the discrete queue. The wall step is the convex combination
\(b^+=(1-\alpha\Delta)b+\alpha\Delta T\). Released mass belongs
to this end-of-step frame, so its stencil is \(w(b^+)\). Its physical
first moment is exactly \(a\). Using \(w(b)\) at this point would
instead reset at \(a+\Delta v\); the retained negative control is in
`../temporal_audit/RESULTS.json`.

Using \(w(b^+)\) rather than \(w(b)\) makes this a particular positive
step with a staggered reset evaluation, not literally forward Euler of
every term of the preceding semidiscrete ODE. For a fixed spatial and age
grid it is a consistent first-order variation as \(\Delta\to0\),
because the stencil is differentiable and \(b^+-b=O(\Delta)\). That
observation supplies no uniform error constant when all grid scales change
together and does not prove convergence of the actual refinement protocol.

At the current grid, the spatial outflow CFL is \(0.60625\), the boundary
coefficient is \(0.01875\), and the age Courant number is one. Therefore
the implemented step preserves the boundary interval, nonnegative law,
and total active+age+escape probability for all finite real parameter
values. Floating-point overflow and rounding are numerical qualification
issues rather than counterexamples to these exact-arithmetic invariants.

## 4. What remains separate

Finite-dimensional global uniqueness does not imply uniform constants as
\(h,d\to0\); the generator rates grow as \(h^{-2}\) and \(d^{-1}\).
It does not prove convergence of densities, hit measures, gradients, or
task predictions. The half-line law proof uses a different, uniform
probabilistic argument and has no artificial upper absorbing state. A
complete numerical-limit result must connect these two objects explicitly.
