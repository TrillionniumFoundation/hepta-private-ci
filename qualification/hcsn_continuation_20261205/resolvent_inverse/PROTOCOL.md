# Two-resolvent identification: fixed verification protocol

Written before the result file was generated on 2026-12-05.

## Scope and claims

This experiment identifies a constant one-dimensional killed diffusion from two
infinite-horizon first-hit Laplace transforms at known distance x. It also edits
drift from one such transform when diffusion is fixed. It does not fit a task
readout or train an entire network. No existing checkpoint or result is changed.

The law is dX = mu dt + sigma dW on X > 0, killed at zero; sigma > 0, x > 0.
Both discount rates must be positive and distinct. Measurements must use the
same law, start distance and units. Finite-horizon/censored measurements are
rejected by the inverse API. An ill-conditioned pair or nonpositive recovered
variance is also rejected. The condition cutoff is 1e10, fixed here.

## Fixed checks

1. Seed 20261205, 10,000 independently generated laws: x uniform [.05,3],
   mu uniform [-2,2], sigma uniform [.05,1.5], r1 uniform [.001,1],
   r2/r1 uniform [1.2,10]. Recover mu and sigma squared in log space; record
   all errors/rejections, with no choice of laws based on accuracy.
2. At 48 deterministic rows from that sample, verify the recovered generator at
   an unused discount 1.7*r2 and distance 1.3*x. Check finite-horizon discounted
   first hits against independent adaptive integration of the first-hit density
   at T=.15,.8,3 (absolute tolerance 1e-11). Check active survival and a constant
   reset/refractory discounted renewal identity. These numerical checks establish
   implementation consistency, not network utility.
3. Verify rejection of equal discounts, reversed transform ordering, negative
   variance, poor conditioning, invalid endpoints, nonfinite values and declared
   finite observation horizons. Include a pair with q underflow in ordinary
   floating point but finite log q.
4. Show nonidentification from one transform using two diffusion values and the
   same target. Report the different finite-time first-hit probabilities.
5. Use mu=-.3,sigma=.7,x=.8,r1=.2,r2=.8,T=.5 to exhibit finite-horizon truncation
   bias if the infinite-horizon provenance requirement is deliberately bypassed.
   Report either the wrong recovered law or its rejection.
6. Seed 20261206, 20 independent samples of 50,000 exact inverse-Gaussian
   first-hit times under mu=-.4,sigma=.8,x=1.2; rates .2 and .8.
   Invert empirical uncensored transforms, then report errors without selection.
   No inference about finite datasets or unknown real-world dynamics is made.

## Evidence and costs

Record Python/NumPy/SciPy versions, source/protocol SHA256, base commit,
all named counts and actual wall times. No ratio against training is claimed.
Generate results into a fresh filename; existing evidence is never overwritten.
The formula and its generator assumptions are stated in README.md. The
verification code uses NumPy and SciPy only and requires no GPU/cloud runtime.
