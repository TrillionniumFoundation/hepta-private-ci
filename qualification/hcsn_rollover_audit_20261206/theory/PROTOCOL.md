# Analytic boundary and time-semantics qualification

This protocol is written before running `study.py`. It adds a solvable recurrent
reset reference model and mathematical checks to the HCSN audit at source
`951e6f06b6b5a0595a3714df7767426f8e71c546`. It does not change the earlier network,
fit its task labels, or claim a neural-network performance improvement.

## Model and source separation

He and Xiong's published model uses a geometric diffusion, rolling debt, and
an endogenous absorbing bankruptcy boundary. Its equity obeys value matching
and smooth pasting. Its first-passage and discounted-first-passage quantities
in equations (8)-(9) are barrier-risk quantities; they are not an independent
vanilla put with a zero boundary derivative. See their equation (11),
Proposition 1, and Appendix A7: [author-hosted published paper](https://www.princeton.edu/~wxiong/papers/rollover.pdf),
*Journal of Finance* 67(2), 391-430 (2012),
[DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x).

The additive diffusion, affine running reward, recurrent reset cost, and delay
below are a new **reference model for this repository**, derived here. They
are not asserted to be present in the finance paper or novel to the entire
impulse-control literature. Absorbing density, reset injection, and population
flux are established integrate-and-fire constructions; see
[Neuronal Dynamics, section 13.3](https://neuronaldynamics.epfl.ch/online/Ch13.S3.html).

## Frozen numerical questions

All computations use CPU NumPy float64 and the Python standard library. No
training data, hyperparameter search, or GPU is needed for these identities.

1. Over a Cartesian grid of 288 admissible parameter settings, compare the
   Lambert-W boundary expression (W evaluated by a monotone scalar solve) to
   an independent bisection of the original value-matching equation. Check
   normalized boundary/value/ODE residuals below `2e-10`, smooth fit below
   `2e-12`, continuation/intervention and alternative-policy value differences
   above `-2e-10`, and both
   analytic boundary derivatives against centered differences within `2e-6`.
2. Verify the value-risk identity at positive margins, retaining its exact
   algebraic derivation. Report boundary derivative scales; do not count two
   deterministic features as two independent state coordinates.
3. Verify two-resolvent parameter recovery with known margin. Demonstrate
   translation and scale invariances when the margin/reset are also unknown,
   including the two corresponding null directions of a measurement Jacobian.
   Require invariance residuals below `1e-10` and directional Jacobian residuals
   below `1e-7`. Report, rather than remove, singular values.
4. On one stated five-state killed generator, check the exact resolvent
   partition identity to `2e-13`. Use four successively halved time steps and
   report the defects and observed order. This is a diagnostic of the numerical
   evolution, not a trainable-network accuracy test.
5. For the actual end-of-step reset/queue convention, independently simulate
   scalar active mass plus a refractory queue at `dt = .025, .0125, .00625`
   and physical delay `.05`. Check positivity, mass, first possible repeat time,
   and the stationary-rate formula to `1e-10`.

The parameter grid is specified in the script and is independent of all
task-performance results. The result JSON includes source and protocol SHA-256,
all aggregate numerical residuals, parameter counts, timing, and every gate.
The script exits unsuccessfully if any gate fails. Numerical identities do not
prove multimodal scaling, faster whole-network training, or correct semantics
for a different feedback/delay process.
