# Physical scale equivalence and a First-Passage/Reset separation

## Scope and pinned implementations

This is a structural diagnosis of the recovered fit53 training-final checkpoint
and the original finite benchmark law. It produces no network candidate, calls
no policy, fits no coefficient, and does not use or alter the fresh-world model
pool. The original `joint_kernel.py` is retained byte-for-byte as a source
reference; this audit does not import Torch or claim to run that implementation.
The independent original `joint_law.py` and actual stored generator/transition
words are also pinned. Floating-point diagnostic tolerances are separate from
the exact-real mathematical statements below.

The finite model has n=31 active nodes and two refractory modes. Write b for
boundary, sigma for diffusion, d for drift bias, g for drive gain, rho for
recovery rate, r_minus/r_plus for reset means, and s for reset standard deviation.
For drive z, dx=2b/(n+1), mu=d+gz and active birth/death rates are

    a_plus = sigma^2/(2 dx^2) + mu/(2 dx)
    a_minus = sigma^2/(2 dx^2) - mu/(2 dx).

The refractory rows return at rate rho according to a truncated Gaussian's
Voronoi-bin masses on normalized coordinates u in (-1,1). The two last modes
have fixed normalized coordinates -1,+1. Observations depend on their signs.

## Proposition 1: a one-dimensional exact-real equivalence

For any c>0 within the physical parameter envelope, multiply
`(b,sigma,d,g,r_minus,r_plus,s)` by c and leave rho unchanged. Then dx and mu
also multiply by c. Both active rates remain identical. Every reset CDF argument
is a ratio `(b*edge-r)/s` and remains identical. Hence every element of G, every
exp(tG), all distributions from the same normalized initial law, and all
normalized threshold forecasts remain identical. The same holds for the free
Gaussian features `(b*u+mu*h-k*b)/(sigma*sqrt(h))` and event-count intensities.

Physical coordinates themselves multiply by c. The statement therefore does
not cover an external target specified at a fixed absolute coordinate or any
downstream consumer which uses b as a separate unnormalized feature.

For the exact raw parameterization in the source, a raw-coordinate lift is

    r0(c) = logit((c*b-.8)/.4)
    r1(c) = logit((c*sigma-.35)/.45)
    r2(c) = atanh(c*g/.9)
    r3(c) = atanh(c*d/.2)
    r4(c),r5(c),r6(c),r7(c) = r4,r5,r6,r7.

It is defined for

    max(.8/b,.35/sigma) < c <
    min(1.2/b,.8/sigma,.9/abs(g),.2/abs(d)),

with a zero denominator interpreted as an infinite upper bound. This is a local
open equivalence curve whenever the original raw parameters are finite.
It is not an equality between different serialized F64 artifacts: transcendental
functions and arithmetic introduce roundoff, measured separately by the audit.

Consequently the eight raw physical coordinates cannot be uniquely identified
from this generator family alone. Seven sufficient invariant coordinates are

    sigma/b, g/b, d/b, r_plus/b, r_minus/b, s/b, rho.

This proves at most seven local degrees of freedom, not a universal rank-seven
claim, full identifiability from observed signs, or a uniqueness claim for a
finite set of sampled transition tables. Fixing b is a possible gauge choice;
changing b alone while retaining other physical values is not a gauge change.

## Proposition 2: virgin first passage is independent of reset rows

Partition G into its active transient block A and its two outgoing vectors
k_minus,k_plus. Prior to the first boundary hit there has been no recovery or
reinjection. For any active initial row mass p,

    P(tau>t) = p exp(tA) 1,
    d P(tau<=t, J=j)/dt = p exp(tA) k_j.

The channel CDF is the corresponding integral from 0 to t. Equivalently replace
both refractory rows of G by zero and exponentiate the resulting absorbing
generator. These expressions do not contain reset means, reset width, or rho.
They therefore cannot identify those four raw coordinates from virgin
first-passage observations. This is about the first event from an active start;
later events, an initial refractory state, or a process with a previous reset
do not satisfy that independence.

In contrast, endpoint sign and repeated event counts use the entire exp(tG),
which generally depends on both refractory rows. This explains why a correct
first-passage operator alone does not certify endpoint-policy quality. The
benchmark's endpoint-at-deadline target is explicitly different from a
first-hit-channel target. Sensor REPAIR is a third distinct operation.

## Fixed block intervention, without policy fitting

Use four generators formed from the learned or reference active rows and the
learned or reference refractory rows. All four are legal finite generators in
exact arithmetic. This is a diagnostic 2x2 block intervention, not an accepted
checkpoint or a deployed edit. Compare the same 12 stored (drive,dt) cases,
three existing normalized prior distances, endpoint probabilities, two virgin
hit-channel CDFs, and expected counts of both boundary crossings. Do not choose
the best hybrid, feed results into the frozen fresh-world pool, or infer an
end-to-end policy improvement from a smaller transition error.

The no-reset absorbing construction must be exactly identical as an F64 array
for hybrids sharing active rows. Expected event counts are computed using the
standard augmented block exponential `[G,K;0,0]`; each column of K contains
active-to-refractory exit rates for one channel. A count may exceed its
corresponding first-hit probability because a path can reset and hit again.

## Interpretation limits

The reference is the fixed synthetic benchmark physics, not a measured market
law. TRAIN-calibrated decoder uncertainty, hidden-state observability, policy
approximation, sensor failure and utility calibration are not removed by this
diagnosis. An invariant parameter discrepancy is an actual generator mismatch
only after the parameter-to-generator path is checked. It is not by itself a
proof that changing that parameter improves a fixed policy.
