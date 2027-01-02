# Compact C1 law domain: qualification protocol

Use the final domain supplied for the new time-dependent neural prototype:
mu=-0.5, sigma=0.25, r=0.5, q=1, a=0.2, tau=0.1, b in [-0.45,-0.05].
The scheduler is b_dot=1.5*(b_target-b), with b_target in that same interval.
Prove the full domain, including positive compiled cost, reset support,
centred-rate positivity and explicit CFL; sampled endpoint recovery is an
additional implementation check and does not replace the domain proof.

Use h=0.05, L=2, dt=0.0125, eight age cells for the proposed prototype. Repeat
at h/2 and h/4 with four times as many age cells per halving, so the same
positive Brownian finite-volume scheme is refined consistently. Use C2
cardinal cubic B-spline reset/initial deposition. No blocked-reset switch is
present in this compact domain. The far boundary remains an explicit
numerical escape ledger, not a different hidden physical dynamics.

Before first release compare cell density and hit probability with the exact
killed Brownian image kernel. Use initial margin 0.15 and t=0.075<tau. At
constant boundaries -0.45, -0.25 and -0.05, run until t=2 and compare expected
event count and age probability against the independent exact renewal series.
Require the finest density, event and age errors to be smaller than coarse
errors; report first-order boundary errors honestly. Require mass error below
1e-11, nonnegative cell masses and right escape below 1e-7. This escape gate
reflects the fixed proposed L=2 and is not copied from the earlier L=12 run.

Check B-spline partition of unity, first moment, nonnegativity and derivative
matching at all knots. Check one-step mass and positivity at both extreme
allowed wall velocities, +/-0.6. Refuse an invalid centred Peclet/CFL or a
reset whose four-point support leaves the allowed interior. No task training,
global network optimality or full temporal adjoint is claimed here.
