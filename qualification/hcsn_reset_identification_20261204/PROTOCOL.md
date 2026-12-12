# Observed reset-law identification: locked exploratory protocol

Date: 2026-12-04, America/New_York. Base main: `494689d10dde0883f9140b9ed6c42f1c97833fac`.

The new question is whether the HCSN reset distribution can be fitted accurately
from observed regenerative intervals using an analytic first-passage likelihood.
The earlier reset-law mismatch diagnosis is PR #8018; that study did no fitting.
This experiment uses synthetic public inputs, not its private arrays or checkpoint.

## Observation contract and primary comparison

Each example starts after an observed reset. Its latent distance is sampled from
fixed support `[.25, .65, 1.3]` with probabilities `[.25, .5, .25]`. Toward-boundary
drift is independently `.8` or `1.4`, noise standard deviation `.6`, fixed
refractory duration `.12`. Independent administrative censoring is uniform on
`[.25, 3.5]`. The fitter receives times, censor flags and drift; latent categories,
uncensored future times and true weights are excluded from the fitting inputs.

Prospective GPU seeds: 65101, 65107, 65111. Fit sizes: 2048 and 8192.
Each has 4096 held examples from seed+1000. Held results do not select methods,
hyperparameters, candidates or stopping rules. This is an exploratory synthetic
experiment with known simulation law, not new real-world confirmation.

All four CUDA float64 methods minimize the same average negative log likelihood
on the probability simplex from uniform weights: analytic active-set Newton,
mixture EM, autograd L-BFGS with strong-Wolfe search, and softmax Adam (lr .03).
Their caps are respectively 200, 10000, 300 and 4000 updates. Every iteration
evaluates the same all-coordinate Frank-Wolfe gap. Primary optimization quality
requires gap <= 1e-8 nat/interval. Record also the first times at 1e-4 and 1e-6.
The final quality pass requires that threshold on both CUDA and independent
NumPy recomputation, valid simplex weights, and <=1e-10 discrepancy in the
scaled objective and gap. A CPU gap below -1e-11 is a numerical failure.
A capped method remains a failure/right-censored time; do not invent its time
to the quality threshold or compute a quality-conditioned speedup against it.
Order is fixed by `default_rng(seed+count).permutation(methods)`.

The primary cohort has an interior truth. A CPU direct-simplex SLSQP reference
avoids relying only on a softmax parameterization. Boundary-optimum, duplicate
support and uninformative censor cases are separately tested. Analytic Newton
uses exact formulas for derivatives; it is not gradient-free. EM is iterative,
not a one-shot inverse. None is entire-network replacement of backpropagation.

## Checks and costs

Verify real CUDA device, synchronized arithmetic, and analytic/autograd gradients.
Independently replay final weights, NLL and all-coordinate gaps in NumPy.
Preserve candidate weights, progress traces, all observed train/held arrays and
source SHA256 identities. No gate is changed after results are known.

Record import/startup, GPU initialization, public-data warmup, construction of
event/censor kernels, host-to-device copies, fits, CPU reference and complete
entry duration through observations archive. Remote allocation, upload, download,
and reviewer time are separate; an inner-solver ratio is not a lifecycle ratio.
Warmup fits a tiny unrelated public matrix and includes all methods; shared
warmup costs remain visible. Warmup uses at most 12 updates per method and
retains every outcome; it is not a quality evaluation. Final weight-export time
is recorded separately from fitting. One timing per frozen method/panel is exploratory,
not an independently replicated hardware benchmark.

Fixed support-misspecification control: fit both correct support and
`[.45,.75,1.]` to 8192 intervals (seed 65131), evaluate 8192 held intervals
(seed 66131), and keep both optimization gap and held likelihood. Additional
theory checks cover the fixed-initial first-only case and an unobserved-intermediate
reset counterexample. Successful convex optimization does not prove the
observation contract or the reset family is correct.

No runtime schema, production artifact, owner policy, default service or existing
scientific result is changed. Publication is a research increment on current main.
