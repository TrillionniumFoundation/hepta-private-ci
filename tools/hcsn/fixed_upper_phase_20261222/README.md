# Fixed-upper two-state phase study

This introduces a new deterministic two-state model using existing analytic
Call/Risk fields. An added recovery equation produces the second state.
It is not the original financial dynamics or the probability renewal law.

[THEORY.md](THEORY.md) derives the globally dissipative bound, three
parameter-path transversalities, the cubic Hopf coefficient, and a
sufficient condition for periodic omega-limit behavior. All eight
explored operating points, including both Hopf signs, are retained.

## Results

At the supercritical operating point \(\xi=0.2\),
\(B_c=6.8663292476581494\) and the radial cubic is
\(-0.04031075940874093\). At \(B=B_c+0.02\), adjusting input to hold that
equilibrium fixed, the computed cycle has period 20.970054754406533
model-time units and nontrivial Floquet multiplier 0.964417951972889.

The largest scaled binary64 channel-jet discrepancy is \(7.25\times10^{-17}\).
Independent value differentiation and 80-to-160-digit changes are at most
\(2.22\times10^{-80}\) and \(8.26\times10^{-80}\). Separate 60-digit
mpmath interval evaluations resolve all eight cubic signs. The interval
backend itself is not formally verified here.

The numerical return-map coefficient approaches the analytic coefficient
for both the supercritical and subcritical examples. The full orbit,
including all bracketed root-solver trials, is a floating-point result,
not an interval-validated periodic orbit.

Input variation at fixed \(B\) has a different transversality than varying
\(B\) while holding the equilibrium fixed through an input adjustment.
The \(\xi=-0.2\) point is an input-increasing supercritical candidate.
The qualified \(\xi=0.2\) orbit uses the latter family.

## Reproduce

From the repository root, with numpy, scipy, and mpmath:

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 \
  tools/hcsn/fixed_upper_phase_20261222/qualify_phase.py \
  --output tools/hcsn/fixed_upper_phase_20261222/QUALIFICATION_REPRODUCTION.json
~~~

Output JSON and paired NPZ must both be new; the script refuses overwrites.
No dataset or accelerator is required.

Actual ROG recovery job: 1a2a0f3643e-d253-efd9, exit 0, no stderr,
one CPU quota, 1 GiB memory cap, timeout 120 seconds. Measured wall time:
0.449454 seconds. The 19 return-map integrations used 57,398 RHS evaluations.
This is not a training benchmark. The orbit period is model time.

Recorded environment: Python 3.14.4, numpy 2.3.5, scipy 1.16.3, mpmath 1.3.0.

| File | SHA256 |
|---|---|
| ../fixed_upper_cost_20261222/fixed_upper.py | 7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3 |
| phase.py | 7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00 |
| qualify_phase.py | 5c63c76d91d33096df68bbb9d7624ea7f2af229710b658fcce6fa00fcdb5d283 |
| QUALIFICATION.json | 14575bcb3ff282d27b5ba9e84003c86d6abf2878fabf7643d22a7b8692d18dd7 |
| QUALIFICATION.npz | 1a53e998700f2ffdd8930e5a9cd78365ffb2a59a562b9e9b2c8212ef8b372ed2 |

The JSON records configuration, environment, source hashes, all exploration
points, interval formulas, critical returns, orbit-root trials and work
counts. The NPZ contains 513 samples of orbit time, physical two-state
trajectory, and two channel values.

## Limits

The observed cycle stays above the fixed field boundary \(b=-0.5\).
A Hopf parameter threshold is different from moving-default-boundary
transmission. Small cycles do not establish biological pulse shape,
excitability, or refractory hold time.

The \(C^1\) channels and local Hopf analysis are exact mathematical
statements. The computed orbit and Floquet multiplier are numerical
evidence. The section routine is qualified for the given near-critical
radii, not arbitrary large excursions.

This directory contains no discrete adjoint, real-data training,
downstream comparison, or claim that editing replaces learning.
A subsequent RK4/margin-message network must have its own definition
and qualification.
