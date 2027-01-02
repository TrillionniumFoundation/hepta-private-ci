# Shared analytic Gaussian FBSDE field v1

This executable family maps an encoded input directly to a shared semantic
field. It complements the existing parameter-space FBSDE and C4 research.
It does not replace their artifacts or native loaders.

For positive `ell2`, `sigma`, `nu`, `T`, set
`w(t) = ell2 + sigma**2 * (T-t)` and `lambda = sigma**2/nu`.
The positive heat solution is a finite Gaussian mixture. Its normalized
component probabilities are `p_j(t,x)`. Define

- `V = -lambda * log(h)`;
- `Y_control = grad(V) = lambda/w * (x - sum_j p_j c_j)`;
- `Y_semantic = sum_j p_j beta_j`;
- `dX = -nu * Y_control dt + sigma dB`;
- both backward blocks have zero driver and their declared terminal fields.

The semantic numerator and the denominator solve the same heat equation.
Their quotient solves the backward equation under the above forward drift.
`noise_fields()` returns the analytic spatial derivatives multiplied by
`sigma`. The control block gives genuine forward/backward coupling; the
semantic block does not feed back into the drift in this version.

## Direct supervised fitting

With centers and positive component masses fixed, the semantic field is
linear in one shared readout matrix. `fit_readout()` solves a weighted ridge
problem by SVD, without neural backpropagation or gradient-optimizer steps.
Optional declared protection inputs restrict the update to the numerical
nullspace of their feature matrix. The returned report records rank,
stationarity and the actual protection residual.

The ridge optimum concerns this fixed feature objective. The control
potential corresponds to its constructed terminal energy. Neither fact is
a proof of global optimization of an arbitrary language-model loss.

At inference, `evaluate(0, encoder(input))["semantic_u"]` gives `Y_semantic`
at the initial state directly. It requires no stochastic rollout. A decoder,
such as softmax, is a separate transformation; the transformed probabilities
are not asserted to solve the same zero-driver BSDE.

## Numerical and artifact contract

The strict schema is `hepta.gaussian-decoupling-field.v1`, family
`gaussian-mixture-analytic-fbsde-v1`, profile
`numpy-binary64-logsumexp-v1`. Masses may include zeros and need not sum to one.
The implementation checks finite representability and bounds dense work.
The profile does not claim identical bits across different BLAS libraries.
An independent reader must validate the supported family before execution.

Run from this directory:

```sh
python3 -B -m unittest -v test_gaussian_decoupling_field
```

The tests independently integrate the terminal heat kernel, differentiate
the backward equations and HJB equation, compare the direct fit with normal
equations, check protection, and reload an artifact in a fresh process.
They test mathematical and implementation consistency. Empirical task
quality requires separately frozen data, selection and evaluation protocols.

Dependencies: Python 3, NumPy, SciPy. No PyTorch or external model is used.

## Exact finite-time transitions

`gaussian_exact_transition.py` exposes the conditional Gaussian mixture for
any `0 <= start <= end <= T`, plus a sampler with an explicit NumPy generator.
Completing the square in the Doob heat transform gives the component means
and variance directly. No Euler steps are used. The sampled terminal state
is random; the deployed semantic field at time zero is its conditional
expected terminal semantic score. The module does not claim to reconstruct
a strong path from an externally supplied Brownian trajectory.

## Matched semantic feedback extension

`gaussian_feedback_fbsde.py` declares a separate artifact family. For a fixed
matrix H, its drift is `-nu * Y_control + H * Y_semantic` and its BSDE driver
is `-Z * H * Y_semantic / sigma`. This matched generator keeps the same
analytic decoupling field while the learned semantic readout changes the
forward process. The bounded-semantic solution class has a direct linear
BSDE uniqueness argument. Direct readout fitting remains applicable.

H is part of the declared model. Input/output pairs alone cannot identify
it: different H values share the same initial semantic predictions. This
extension provides an explicit feedback construction, without asserting a
prediction gain, an arbitrary-generator solution, or the base model's
zero-driver martingale, control-optimality and exact-mixture transition
properties for nonzero H. It must not be loaded under the base namespace.
