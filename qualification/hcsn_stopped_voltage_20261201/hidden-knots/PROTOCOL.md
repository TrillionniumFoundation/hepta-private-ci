# Terminal-only learning of two unknown hidden threshold locations

Protocol fixed before scoring. Use seeds 77551, 81869, 92333, 106963. Generate
two output log parameters with the affine skip and two hidden ReLUs
H(x)=[1,x,max(x-k1,0),max(x-k2,0)]. The input-to-hidden weights are
one, making hidden biases -k_j identifiable. The two unknown parameters lie in
[-0.65,-0.12] and [0.12,0.65], one in each range. All methods receive those
ranges, the number of hidden units and the same observed data. The unknown true
knots vary with seed in the interior of the ranges. The nonzero hidden-to-output
slopes are fixed for the data generator; the fits see none of those slopes.

Each of 65 fixed, equally spaced training x keys in [-1,1] has 64 or 1,024
independent trials. Generate inverse Gaussian firing times from a unit-diffusion
Brownian process and independently exponentially distributed censor times with
rate 0.6. The learner gets x, the observed minimum time, and the binary hit flag.
Sample 256 new continuous x keys per seed and 128 trials each for held-out scoring,
shared across data budgets. No true hidden labels or calibration curves enter
training. For the two training regimes, resample trials independently.

The primary direct estimate computes the two conditional moment outputs per
training key from observed hits and then globally searches 23 by 23 pairs of
knots, fitting the eight remaining weights by event-weighted least squares for
each pair. A noiseless line-intersection reconstruction within the best grid
segmentation optionally yields a continuous knot pair. Accept this candidate
if it reduces the same weighted training moment residual. This uses no derivative
of the terminal likelihood. An intercept-and-slope direct fit and a frozen-knot
direct fit at (-0.4,+0.4) are controls. In the absence of sampling noise and with
at least two design keys in every affine segment, adjacent nonparallel fitted
lines determine the knots exactly by their intersections.

Full pooled-likelihood BP learns the same two hidden biases and all eight output
weights. Use three fixed starts for knots, (-0.55,0.55), (-0.38,0.38), (-0.22,0.22),
and start output weights at zero; select best training NLL. Record each start's
likelihood calls and the whole multi-start fit time, and independently give the
time and NLL of the middle single start. Compute BP by exact reverse propagation
through log-distance/log-speed, the affine readout and ReLU kink; derivative at
an observation coinciding with a knot is zero on that input. Verify against
central differences at off-grid knots before fitting. Compare the same two
learned thresholds and 8 weights on held-out censored NLL, mean absolute knot
error, and noise-free log-field RMSE. Predefined quality tolerance: direct NLL
at most 0.001 nats/trial worse than the best pooled BP solution. Parameter target:
both knots within 0.10 of their true locations. Report all seed results and clocks.
