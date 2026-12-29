# Q40 complete forward, exact Q80 RMS — preregistered v2

This protocol is frozen before v2 native compilation or measurement. v1 remains
unchanged in V1_SOURCE_SNAPSHOT.json, its immutable evidence directories and the
self-contained cloud_native_event.py transport. A v1 rejected zero-input case
is not relabeled a v1 success.

## Changed numerical domain and algorithm

Profile `hcsn-event-smoke-q40-wide-rms-v2`, request version 2. All architecture,
37,212 parameters, matrix row/bias caps, parameter identity, input bounds,
state bounds, event cap and transcendental algorithms remain those of v1.
Zero and arbitrary low-energy legal input vectors are now admitted.

For each layer compute the exact integer sum S = sum(x_i^2) + D*E, where x_i
is the Q40 integer hidden coordinate and E is the exact binary64 configuration
constant 1e-6 multiplied by 2^80. This E is an integer, since its binary64
denominator divides 2^80. S fits in two nonnegative base-2^60 limbs.

A 30-bit decomposition x=a*2^30+r gives x^2 = a^2*2^60 +
2*a*r*2^30+r^2. Every local intermediate is below 2^63; carried sums use two
limbs. Native binary search chooses the largest z with D*z^2 <= S. Thus
z = floor(sqrt(S/D)) exactly. The independent oracle instead uses arbitrary-size
Python multiplication, summation and isqrt(S//D). No host numerical callback
is introduced. The previous Q40 mean-square truncation and low-RMS rejection
are removed only in this new version.

## A-priori global bounds and a separate precision objective

Let q=2^-40, r=sqrt(mean(x_i^2)+epsilon), epsilon=the original binary64 1e-6.
The new root has 0<=r-z/Q<q. Since |x_i|/r<=sqrt(D)=8 and r>=sqrt(epsilon),
normalization arithmetic error is at most
[8/(sqrt(epsilon)-q)+1]q <8192q. The real RMS normalization Jacobian infinity
norm is at most (1+sqrt(D))/sqrt(epsilon) <9001. All inputs in [-1,1], including
zero, therefore have finite global bounds. Use 8192q and 9001 in the existing
v1 station recurrence; all other local constants and projections stay fixed.

The resulting floating recurrence's 16-event final seven-head value is
0.673056146628942. It is a deliberately loose global sensitivity bound, not a
claim that such error is useful. As in the v1 erratum, binary floating evaluation
is not an outward-rounded proof enclosure; an exact-rational upward evaluation
must be reported separately. Native-vs-independent-integer equality is exact.

In addition to those a-priori bounds, freeze a separate differential precision
objective of **1e-6 absolute at every exported station, hidden coordinate and
head** for the preregistered test set. This is an engineering acceptance target,
not a theorem for every input. It is fixed before all v2 measurements, will not
be increased to accommodate an observed result, and must be reported distinctly
from the global mathematical bound. A failed target remains a failed v2 case.

## Tests and retention

Retain all v1-domain valid cases, split-call replay and seven separate head
loading checks. Add 1/4/16-event zero inputs, inputs at one Q40 unit, amplitude
sweeps 2^-2, 2^-8, 2^-16, 2^-24, 2^-32 and 2^-40, mixed zero/nonzero events,
and both zero and extreme legal initial states. Illegal version/shape/parameter/
state/reset/input cases must still refuse without touching output. The v1
zero-energy rejection remains in its original record; zero-energy is a new v2
valid case. Record every failed compile/measurement under a new attempt name.

The same resource preference applies: actual Colab/Kaggle if callable. Current
operator-host and local CPU execution must be labeled as such. No delay or
arbitrary runtime extension is an experiment.
