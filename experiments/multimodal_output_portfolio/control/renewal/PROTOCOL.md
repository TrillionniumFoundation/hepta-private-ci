# Frozen-coefficient renewal reference: prospective verification v1

Freeze this protocol, `renewal_reference.py`, the accompanying proof and
`verify_renewal.py` in Git blobs before executing the scientific verifier.
This is a small CPU mathematical reference, not training or a new heldout
evaluation. Existing model parameters, data gates and results are immutable.

## Fixed deterministic checks

Use all 324 Cartesian cases: drift {-1,0,1,3}, sigma {.35,.7,1.2}, barrier
{.5,1,2}, voltage/barrier {-.5,0,.5}, and time {.1,.5,2}. Use count-series
analytic tail tolerance 1e-12 and at most 100000 terms. The helper excludes
floating-point error from the analytic bound; no formal F64 enclosure claim.

Independently integrate the first-passage density for the first K+20 barriers,
where K is the bound-selected count truncation. Density integration uses
`quad`, epsabs=2e-12, epsrel=2e-11, limit=200, with its analytic density mode
as an interior break point. Compare the first hit within 3e-10 and count mean
within 5e-9. Check retained H values against density CDFs, report maximum error.
Integrate the killed terminal density directly over (-infinity,b):
normal(x;v+mu*t,sigma^2*t)*[-expm1(2*(b-v)*(x-b)/(sigma^2*t))].
Its first moment must match the old interval-end-reset expression within
3e-10+1e-10*abs(moment), and zeroth moment within 3e-10.

Compare the actual omitted positive CDF sum over K+1..K+20 to the analytic
tail bound, with 3e-14 arithmetic allowance. This supplements, not replaces,
the proof controlling the infinite remainder. Compare count-reward CE at
reward .1, eta {0,1,4} with independently integrated count probabilities
within 5e-9. Retain all discrepancies and all 324 rows.

For nine Laplace cases, use voltage .2, barrier 1, sigma .7, drift {-1,0,1}
and discount {.25,1,3}. Integrate exp(-s*t)*E[N_t] on (0,infinity), epsabs=2e-9,
epsrel=2e-9, limit=200, and compare to the independent renewal transform within
2e-8+2e-9*abs(value). Retain the quadrature error estimate and all work counts.

Check t=0 and invalid geometry, plus the declared equal-mean example:
voltage delta_0 versus equal mixture delta_{-.5},delta_{.5}, b=sigma=t=1,
mu=0. This is a distribution-sufficiency counterexample, not a quality result.

## Independent sampling route

Exactly 16 cases: drift {-1,0,1,3}, barrier {.5,1}, time {.5,2}, voltage 0,
sigma .7. Draw 50000 exact first-passage renewal count paths per case using
the separate inverse-Gaussian / Levy / defective-law sampler. Case i in the
above nested-loop order uses seed 983001+i. No Euler time discretization,
path rejection or seed selection. Save every count array, its histogram,
empirical mean, standard error, difference and standardized difference.

Monte Carlo deviations are descriptive and do not determine successful
completion of the deterministic reference check. No sample enlargement or
reseed after inspecting deviations. Counts alone do not sample terminal V.

## Execution and scope

One CPU thread, no model/GPU, no new packages or shared environment changes.
Existing HeptaRuntime cloud remains preferred for substantive neural work;
this bounded SciPy reference may use the local scientific runtime while ROG
transport is unavailable. Science cap 120 seconds, external cap 150 seconds,
source/protocol/library hashes, wall/CPU/RSS and all numerical arrays retained.
Failure keeps a separate incomplete receipt. A success concerns the frozen
one-sided, constant-coefficient reset law; continuous Hepta adaptation,
double-sided events, learned quality and global NDU control remain outside it.
