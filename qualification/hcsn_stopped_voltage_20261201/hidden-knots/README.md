# Learning unknown hidden thresholds from censored terminal events

The architecture learns two hidden ReLU threshold locations and eight outgoing
coefficients. Its two output fields are log distance and log drift speed for a
unit-diffusion first-passage neuron. An affine skip is present throughout.
The training data provide a scalar stimulus, the time until firing or censoring,
and a hit flag. Hidden activations, true distances, speeds, and threshold locations
are withheld. All approaches know that there are two knots, one in each of the
stated positive/negative stimulus ranges. The fixed incoming weight of one
removes the usual positive ReLU rescaling indeterminacy. Numerical thresholds
are identifiable in this coordinate system.

## Results and clocks

The primary protocol uses four seeds, 65 regularly spaced training stimuli and
256 continuous test stimuli unseen in training. The test has 128 independent
trials per stimulus. Each of the primary direct fits enumerates 529 threshold
pairs, solves for the readout weights at each pair, and checks one off-grid
line-intersection refinement. Each BP fit backpropagates the full likelihood
through both hidden biases. The finite-difference check covers all ten derivatives.

| Training trials/stimulus | Method | Held-out censored NLL | Log-field RMSE | Mean absolute knot error | Both knots within 0.10 |
|---:|---|---:|---:|---:|---:|
| 64 | Direct affine | 0.57542 | 0.16360 | — | — |
| 64 | Direct fixed knots | 0.55434 | 0.14200 | 0.12263 | 0/4 |
| 64 | Direct learned knots | 0.55603 | 0.16436 | 0.19033 | 0/4 |
| 64 | BP, three starts | 0.54690 | 0.06821 | 0.02620 | 4/4 |
| 1,024 | Direct affine | 0.57053 | 0.12132 | — | — |
| 1,024 | Direct fixed knots | 0.54972 | 0.04803 | 0.12263 | 0/4 |
| 1,024 | Direct learned knots | 0.54643 | 0.02025 | 0.02755 | 4/4 |
| 1,024 | BP, three starts | 0.54616 | 0.01277 | 0.00791 | 4/4 |

The direct learned fit met the prespecified 0.001-nat margin to pooled BP in
0/4 seed pairs at 64 trials and 4/4 at 1,024 trials. Mean CPU fit times at the
higher sample size were 16.44 ms for direct, 1,152.93 ms for one fully converged
BP start, and 3,209.54 ms for the three-start reference. The one- and three-start
fits had similar held-out NLL. Of the 24 optimizer starts across all primary
conditions, one low-data start hit its iteration cap; another start on that cohort
gave a lower training objective. Results retain all starts.

A separate protocol locked four fresh seeds and measured BP under a smaller
iteration budget. A validation set disjoint from training and test selected
20 accepted iterations for every seed. Held-out NLL averaged 0.554347 for
the direct fit, 0.554566 for early-stopped BP, and 0.554158 for converged BP.
Both approaches met the 0.001 test margin on all four. Mean CPU times were
15.55 ms and 233.28 ms for direct and budgeted BP respectively (15.0 times).
The BP clock includes only fit time through the selected iterate. It gives BP
the benefit of the separately fitted reference and validation scoring without
charging them to the reported 233.28 ms. Both clocks exclude dataset generation
and scoring on the test set. These clocks compare the implemented solvers on
one CPU thread and on this low-dimensional synthetic task.

## Identification from terminal observations

Let u(x)>0 and v(x)>0 be distance and speed toward the wall measured relative to
diffusion. For an independent exponential observation clock of rate L, the
probability of a spike before observation ends is p=exp(u*(v-sqrt(v²+2L))).
Writing a=-log p gives L/a=v/u+a/(2u²). Hence noiseless hit probabilities at
two positive and distinct rates identify u and v at that input. The population
experiment uses only those two probabilities to reconstruct the two log fields.

Let the output of the piecewise affine network be H(x). On a regular grid with
spacing h, the secant S_i=(H(x_i+h)-H(x_i))/h is vector valued. For one isolated
knot k in (x_j,x_{j+1}), consecutive differences satisfy

    S_j-S_{j-1} = theta * b
    S_{j+1}-S_j = (1-theta) * b
    theta = (x_{j+1}-k)/h

where b is that hidden unit's nonzero output slope jump. The ratio of the two
norms to their sum identifies theta and then k. A knot coincident with the grid
gives a single nonzero jump at that point. Once the knots are known, the output
weights follow from the full-rank linear design. The two knots in the experiment
are far enough apart to separate the discrete jumps. Overlapping or absent jumps,
unknown scale, and general unobserved hidden layers require additional information.

Feeding only two exact terminal population probabilities per key to this
algorithm recovered both knots within 4.45e-16 and all output coefficients within
1.56e-15 on the four primary functions. This is the population identifiability
test. The observed-time experiments above use finite labels and fit global
segments to reduce noise. Finite differences of noisy local slopes can amplify
sampling error. The poorer results at 64 repeats show the practical cost.

## Reproduction

Run from this directory using NumPy, SciPy and threadpoolctl.

- `OPENBLAS_NUM_THREADS=1 python hidden_terminal.py` regenerates the primary
  fits and every per-seed output coefficient, estimated threshold, NLL,
  quality diagnostic, optimizer record, and clock in `results.json`.
- `OPENBLAS_NUM_THREADS=1 python budgeted_bp.py` regenerates the independent
  validation-selected clock comparison in `budgeted_bp_results.json`.
- `OPENBLAS_NUM_THREADS=1 python population_reconstruction.py` reproduces the
  noiseless terminal-binary identification experiment.
- `python replay_saved_fits.py` independently scores the 40 stored primary models with SciPy's inverse Gaussian density and survival functions. The largest error in held-out NLL was 1.12e-16.
- `python check_torch_gradients.py` checks the analytic reverse pass against
  independent PyTorch automatic differentiation using a separate seed. The
  primary finite-difference discrepancy was 7.69e-11 across all ten parameters.
  An independent PyTorch 2.13 reverse-mode replay agreed to 5.56e-17 in all
  ten gradients and 1.12e-16 in loss on 1,105 observations.

## Stability of a separated hidden threshold

The secant reconstruction also gives a deterministic noise bound. If each grid
value of the two log fields has Euclidean error at most e, each secant has error
at most 2e/h and each difference of consecutive secants has error at most
d=4e/h. Let A be the norm of the true output slope jump. For a correctly
identified consecutive pair and A>2d, the norm-ratio estimate of the threshold
has absolute error at most

    h*d/(A-2*d) = 4e/(A-8e/h).

Indeed the two true norms sum to A, and each estimated norm has absolute error
at most d. In the ratio, the numerator perturbation after subtracting theta
times the perturbed denominator is a convex combination of two signed errors.
An off-grid knot whose two true curvature magnitudes both exceed 2d can have
its pair separated from the zero-curvature rows using a threshold between d
and the smaller signal minus d. This sufficient condition becomes demanding
as a knot approaches a grid point. A knot exactly on a grid point uses the
single-jump model.

For K grid keys and n independent Bernoulli labels at each of two distinct
expiry rates, a union bound and Hoeffding's inequality control the maximum of
the 2K probability errors by sqrt(log(4K/alpha)/(2n)) with probability at least
1-alpha. On a compact interior probability neighborhood where the two-probe
inverse into log fields has operator norm bounded by L and the connecting
segments stay inside that neighborhood, e is at most sqrt(2)*L times this
probability error. This identifies the separate costs of weak slope jumps,
closely spaced samples relative to noise, and poorly conditioned observation
rates. These bounds concern the noiseless secant reconstruction algorithm and
its small perturbations. The finite-data learning results use the global
segment fit in the primary protocol.
