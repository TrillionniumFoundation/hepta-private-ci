# Signed reset-count / terminal-voltage risk verification, v1

Freeze this protocol, renewal_risk.py, the proof and the verifier as Git blobs
before their first scientific evaluation. The existing renewal_reference.py
is bound to SHA256 662be979fdec1eebaef3817ea63d7ba04452bc678d648f31e0adc9e179f2d7f1.
Only its count-mean function is used; the independently identified small-discount
Laplace cancellation is handled by a separate v2 repair and is not used here.

## 1. Signed count CE, including the near-neutral limit

Cartesian grid: v in {-0.2,0.2}, b in {0.6,1.3}, mu in {-1,0,0.8},
sigma in {0.4,0.9}, T in {0.15,1.2}, reward in {-0.6,0,0.6},
eta in {0,1e-12,0.7,4}: 576 cells.

Use mpmath at 90 decimal digits to independently evaluate normal-CDF first
passage probabilities and the positive count distribution through n=128.
All parameters are converted from their exact binary64 values into mpmath;
do not compare distinct decimal inputs. Evaluate the count PGF in high
precision, using the eta=0 expectation separately. Independently bound the
remaining weighted Gaussian series at 90 digits; require the reference CE
tail error below 1e-40 (or absolute expectation error below 1e-40).

Production tolerance is 1e-11 in CE units, maximum 100000 terms. Its returned
interval is an analytic truncation interval, not an outward-rounded numerical
certificate. Require absolute estimate/reference error <= declared truncation
gap + 2e-10*(1+abs(reference)). Report all errors and methods, including the
centered-expm1 branch for eta=1e-12; do not tune branches from results.

## 2. Original-drift joint-density quadrature

Use v=0.15, b=0.9, sigma=0.7, T=0.8, mu in {-0.6,0,0.9},
r in {-0.25,0.35}, q in {-0.4,0,0.4}, eta in {0.7,3}: 36 cells.
Add 12 conservation cells: the same mu and eta, q in {-0.4,0.4}, r=q*b.

Independently integrate the original-drift maximum/endpoint joint density
over each maximum interval and y<b, then sum counts 0..32. The inner density
is the positive derivative of the killed transition density with respect to
the maximum; this verifier does not call the implementation's joint-density
function or its change-of-measure evaluator inside the integral. Inner maximum
limits are max(v,x) to b for n=0 and max(n*b,x) to (n+1)*b for n>=1,
with x=y+n*b. Split the outer y integral at zero. Use scipy.integrate.quad,
epsabs 2e-12, epsrel 2e-11, limit 200, retain all warnings and error estimates.

Compare CE to the drift-shift formula and, for r=q*b, to the Gaussian closed
form. Record an independent transformed Gaussian bound for counts above 32;
it must be below 1e-30 in weighted-moment units. Fixed acceptance allowance:
5e-9*(1+abs(reference)) plus the production truncation gap. Do not increase
tolerances, integration limits or count truncation after observing results.

## 3. Nonlinear continuation and semigroup

Use v=0.15, mu=0.2, sigma=0.7, b=0.9, eta=1.5, r=0.1,
g(y)=0.2*y*y, s=0.35 and t=0.45. Integrate the positive weighted joint kernel
over counts 0..24 and voltage [-8,0] union [0,b], using independent
Gauss-Legendre grids with 64,128,256 points per interval. Retain all three
approximations of the direct T_(s+t)g and composed T_s(T_t g).

At the finest grid require their absolute difference <=2e-8 and the change
from 128 to 256 points <=2e-8 for both values. These are numerical convergence
checks on the declared truncated domain, not a global quadrature certificate.
Also report the explicitly approximate mean-state substitution
CE_s(r*N_s)+T_t g(E V_s); it is not used to select a method or gate success.

## Resources and failure handling

Single CPU thread, no model checkpoints, training, GPU, simulator trajectories
or heldout requests. Scientific limit 300 s; process limit 330 s; preserve
complete=false and partial tables on timeout or any failure. Use the existing
local CPU environment for this small analytic check while real training uses
normal HeptaRuntime cloud resources. Retain source/protocol hashes, runtime
versions, raw per-cell JSON, quadrature warnings/evaluation counts, all grid
results, peak RSS, CPU/wall time, and a complete SHA256 artifact manifest.

This closes only the specified signed frozen-law risk primitive and numerical
identities. It does not establish semantic output utility, adaptive neuron
distribution closure, arbitrary NDU, multimodal noise independence, globally
optimal neural-network training, or improved output quality.
