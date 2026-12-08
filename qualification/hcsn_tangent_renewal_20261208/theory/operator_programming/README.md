# Direct programming of an observed population controller

For one explicitly observed subproblem, the guarded population network's
controller weights can be recovered **without BP or an optimizer**. This
directory derives that subproblem, implements a compiler with a restricted
input interface, checks rank, and replays the entire density/age/boundary
network with its compiled weights.

This is an exploratory constructive experiment performed **after** observing
the frozen 30-update BP demonstration in `../population_operator/`. That study
reduced the trajectory loss but did not recover the teacher's parameter values.
Its code, protocol, outcome, and negative parameter-recovery result remain
unchanged. The present experiment uses a different solution method and is not
a pre-registered comparison of arbitrary learning algorithms.

## 1. What information makes direct compilation possible?

The sparse two-population controller is

\[
 \tau_i\frac{q_i^{n+1}-q_i^n}{\Delta t}
 =b_{0i}+W_{ii}J_i^n+B_{i0}b_0^n+u_i^n-b_i^n,
\]

where only `W[0,0]`, `W[1,1]`, and `B[1,0]` are unknown; `B[0,0]=0` and all
other connections are fixed zero. The guard coordinate is observable from
the boundary:

\[
 q_i^n=\log\frac{b_i^n-\ell}{u-b_i^n}.
\]

Given the complete `b` and controller-flux trajectories, every feature on the
right is known. The unknown parameters enter affinely even though the full
population's dynamics are nonlinear. Thus the controller equation itself
supplies a linear inverse problem.

`PROGRAMMING_INPUT.json` exposes only:

- Post-step boundaries for both populations at all 80 times.
- Emitted event mass divided by the time step for both populations.
- External input sequence, initial boundary, controller times and baselines.
- Time step, upper physical boundary, guard endpoints and the sparse topology.

The compiler's input does not contain teacher weights, any teacher activity
density, any refractory-age history, diffusion or reset constants, gradients,
or task labels. Its source has no dependency on the population simulator.
The separate validation driver knows the synthetic teacher parameters solely
to regenerate the declared target and evaluate recovered values.

This is still **full-trajectory supervised system identification**. Complete
target trajectories are much richer information than class labels or a task's
terminal loss. The compiler is not a zero-supervision method or a generic
replacement for end-to-end learning.

## 2. Correct time alignment of the observed flux

The implemented population scheme advances its controller using the old-state
instantaneous flux

\[
 J_i^n=\lambda(b_i^n)m_{i,0}^n,\qquad
 \lambda(b)=\frac{2D_i}{(L-b)^2h^2}.
\]

However, the public target record contains the **conservative emitted mass**
from each implicit activity step:

\[
 \frac{E_i^{n-1}}{\Delta t}
 =\lambda\!\left(\frac{b_i^{n-1}+b_i^n}{2}\right)m_{i,0}^n.
\]

These two flux values cannot be substituted for one another without a
geometric correction. Eliminating the unobserved first-cell mass gives

\[
 \boxed{J_i^n=\frac{E_i^{n-1}}{\Delta t}
 \left(\frac{L-(b_i^{n-1}+b_i^n)/2}{L-b_i^n}\right)^2.}
\]

The diffusion constant and cell width cancel. This identity concerns the
declared numerical scheme; it is not a general identity between instantaneous
and time-averaged flux in the continuum model.

The compiler uses controller rows `n=1,...,79`. It drops row `n=0`, whose
pre-step flux has no preceding emitted-flux observation. The initial boundary
is sufficient for the correction in row 1. Teacher density or age states are
not needed. An independent check against the simulator's old-state flux
confirms the reconstruction to floating-point roundoff.

## 3. Linear system and exact identifiability condition

Form the known response

\[
 Y_i^n=\tau_i(q_i^{n+1}-q_i^n)/\Delta t
       -b_{0i}-u_i^n+b_i^n.
\]

For each observed step, the two design rows are

\[
 X_{n,0}=(J_0^n,0,0),\qquad
 X_{n,1}=(0,J_1^n,b_0^n),
\]

with coefficient vector `theta=(W00,W11,B10)`. Stacking 79 steps yields
`X theta = Y` with 158 rows and three columns.

For exact consistent data, **rank(X)=3 is sufficient and necessary for unique
recovery of these three unconstrained coefficients**. If `X` has full column
rank, the unique least-squares solution equals the data-generating controller
coefficients in exact arithmetic. This follows directly by subtracting two
solutions and observing that the nullspace is trivial. A finite-rank check is
performed on the actual supplied trajectory; the method does not assume that
all input signals excite the parameters independently.

The implementation calls `numpy.linalg.lstsq` once with `rcond=None`. It adds
no ridge penalty, parameter projection, backward solve, gradient update, or
learned correction. It reports all singular values, raw condition number and
equation residuals. The stated unknown topology is part of the model supplied
to the compiler, rather than inferred from data.

## 4. Actual result

`PROGRAMMING_RESULT.json` records the original execution. Its source hashes
identify this compiler, its exact observation input, the exploratory protocol,
and the unchanged prior BP artifacts.

| Quantity | Result |
| --- | ---: |
| Design shape | `158 x 3` |
| Numerical rank | `3` |
| Singular values | `6.6571270302, 3.4067631201, 0.04486533579` |
| Raw 2-norm condition number | `148.38018957` |
| Compiled `W[0,0]` | `0.35000000000000037` |
| Compiled `W[1,1]` | `0.4499999999999979` |
| Compiled `B[1,0]` | `0.19999999999998241` |
| Maximum parameter error to teacher | `1.76e-14` |
| Maximum boundary error on complete replay | `1.11e-16` |
| Maximum emitted-flux error on complete replay | `1.89e-15` |

The replay advances the **full** activity density, refractory-age history and
boundary from the original declared initial state for all 80 steps. It does
not replay the controller alone, interpolate the teacher trajectory, copy the
teacher's hidden states, or replace the numerical flux by its target value.
Each step computes its own density-dependent flux. All conservation,
nonnegativity and guard checks pass.

The full-rank result establishes that this particular complete noiseless
trajectory does identify the three coefficients within the declared model.
The earlier fixed 30-step optimizer's failure to recover the same coefficients
therefore was not evidence of a mathematical nonidentifiability theorem. The
original BP experiment remains useful evidence that finite-horizon gradients
work and its frozen final iterate did not recover the true parameters.

## 5. Separate cost accounting

The recorded illustrative single-run CPU wall times are:

| Stage | Seconds |
| --- | ---: |
| Load the existing target record and protocol | `0.000975` |
| Regenerate the complete synthetic teacher once | `0.074031` |
| Reconstruct controller flux, diagnose rank, solve once | `0.000879` |
| Full population forward replay with compiled weights | `0.084602` |

The pre-existing 30-update BP demonstration reported approximately `4.876`
seconds, including its pre-fit finite differences and all updates. These
different workloads and single executions are not a controlled general
training-speed benchmark. They show that a tiny, fully observed affine
controller inverse problem can be solved with one small linear algebra call,
after obtaining its full target trajectories. Target acquisition is included
as a separate visible cost rather than treated as free.

The experiment does not quantify acquisition cost for real neuronal data,
full multimodal models, inaccessible hidden trajectories, or a teacher that
is expensive to run. It makes no general hardware-efficiency claim.

## 6. Where the direct compiler does and does not apply

The algebraic method relies on known controller form, fixed sparse topology,
known time/geometric/controller constants, full boundary observations, and
observed flux sufficient to recover the controller's actual time alignment.
It also relies on a full-rank design. Near-constant or redundant trajectories
can make the design rank deficient or poorly conditioned.

Measurement noise is a separate unresolved issue. Recovering `q` becomes
sensitive near the guard endpoints, and differencing `q` scales noise by
`1/dt`. The reported raw condition number is specific to the current feature
scales. No noisy robustness experiment, regularized model selection, or
uncertain-topology inference is claimed here. Time-integrated controller
equations could avoid direct time differences in a future variant, with their
own rank and noise analysis.

The compiler does not learn an upstream encoder from class labels, discover
the hidden activity/age state from a boundary message alone, create the dual
channel value laws, or turn general nonlinear model optimization into a
linear problem. The affine controller structure and complete observations
enable the result. It is a supervised algebraic operator compiler, outside
the strict WeightCode protocol that excludes target-label solvers.

## 7. Reproduction

The standalone compiler requires Python and NumPy only:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  python compile_controller.py PROGRAMMING_INPUT.json --output COMPILE_REPLAY.json
```

The full verification additionally requires SciPy and the sibling
`population_operator` directory:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python verify_programming.py --output PROGRAMMING_REPLAY.json
```

The verification regenerates the same deterministic public input from the
unchanged source target record. It preserves the original BP files and records
their hashes before and after execution. Different wall times on replay are
expected; source inputs and mathematical outcomes remain inspectable.
