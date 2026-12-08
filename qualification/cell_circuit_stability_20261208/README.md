# Cell circuit gain bounds: a conditional research result

This standard-library Python module checks externally supplied rational gain
bounds. It does not extract Lipschitz constants from a GRU, Hepta Neuron,
checkpoint or production circuit. Passing the arithmetic check does not establish
that its inputs describe an actual model, or that a product execution is stable.
No production admission, routing or state owner is changed.

The follow-up [SWITCHING.md](SWITCHING.md) proves a conditional tracking bound
for changing versions, with exact counterexamples to per-version stability
and to nonuniform contraction. Its frozen plan, six tests and experiment are
separate from the original fixed-version study below.

## Run

From this directory, using Python 3.10 or newer:

```sh
python -m unittest -v test_stability
python experiment.py
```

`python stability.py input.json` checks a supplied matrix. Use integers or strings
such as `"3/4"` or `"0.75"`; binary floating-point JSON numbers are rejected.
The JSON fields are `matrix`, `weights`, `kappa`, and optional `epsilon`.
Exit codes: 0 means the inequality passed, 1 means it failed, 2 means invalid input.
All comparisons and experimental recurrences use `fractions.Fraction`.
Approximate errors are display-only; the reported thresholds are checked exactly.

## Synchronous fixed-input theorem and proof

Let each X_i be a Banach space, and let D_i be a nonempty closed subset of X_i.
Let D be the finite product of the D_i. Fix the input, parameters, graph,
projections and execution version. Assume F maps D into D and, for every x,y in D,

\[
 \|F_i(x)-F_i(y)\|_i \leq \sum_j A_{ij}\|x_j-y_j\|_j, \qquad A_{ij}\geq0.
\]

Suppose v_i>0 and 0<=kappa<1 satisfy Av<=kappa v componentwise. Define

\[
 \|x\|_v=\max_i\frac{\|x_i\|_i}{v_i}.
\]

The finite product D is complete in the induced metric. For each component,
the gain inequality gives `||F_i(x)-F_i(y)||_i/v_i <= kappa ||x-y||_v`.
Taking the maximum proves contraction. Banach's fixed-point theorem gives a
unique fixed point x* in D and, for the synchronous recurrence x[t+1]=F(x[t]),

\[
 \|x[t]-x^*\|_v\leq\kappa^t\|x[0]-x^*\|_v.
\]

The checker verifies only Av<=kappa v. The gain bounds, nonempty closed domain,
self-map property and fixed-version assumptions remain external obligations.
It makes no inference from tests at finitely many states to a uniform bound.

## Perturbed fixed point

Let G map the same D to itself, and assume it has a fixed point y*; for example,
prove G is also a contraction. Assume uniformly on D that `||G(x)-F(x)||_v<=epsilon`.
Then the triangle inequality at y* and x* yields

\[
 \|y^*-x^*\|_v\leq\epsilon+\kappa\|y^*-x^*\|_v
 \quad\Longrightarrow\quad
 \|y^*-x^*\|_v\leq\frac{\epsilon}{1-\kappa}.
\]

The algebraic function does not establish G's fixed-point existence or the
uniform perturbation bound. A small state perturbation also does not establish
improved task utility. The scalar experiment attains the bound exactly.

## Counterexamples and asynchronous scope

The nonnormal example A=[[1/2,2],[0,1/4]] has spectral radius 1/2 but maximum
ordinary row sum 5/2. Its transient amplification prevents that ordinary maximum
norm from proving contraction. Weights v=(8,1) give weighted row gains (3/4,1/4).

For A=[[1/2,3/4],[3/4,1/2]], both isolated self-gains equal 1/2, but feedback
has eigenvalue 5/4 along (1,1). No positive v can yield Av<=kappa v with kappa<1:
adding its two inequalities would require 5/4<=kappa. Isolated stability is
therefore insufficient for closed-loop stability.

The asynchronous runs are controlled numerical experiments, not a proof for all
asynchronous executions. One component updates per event, reads are at most
three events old, and every three consecutive events update both components.
Inputs and versions stay fixed; reads and commits are exact, ordered and reliable;
the product domain R^2 permits every mixed-time read. Ten seeded runs check these
conditions and reach weighted error below 1e-8 after 128 events. The synchronous
kappa-per-event bound fails in these runs and is not used as an asynchronous rate.
Separate examples with a starved component or permanently stale reads fail to
converge to the common fixed point. Production delays, losses, resets, switching,
non-product domains and stochastic updates require additional analysis.

This sufficient contraction condition is not a requirement for all cognitive
circuits. An integrator used to retain memory can have gain one and be useful.
Such modes require other arguments, for example invariant sets, incremental
passivity, Lyapunov analysis, or stability of a coupled readout. Rejecting this
inequality does not by itself diagnose an unstable or defective model.
