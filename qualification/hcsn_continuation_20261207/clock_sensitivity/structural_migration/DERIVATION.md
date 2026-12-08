# Exact real-arithmetic boundary

Let E duplicate population 0 and C average its two children, so CE=I. Feature
maps are Ef=E tensor I3 and Cf=C tensor I3. Extend them with an identity on the
two public slow features to obtain Ez and Cz. Set U'=EU, b'=Eb and R'=ER Cf;
transform the actual learned base R and each of its two parameter directions
likewise, without renormalizing their meaning. Incoming rows are tied, and
each old outgoing feature coefficient is shared equally between twins.

For any child state q, linear observation gives Cf obs(q)=obs(Cq). Therefore
the bounded HCSN drive satisfies tanh(E z)=E tanh(z). Both twins receive the
same drive even when their states differ. With this drive fixed, every executed
HCSN operation is linear in the complete state: active Markov transition,
absorbing event, reset-vector release from age[0], fixed age shift, and Euler
half/cubic full polynomial combinations. `up[-1]=0` is a fixed reflecting
boundary. Rates depend on the shared drive and fixed geometry, never on an
individual child's unobserved difference. Global substep counts depend only on
geometry/clock. Positivity checks reject; they do not normalize or clip.
The half-step aggregate therefore agrees, the recomputed midpoint drive agrees,
and the full-step aggregate agrees: C Phi'(q,x)=Phi(Cq,x). Event-marker gating
and slow write events are externally supplied and identical in both systems.
This argument covers the actual discrete map; no smooth-time Taylor claim is
needed for a refractory age shift.

Ordinary linear uses affine proposals with common local .5*state, shared
features/gain/threshold/clock, so the same argument holds. Ordinary tanh's local
`tanh(.5*state+drive)` generally fails the averaging identity. It is excluded
from this nonidentical-child experiment; identical duplication is a narrower
case. No claim is made for arbitrary biological cells or untied dynamics.

The nontrivial split is S(p)=(p+d,p-d,p1,...), where
d=p0[12]*p0[13]/8*(e12-e13). For a probability state, |d12|=|d13|
is at most min(p0[12],p0[13])/8, so both children retain nonnegativity and unit
mass in real arithmetic. Its directional derivative sends e0 to e0 +/- dd,
where dd=(e0[12]*p0[13]+p0[12]*e0[13])/8*(e12-e13). This transports the stored
eligibility, including derivatives of the split's state dependence. Differentiating
the commuting identity proves equivalence for the original two tied parameter
directions. It does not supply optimizer moments or profiled-head retraining.

Let s'=Ez s, W'=Cz^T W, and keep output scale. Since clone scales agree,
normalized features fold with Cz, and prediction/zero intercept are unchanged.
For the supplied positive definite prior metric M, fix
M'=Ez M Ez^T + (I-Ez Cz). Equal-weight C is E's pseudoinverse, so the second
term is the orthogonal nullspace projector. M' is positive definite and
Cz M' Cz^T=M; consequently W'^T M'W'=W^TMW on the tied head subspace.
The data and mesh residual terms likewise preserve the same observable function.
This extends a prior to unused coordinates; it grants no new trainable freedom.

Merge uses C for state/eligibility, C U', C b', C R' Ef, Ez^T W', Cz s', and
Cz M' Cz^T. It first verifies the tied representation, common geometry, common
scales, and the fixed metric extension. Without these assumptions, if two
children have kernels K1,K2, their average derivative contains
(K1-K2)(q1-q2)/4 in addition to ((K1+K2)/2) qbar. That hidden difference cannot
generally be recovered from qbar; an arbitrary merge is not function preserving.

Floating point can change summation order after 8 to 9 columns. The exact
identities above do not imply bitwise FP equality. The protocol's fixed
absolute-plus-scale comparisons and explicit readout amplification report the
finite verification boundary. Fixed-drive Markov nonexpansion is not a proof
that the full state-dependent feedback system contracts.
