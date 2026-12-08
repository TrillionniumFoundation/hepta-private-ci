# Globally defined population with positive transmission delay

This directory supplies a new, explicitly modified continuous-population
model. A positive transmission delay delta is added to the flux feedback,
independently of positive refractory time d:

\[
\tau_i\dot q_i=\beta_i+\sum_j B_{ij}b_j(t)
   +\sum_jW_{ij}J_j(t-\delta)-b_i(t),
\qquad
b_i=\ell_i+(u_i-\ell_i)\operatorname{sigmoid}(q_i).
\]

The active density follows zero-drift diffusion with a fixed reflecting upper
endpoint, a moving absorbing lower endpoint b, and reinjection at fixed a after
the refractory delay. The active density and refractory-age history remain
part of the state. This is a declared extension of the earlier model; no
frozen audio implementation is changed by these files.

## Result

Under the explicit admissibility conditions in `THEORY.md`—finite network,
positive D/tau/d/delta, strict guards ell<u<a<L, Lipschitz initial densities,
compatible bounded continuous flux histories, and finite B/W—the modified
continuum model has a unique global solution in the stated continuous-density,
bounded-flux-on-finite-intervals class. The theorem allows signed, cyclic B and
W matrices for existence. It does not claim global attraction or a uniform
flux bound as time tends to infinity.

The proof supplies its linear moving-boundary step instead of assuming it:

1. A reflected Gaussian kernel and a boundary single-layer potential yield a
   second-kind Volterra equation for the actual absorption flux.
2. The two one-sided derivative jumps have coefficients -1/(2D) and +1/(2D).
   An exterior Neumann energy argument proves that the constructed density
   has absorbing value zero, closing the converse from the flux equation to
   the PDE boundary condition.
3. The Volterra kernel is bounded by c/sqrt(t-s), giving an explicit finite
   Mittag-Leffler bound over an entire prescribed slab. A separate Gaussian
   derivative estimate propagates the W1-infinity density bound needed for
   the next slab.
4. Slabs have the fixed positive length min(delta,d_i). Both the transmitted
   flux and reinjection source are then already known. The current B-coupled
   boundary ODE is globally Lipschitz, followed by the proved linear PDE step.
   Finitely many slabs cover every finite horizon.

Mass conservation and positivity are derived from the constructed solution.
They imply the cumulative bound integral_0^T J_i <= 1+T/d_i and absolute
continuity of cumulative population spikes. They do **not** imply the false
pointwise bound J_i<=1/d_i.

The analytic theorem was independently checked by another agent, including
the signs, factors, compatibility, derivative continuation, and original
mathematical references. That review is recorded separately. This is not a
machine-checked proof or a claim of a new general delay method.

## Concrete inherited operating point

A direct-boundary two-layer example uses

\[
\ell=-2,\quad u=4/5,\quad a=9/10,\quad L=D=1,
\quad d=351/200,\quad\delta=1/10,\quad \tau=50,
\]

\[
W={45\over8}I,\qquad
B=\begin{pmatrix}0&0\\1/10&0\end{pmatrix},\qquad
\beta=(-5/2,-12/5),\qquad b^*=(-1,1/2).
\]

The stationary rates are (4/15,8/15). Constant histories at those rates and
the corresponding piecewise-linear stationary active densities satisfy the
initial compatibility and mass conditions. The controller equation vanishes
at the selected equilibrium. The mobilities are 9/14 and 15/56, so the two
effective controller times exceed 50.

The old scalar full-frequency bounds, respectively less than 0.878371 and
0.937242, remain valid: delayed feedback multiplies each loop by exp(-s/10),
whose modulus is at most one for Re(s)>=0. The strictly lower-triangular B
does not change the diagonal characteristic roots. The previous two-unit
cross-flux example with B=0 similarly retains its 0.95390408 row-sum bound.
These statements concern the specified equilibria and prior certificates;
they do not assert stability of every branch combination or arbitrary
recurrent mixtures of B and W.

Stationary folds and fixed-boundary C/h values are unchanged by transmission
delay. The C/h functions remain frozen-parameter readouts in a time-varying
population, rather than true nonstationary future values. A delay does not
make a folded equilibrium map globally single-valued or differentiable.

## Numerical verification and its limits

`reflected_volterra.py` implements the analytic kernel and piecewise-linear
product integration of its weak singularity. The verification uses only
deterministic mathematical examples; it reads no dataset and performs no fit.

For the three stationary boundaries -1, 0, and 1/2, the exact constant fluxes
are recovered on a 1024-interval Volterra grid with maximum absolute error
6.768905221887778e-7. For the nonmonotone prescribed boundary

\[
b(t)=-0.7+0.12\sin(2\pi t/T)+0.05t,\qquad T=0.8775<d,
\]

the 512-to-1024 and 1024-to-2048 flux differences are 2.3067322664660495e-5 and
1.1497638333635152e-5. This is a finite resolution check, not a proved numerical
convergence order. Flux ranges from approximately 0.2300 to 0.4155.

An independent discretization uses the existing conservative ALE finite-volume
solver, with the prescribed boundary imposed exactly. Because T<d, all
reinjection on this interval comes from a known constant initial-age profile.
It is compared with the Volterra flux, not with its own discrete equation:

| Active cells | Refractory bins | Time steps | Relative flux L2 error | Absolute cumulative-emission error |
| ---: | ---: | ---: | ---: | ---: |
| 32 | 128 | 64 | 0.006834030815283937 | 0.0005507246763245544 |
| 64 | 256 | 128 | 0.0032850801207259346 | 0.000158211042262435 |
| 128 | 512 | 256 | 0.0016427332179766556 | 0.00005891200302443611 |

Maximum mass drift is below 2e-15, all masses remain positive, the prescribed
boundary error is below 4.5e-16, and the source-release error is zero. The
comparison reports actual conserved emissions separately from the old
instantaneous numerical flux; their finite-step equality is not assumed.

The Gaussian source-erfc identity agrees with independent numerical integration
to 5.6e-17. The elementary reflected-kernel envelope is attained at its known
maximizing argument. For the moving example, the analytic full-slab bound is
253.28666934747736, compared with an observed maximum flux around 0.4155. Its
purpose is finite continuation, and it is deliberately conservative. Repeated
continuation bounds need not be practical numerical estimates.

The PDE comparison validates the linear kernel's geometry, sign, and scale.
It is **not** a full simulation of the newly delayed nonlinear network and is
not a continuum limit or global numerical stability certificate. An initial
verification attempt reached JSON export but failed because NumPy booleans
were not serializable. Converting those flags to native booleans fixed the
exporter; formulas, grids, cases, and diagnostic thresholds were unchanged.

## Files and reproduction

| File | Role |
| --- | --- |
| `THEORY.md` | Assumptions, linear heat-potential proof, method of steps, mass and spectrum results |
| `reflected_volterra.py` | Kernel, explicit bounds, and prescribed-boundary product integration |
| `verify_linear_construction.py` | Data-free stationary, moving-boundary, and independent PDE comparisons |
| `RESULTS.json` | Complete measured numerical receipt and source identities |
| `INDEPENDENT_REVIEW.md` | Independent proof review, including explicit recalculation of constants |
| `INDEPENDENT_REVIEW.json` | Independent review scope and source identities |
| `MANIFEST.json` | Final file identities; excludes itself from its content list |

From this directory, with NumPy and SciPy available:

```bash
python verify_linear_construction.py --output RECHECK.json
```

The output path must not exist. The verifier imports the frozen sibling
`population_operator/finite_volume.py` solely for the independent PDE
comparison. It records that dependency's hash. No network access is needed
for reproduction.

## Remaining boundary of the result

The original zero-transmission-delay continuum feedback problem is still
outside this argument. Setting delta to zero destroys the fixed-slab causal
decomposition; the proof provides no delay-uniform estimate that would justify
that limit. The unchanged zero-delay audio experiment therefore cannot inherit
this theorem by implication. A delayed numerical implementation would need an
actual transmission-history buffer, corresponding derivative checks, and its
own empirical qualification. The theorem also supplies no finite moment
closure, no global steady-state gradient bound, and no training-time advantage.

Primary sources and exact locations are provided in `THEORY.md`: Lee's 2018
single-layer jump relation and the distinct delayed-NNLIF work of Caceres,
Roux, Salort, and Schneider. Their prior methods are acknowledged; the mixed
boundary/reset/controller construction is proved here for its stated scope.
