# A C1 discrete moving law on the final compact QVI domain

This is a separate reference implementation for the new temporal prototype.
It keeps the same Brownian generator, deterministic refractory delay and fixed
physical reset as `../moving_boundary/`. The only numerical changes are
centred positive fluxes and a cardinal cubic B-spline reset deposit. The
previously qualified upwind implementation is unchanged.

### Historical midpoint injection versus the later temporal-network rule

The source/results sealed here use midpoint-wall reset deposition. The spline
has the correct first moment `a-b_mid` in that frame; when the completed law
is interpreted in the end frame, its release mean is instead
`a+b_new-b_mid`. Thus this version has an O(dt) moving-source position bias
(approximately `dt*b_dot/2`), despite its positive C2 deposit and convergence.
Constant-wall FPT/renewal tests are unaffected because the frames coincide.

The later `../qvi_temporal_network/neuron.py` and independent
`numpy_oracle.py` use the NEW boundary for the end-of-step release, eliminating
this physical first-moment bias. Their pure-release qualification checks that
stronger property. The continuous PDE remains the same; its numerical source
time convention is now explicit. This historical note changes no sealed code,
protocol or numerical result.

## 1. Full parameter domain, not a sampled safety claim

Fix

\[
\mu=-0.5,\quad \sigma=0.25,\quad D=\sigma^2/2=0.03125,
\quad r=0.5,\quad q=1,\quad a=0.2,\quad\tau=0.1.
\]

Use the boundary directly as state:

\[
b\in[B_-,B_+]=[-0.45,-0.05],\quad
b_*=B_-+0.4\,\mathrm{sigmoid}(z),\quad
\dot b=1.5(b_*-b).
\]

The continuous vector field points inward at both endpoints, so the interval
is invariant. For the explicit boundary update, invariance also follows from
`b_next=(1-1.5 dt)b+1.5 dt b_target` whenever `0<=1.5 dt<=1`: it is a convex
combination of points in the interval. A different time integrator must retain
the corresponding invariant-domain property.

Consequently

\[
|\dot b|\le0.6,\quad
\mu-\dot b\in[-1.1,0.1],\quad
g=a-b\in[0.25,0.65].
\]

These bounds do not require a bound on the neural drive `z`, provided it is
finite and the sigmoid is evaluated stably. They do not prove contraction or
uniformly well-conditioned long-horizon training for arbitrary weights.

### Exact inverse compilation into the local QVI family

The Brownian QVI has `kappa=0.9442719099991588`. At a target boundary let

\[
I_b=\frac q r\left(b+\frac{\sigma^2\kappa}{2r}\right),\quad
C_b(a)=\frac q{r\kappa}[\kappa(a-b)+e^{-\kappa(a-b)}-1],
\]

and compile the event cost

\[
c(b)=e^{-r\tau}[I_b+C_b(a)]-I_b.
\]

Its derivative on the entire declared positive-gap interval is

\[
c'(b)=-\frac q r[1-e^{-r\tau}e^{-\kappa(a-b)}]<0.
\]

Thus endpoint evaluation proves the **whole** cost interval is positive:

\[
c(b)\in[0.05109052499694805,\ 0.3505809914007449].
\]

Additional numerical inversion through the existing Lambert-W QVI solution
recovers boundaries `-0.45,-0.25,-0.05` to at most `1.11e-16`. This is an exact
reparameterization of a declared family of locally optimized cost contracts.
It does not show that arbitrary boundaries solve an externally fixed cost
problem, or that a coupled neural task objective is globally optimal.

## 2. Centred Brownian flux and its positivity domain

For moving margin `y=x-b(t)>0`, the physical Brownian law has drift
`v=mu-b_dot`. With spatial width `h`, the centred finite-volume rates are

\[
k_+=D/h^2+v/(2h),\qquad k_-=D/h^2-v/(2h).
\]

The absorbing half-cell endpoints have outward rate `2D/h^2`. No advective
boundary term is added because the continuum Dirichlet density is zero at
the wall. The right endpoint is numerical truncation only; its escape
probability is recorded in a separate ledger.

For the prototype `h=0.05`, `L=2`, `dt=0.0125`, and eight age cells:

\[
\mathrm{Pe}=\frac{|v|h}{D}\le1.76<2,\quad
\min(k_+,k_-)\ge1.5>0,
\]

\[
\Delta t\max\left(2D/h^2,\ 3D/h^2+|v|/(2h)\right)
\le0.60625<1.
\]

Thus every active Euler coefficient is nonnegative on the complete compact
domain. Age advection has Courant number one (`tau/dt=8`); a release is
deposited at the current margin `a-b`, while a left hit enters age zero.
The full active+age+escape mass is conserved. This domain has a uniformly
positive reset gap, so the blocked-release branch never occurs.

The centred rates are affine in `b_dot`, including where the coordinate
drift changes sign. They avoid the upwind `max` kink. They would cease to be
positive outside the declared Peclet domain; the implementation refuses such
inputs instead of silently clipping rates.

## 3. C2 reset deposition

At spatial centres `y_i=(i+1/2)h`, define

\[
w_i(g)=B_3((g-y_i)/h),\qquad
B_3(u)=
\begin{cases}
(4-6u^2+3|u|^3)/6,&|u|<1,\\
(2-|u|)^3/6,&1\le |u|<2,\\
0,&|u|\ge2.
\end{cases}
\]

This cardinal cubic basis is nonnegative and C2. At `|u|=1` both pieces have
value `1/6`, matching first derivative of magnitude `1/2`, and matching second
derivative `1`; at `|u|=2` value and both derivatives vanish. The join at zero
also has matching derivatives. Hence a support-index change does not create
a mathematical derivative jump. The reference evaluates the finite sum over
all cells, so it does not need a `floor` operation at all.

For the declared interior support,

\[
\sum_iw_i(g)=1,\qquad \sum_i y_iw_i(g)=g.
\]

These identities follow directly by adding the four cubic polynomial weights
on each unit interval. The gap bounds `0.25<=g<=0.65` are strictly inside
`2h<g<L-2h`, so all four potentially nonzero basis functions are represented
on the numerical grid. No renormalization or boundary clipping is used.
The same positive kernel initializes an active point mass, introducing a
controlled spatial approximation that disappears with grid refinement. Its
deposited variance about the physical reset is exactly `h^2/3`; at finite
`h` this is a spread numerical representation of a point reset, not an exact
Dirac mass. The independent Brownian refinement checks include this error.

For a Torch implementation that also needs second derivatives, write the
inner quadratic term explicitly as `u*u`; an implementation through
`abs(u)*abs(u)` can select an incorrect second autodiff derivative at `u=0`
even though the mathematical function is C2. First-order derivatives are
continuous in either algebraic form. This NumPy reference returns the exact
first and second polynomial derivatives explicitly.

## 4. Minimal API and one-step derivatives

```python
from law import Contract, Law

p = Contract()  # the final fixed Brownian/reset parameters above
state = Law(p, wall=b_path, wall_velocity=b_dot_path,
            length=2., spacing=.05, age_cells=8)
state.initialize_active_atom(physical_initial_x)
state.step()
```

The initial margin must also satisfy the cubic support condition. The module
stores active and elapsed-age **masses**. The controller supplies a coherent
wall path/velocity; each step evaluates them at its midpoint. Remaining
refractory times for value fields are `tau-state.age`. Only the grid and delay
declared in advance are differentiated as fixed structure; changing the
integer age-cell count is not a differentiable delay-learning mechanism.

The law step is C2 in the finite interior kinematic inputs `b_mid,b_dot_mid`
and polynomial/linear in current masses, as long as the strict domain remains
satisfied. At fixed current masses, write release rate `ell=h_last/dt`. Then

\[
\frac{\partial m_i^{next}}{\partial b_{mid}}
=-\Delta t\,\ell\,w_i'(a-b_{mid}).
\]

For each interior face the derivative of its signed current is

\[
\frac{\partial (k_+m_i-k_-m_{i+1})}{\partial\dot b_{mid}}
=-\frac{m_i+m_{i+1}}{2h}.
\]

Apply opposite signs to its two incident cells and multiply by `dt`. The
endpoint killing rates do not depend directly on `b_mid` or `b_dot_mid`.
Indirect effects through previous masses, control feedback, initial physical
position and the moving frame must still be differentiated by the temporal
graph. These local formulas are useful independent checks of that graph;
they are not a complete temporal adjoint.

## 5. Compatible local C/R observations

At fixed moving grid coordinate `y>0`, the Call advantage is

\[
C_A(y)=\frac q{r\kappa}[\kappa y+e^{-\kappa y}-1],
\]

which is independent of `b` in this compiled-cost family. Let
`H_a=e^{-kappa(a-b)}`, `psi_a=2H_a-H_a^2`,
`A(b)=[1-exp(-r tau)psi_a]^-1`. Then

\[
R_A(y;b)=A(b)[2e^{-\kappa y}-e^{-2\kappa y}],\qquad
A'(b)=2e^{-r\tau}\kappa H_a(1-H_a)A(b)^2.
\]

For remaining refractory time `s`, use the actual frozen phase continuation

\[
C_R(s;b)=e^{-rs}U_b(a)-I_b,\qquad
R_R(s;b)=e^{-rs}R_b(a).
\]

In particular `partial_b C_R=(q/r)[exp(-rs)H_a-1]` and
`partial_b R_R=exp(-rs)[A' psi_a+2A kappa H_a(1-H_a)]`.
These values and derivatives use the same generator/reset contract as the
law, with no surrogate neuronal generator. Their meaning remains the
instantaneous **frozen local contract**. For a future moving-feedback value,
the time derivative and future release-time continuation described in
`../moving_boundary/README.md` remain necessary.

## 6. Executed independent checks and numerical limits

The qualification uses the independent exact Brownian image-kernel and
multi-event renewal oracle in `../moving_boundary/analytic_oracle.py`.
It checks three spatial refinements with the deterministic delay resolved
by `M=8,32,128` age cells and `h=0.05,0.025,0.0125` respectively.

| Executed check | Result |
|---|---:|
| Maximum total mass error | 5.11e-15 |
| Minimum cell mass | 0 |
| Maximum numerical right escape probability | 2.77e-11 |
| B-spline partition-of-unity error | 6.66e-16 |
| B-spline first-moment error | 5.55e-16 |
| Largest first-derivative finite-difference error at knots/interior | 4.33e-9 |
| Pre-release density L1 error, coarse/intermediate/fine | 0.03539 / 0.00976 / 0.00250 |
| Pre-release hit-probability error, fine | 0.00032081 |

At `t=2`, expected-event errors are:

| Constant boundary | h=0.05 | h=0.025 | h=0.0125 |
|---|---:|---:|---:|
| -0.45 | 0.0301233 | 0.0076448 | 0.0019189 |
| -0.25 | 0.0537701 | 0.0136693 | 0.0034318 |
| -0.05 | 0.1248899 | 0.0320708 | 0.0080725 |

The proposed coarse prototype has measurable time/spatial discretization
error. These examples show consistent refinement; they do not identify its
coarse law with exact Brownian dynamics or prove a convergence order for
every possible feedback path. The retained output also records refractory
mass errors, both extreme wall-velocity steps, three refusal checks, and
all source hashes. The script refuses to overwrite its existing result.

This completes the declared positive smooth **discrete forward-law** domain.
Task learning, temporal gradient validation, feedback stability, hardware
performance and any global optimal-control theorem are separate claims.
