# Independent channel and Hopf review

Reviewer: sibling agent /root/temporal_implementation, read-only.
Reviewed phase.py SHA256:
7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00.

The reviewer changed no source and did not rerun the qualification.

## Independently checked

The endpoint constant continuation is \(C^1\). Channel values at the lower
join are \((0,M)\), at the upper join \((1,p(H))\); both first derivatives
vanish at both endpoints.

The reviewer checked the exponential formulas for \(h''\), \(h'''\), and

\[
 c'''=-\frac{q/r}{C_b(H)}
       [\lambda_+^2 a_Ce^{\lambda_+y}+\lambda_-^2 b_Ce^{\lambda_-y}],
\]
\[
 p''=2M[(1-h)h''-(h')^2],\qquad
 p'''=2M[(1-h)h'''-3h'h''].
\]

Substitution of \(v-v_*=aX+\omega Y\) gives
\(\dot X=-\omega Y+N\), \(\dot Y=\omega X-(a/\omega)N\).
The integrated divergence \(N'=f'(\xi+X)-a\) agrees with the physical
coordinate trace.

The reviewer independently expanded the angular equation and checked
\(\int_0^{2\pi}\cos^4\theta\,d\theta=3\pi/4\) and
\(\int_0^{2\pi}(\cos^2\theta-\sin^2\theta)\cos^4\theta\,d\theta=\pi/2\).
The second-order radial accumulation vanishes because its full-period
integral is zero. No missing factor was found in

\[
 \ell=[f'''+a(f'')^2/\omega^2]/16.
\]

All three parameter-path transversalities agree with differentiation of
the implicit equilibrium equation: fixed equilibrium with adjusted input,
fixed input while varying \(B\), and fixed \(B\) while varying input.

## Scope caveat

The section routine does not explicitly check positive initial section
velocity for arbitrary large radius or remote parameters. The recorded
near-critical return-map checks are the qualified use cases. No claim of
a first full oriented return for every possible call is appropriate.

This review covers channel derivatives, canonical coordinates, divergence,
the cubic coefficient, and transversalities. It is not an independent
interval validation of the orbit, audit of the mpmath backend, or review
of a later network's discrete VJP. The dissipation and global periodicity
argument in THEORY.md are supplied for separate review.
