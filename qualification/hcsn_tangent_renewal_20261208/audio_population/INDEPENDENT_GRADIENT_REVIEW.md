# Independent review of the complete population-audio gradient

## Verdict and scope

No blocking missing derivative or incorrect batch reduction was found in the
reviewed implementation. This review independently derives the reverse pass
through the learned encoder, two population layers, refractory state, moving
boundary, analytic C/h readout, and mean cross-entropy objective. It also checks
the training runner's source/data roles, candidate seal, and stated CPU-budget
accounting. The exact reviewed source hashes are in
`INDEPENDENT_GRADIENT_REVIEW.json`; a later source change requires review of the
changed part.

The reviewer made no changes to the model, solver, protocols, or runner. No fit
was launched and no real calibration, development, or test array was decoded.
The numerical check below uses newly generated synthetic inputs and synthetic
class labels, at perturbed, noninitial parameters. Existing unlabelled interface
and batch-validation receipts were read as the author's evidence; those runs
were not represented as independently executed by this reviewer.

The verdict concerns the declared finite-dimensional numerical model. It is
not a proof of a globally smooth continuum solution, uniform accuracy at all
learned parameters, learned bistability, or competitive training performance.

## 1. Declared graph and fixed quantities

There are two layers of six populations. The state of each population contains
32 active cell masses, 60 refractory-bin masses, and one boundary coordinate.
All 304 parameters are accounted for:

| Parameter group | Entries | Physical or computational role |
| --- | ---: | --- |
| Encoder weight and bias | 102 | Six learned tanh drives from each 16-band frame |
| `time_raw` | 12 | `tau = 1 + softplus(time_raw)` |
| `baseline_raw` | 12 | Fixed center plus `0.3 tanh(baseline_raw)` |
| `self_raw` | 12 | Diagonal flux weight `0.2 + 0.1 tanh(self_raw)` |
| `boundary_raw` | 36 | Lower-left boundary-transmission block `0.3 tanh(boundary_raw)` |
| Head weight and bias | 130 | Twelve pooled C/h features to ten logits |

D, r, c, L, a, d, both guard endpoints, the discretization, initial boundary,
initial population law, channel center, and channel scale are fixed. Thus the
returned initial-state cotangent is correctly **not** used to change these
fixed values. The center is obtained from continuum quadrature at a fixed
initial boundary; it is not recomputed as a function of each learned parameter
update. The discrete stationary law approximates that fixed physical initial
law on each mesh. Its use does not imply that the coupled learned controller
starts exactly at a discrete equilibrium.

The frontend is the pre-existing fixed waveform-to-log-mel transform. The
16-to-6 encoder following that frontend is learned. This is not a learned
raw-sample audio frontend.

## 2. Population step and its adjoint

For a batch member, let q be the old coordinate, b its guarded physical
boundary, lambda_old its old exit coefficient, and m the active cell masses.
The code computes

\[
J_{\rm old}=\lambda_{\rm old}m_0,\qquad
q^+=q+\Delta t\,[b_0+WJ_{\rm old}+Bb+f-b]/\tau.
\]

The midpoint boundary and the endpoint difference determine diffusion,
ALE transport, and the location of the smooth reset source. The active solve is

\[
M m^+=m+R_{M-1}s(b_{\rm mid}),\qquad
M=I-\Delta t A,\qquad
E=\Delta t\,\lambda_{\rm mid}m^+_0.
\]

E enters the first new refractory bin; all other bins are shifted exactly.
For a loss cotangent, the derivative of this implicit solve is obtained using
the transpose solve. In particular,

\[
\lambda_{\rm adj}=M^{-\mathsf T}
   (\bar m^++\Delta t\,\lambda_{\rm mid}\bar E\,e_0),
\qquad
\bar\lambda_{\rm mid}
=\Delta t\,m^+_0(\bar E-\lambda_{{\rm adj},0}).
\]

The implementation includes the reset-release mass, the derivative of the
normalized source, both Bernoulli rate derivatives, boundary velocity, midpoint
diffusion, the old-flux derivative, and both endpoints of the moving boundary.
The derivative of the softmax source normalization is included. Its temporary
subtraction of a maximum is algebraically cancelled in the normalized source;
there is no omitted max-selector derivative in that expression.

Writing g for the controller drive and taking all downstream boundary terms
into account before forming its q cotangent gives

\[
\bar f={\Delta t\over\tau}\bar q^+,
\quad
\bar\tau=\sum_{\rm batch}
  {-\Delta t\,g\over\tau^2}\bar q^+,
\quad
\bar W=\bar f^{\mathsf T}J_{\rm old},
\quad
\bar B=\bar f^{\mathsf T}b.
\]

The batch implementation uses exactly these reductions and orientations.
Per-unit parameter cotangents sum over the batch axis; recurrent propagation
uses `bar_f @ W` and `bar_f @ B`. The tridiagonal transpose solve swaps the two
off-diagonal arrays with their indices unchanged, which is correct for the
stored lower/upper convention. The reverse time loop sums parameter increments
over every step and adds frame-local cotangents to that step's **new** state
before reversing the step.

The actual controller input is the old instantaneous numerical flux. The
conserved emitted mass is E from the implicit new state. In general
`dt * J_old != E`; the continuous renewal-count bound must not be silently
applied to the former numerical sum. This distinction does not invalidate the
derivative of the declared discretization.

## 3. Analytic readout and encoder chains

For channel F in {C,h}, reference cell center x_k, physical site
`y_k = b + (L-b)x_k`, and active cell mass m_k, the frame readout is

\[
R_F=\sum_k m_kF(b,y_k),\qquad
\partial_b^{\rm ALE}F=\partial_bF+(1-x_k)\partial_yF.
\]

Therefore its differential is

\[
\delta R_F=\sum_k F\,\delta m_k
 +\sum_km_k\partial_b^{\rm ALE}F\,m_{\rm guard}(b)\,\delta q.
\]

Both terms are present in `PopulationAudio.backward`. The active entries are
already **cell masses**; there is correctly no extra cell-width factor and no
division by the total active mass. Refractory mass has zero direct C/h readout,
but its subsequent release and future effect on the readout are fully reversed
through the population tape.

The six readouts are evaluated after steps 20, 40, 60, 80, 100, and 120. The
factor 1/6 is applied once in the reverse pass, along with the fixed channel
scale. Flattening preserves the forward unit/channel order. The head adjoint
uses `features.T @ bar_logits` and sums its bias over the batch.

Each frame's learned drive is repeated over twenty consecutive steps. The
reverse reshapes the forcing cotangent into `[frame, substep, batch, unit]`,
sums over the substeps, restores `[batch, frame, unit]`, and differentiates the
tanh encoder. This matches the forward temporal layout. The self-weight and
boundary masks are imposed by their parameterizations, and their raw-parameter
derivatives correctly multiply by the corresponding tanh derivative. The tau
parameterization correctly multiplies by sigmoid(`time_raw`).

All forcing enters layer one. The lower-left B block sends the **physical old
boundary** of layer one to layer two at each synchronous time step. There is no
reverse boundary edge, interlayer flux edge, or direct input-to-head bypass.
This is a time-resolved feedforward boundary connection; it is not an algebraic
instantaneous solve through both layers within a step.

For mean cross entropy, the supplied logit cotangent is
`(softmax(logits) - one_hot(labels)) / batch_size`. Together with the above
sum reductions this differentiates the stated mean objective. There is no
surrogate derivative in this population model. That statement does not apply
to the separately declared hard-LIF baseline.

The C/h functions are same-generator **frozen-boundary readouts**. They are not
the future nonstationary value under the full learned time-dependent boundary,
and C is not inserted as an extra physical force.

## 4. Independent numerical checks

The independent run uses the default 120-step model, three synthetic examples,
seed 101 for model construction, and seed 20261208 for synthetic values. Every
parameter is first perturbed by an independent normal variate of standard
deviation 0.12, so the check is not restricted to zero raw parameters. The
objective is actual mean cross entropy with synthetic labels [1,7,4]. No
optimizer update or data-dependent choice is made.

Central differences at 1e-4 and 1e-5 were evaluated in eight directions:
joint parameters/input; tau; baseline; self feedback; boundary transmission;
encoder; head; and input alone. The largest absolute error over all sixteen
comparisons was **2.5480454118181894e-11**. The joint-direction errors were
1.083242523458594e-11 and 6.3915261971914106e-12.

The batched mean objective was separately compared with the arithmetic mean
of three individual-example objectives and reverse passes:

| Independent comparison | Maximum absolute discrepancy |
| --- | ---: |
| Logits | 3.469446951953614e-16 |
| Mean cross entropy | 0 |
| Shared-parameter gradients | 1.97758476261356e-16 |
| Input gradients, with the batch-mean factor | 2.3852447794681098e-18 |

The forbidden W/B entries were exactly zero; all 120 forcing records had zero
second-layer input; each repeated frame block matched its encoder output
exactly. Maximum population-mass drift was 3.552713678800501e-15 and all active
and refractory masses remained positive in this check. These finite checks
support the derivative calculation; they do not prove a uniform error bound.

For reproduction, run the following from this directory. It reads no dataset.
The full result and source hashes from the independent execution are preserved
in the adjacent JSON.

```python
import numpy as np
from threadpoolctl import threadpool_limits
from population_audio import PopulationAudio, cross_entropy

with threadpool_limits(limits=1):
    rng = np.random.default_rng(20261208)
    model = PopulationAudio(seed=101)
    theta = {k: v + .12*rng.normal(size=v.shape)
             for k, v in model.copy_initial_theta().items()}
    x = rng.normal(size=(3, 6, 16))
    labels = np.asarray([1, 7, 4])
    logits, cache, diagnostics = model.forward(theta, x, True)
    loss, bar = cross_entropy(logits, labels)
    gradient, xbar, _ = model.backward(theta, cache, bar)
    raw_direction = {k: .1*rng.normal(size=v.shape) for k, v in theta.items()}
    raw_dx = .1*rng.normal(size=x.shape)
    groups = [
        ('all_parameters_and_input', list(theta), True),
        ('time_raw', ['time_raw'], False),
        ('baseline_raw', ['baseline_raw'], False),
        ('self_raw', ['self_raw'], False),
        ('boundary_raw', ['boundary_raw'], False),
        ('encoder', ['encoder_weight', 'encoder_bias'], False),
        ('head', ['head_weight', 'head_bias'], False),
        ('input', [], True),
    ]
    for name, keys, include_x in groups:
        direction = {k: raw_direction[k] if k in keys else np.zeros_like(v)
                     for k, v in theta.items()}
        dx = raw_dx if include_x else np.zeros_like(x)
        analytic = sum(np.sum(gradient[k]*direction[k]) for k in theta)
        analytic += np.sum(xbar*dx)
        for step in [1e-4, 1e-5]:
            plus = {k: v+step*direction[k] for k, v in theta.items()}
            minus = {k: v-step*direction[k] for k, v in theta.items()}
            fp = cross_entropy(model.forward(plus, x+step*dx)[0], labels)[0]
            fm = cross_entropy(model.forward(minus, x-step*dx)[0], labels)[0]
            print(name, step, analytic, (fp-fm)/(2*step),
                  abs((fp-fm)/(2*step)-analytic))
    singles = []
    for i in range(3):
        z, c, _ = model.forward(theta, x[i:i+1], True)
        value, cotangent = cross_entropy(z, labels[i:i+1])
        grad, dx, _ = model.backward(theta, c, cotangent)
        singles.append((z, value, grad, dx))
    print('batch logit error', np.max(np.abs(
        logits-np.concatenate([v[0] for v in singles]))))
    print('batch loss error', abs(loss-np.mean([v[1] for v in singles])))
    print('batch parameter error', max(np.max(np.abs(
        gradient[k]-np.mean([v[2][k] for v in singles], axis=0))) for k in theta))
    print('batch input error', np.max(np.abs(
        xbar-np.concatenate([v[3] for v in singles])/3)))
```

## 5. Runner and scientific interpretation

The reviewed runner hashes source roles and all declared calibration/development
files before fitting. Hashing development bytes does not decode their arrays.
Only calibration arrays are loaded for normalization and fitting. It constructs
all four final candidates for a seed before writing their hashes and fit-record
hashes into a pre-score seal, rechecks source/input roles, and only then decodes
development arrays. No historical test filename occurs in its loading path.

Each arm restarts the same shuffled calibration stream. The budget is process
CPU for complete admitted optimizer steps, with no update-count cap on faster
arms. A completed trial beyond the budget is discarded and its real cost is
reported. Initial numerical gates, construction, saving, scoring, and final
mesh checks are excluded from the fit budget but included in the separately
reported full-main clock. Therefore the result must report actual measured
costs rather than call every run exactly thirty seconds. The saved final
checkpoint is the last admitted update, not a checkpoint selected by loss or
development quality. A final mesh failure is retained and flagged, not used to
retune the candidate.

This source review does not certify future execution, baseline implementation
details, or a cloud allocation. The complete executed receipts must still be
checked after the runs. Approximate parameter-count matching does not match
state size, discretization steps, memory, or architecture-specific optimizer
tuning; the protocol already states this distinction.

Finally, this experiment's self weights lie in (0.1,0.3), its tau parameters are
at least 1, and it has twelve populations. It does **not** instantiate the
earlier regenerative example with self weight 45/8 and effective controller
time at least 50. The old certified bistability and selected-point spectral
bounds cannot be assigned to these trained models without a new qualification.
Continuous discrete-flow differentiability also does not remove fold-induced
ill conditioning from a distinct steady-state map.
