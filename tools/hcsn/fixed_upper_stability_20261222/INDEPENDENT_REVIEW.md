# Independent mathematical code review

Reviewer: the temporal-implementation agent, independent of this directory's
author. The review was read-only. The reviewer did not modify these scripts,
execute the local diagnostics, or perform fitting as part of the review.

Reviewed local_stability.py SHA256:

    7cab0538f4be5e80f71bc038b51292401865d6cc5fce97b1c9eb8bf03bf3b73e

The identical source bytes were restored on the recovery host and verified
before any file was created. Thus the original review still addresses the
reproduced code.

The reviewer independently checked and reported no formula error in:

- \((-Q)z=d\) differentiating to \((-Q)z_b=d_b+Q_bz\).
- The discrete renewal rate \(j=1/(\tau+dt+\sum z)\) and stationary active
  masses \(j(z+dt\,d)\).
- The summary derivative using fixed \(y\).
- The Helmert basis, boundary direction and per-cell zero-mass constraint.
- The right basis change from \(JT\) to \(E^TJE\) with \(T=E(E^TT)\).
- The second-order one-sided finite-difference expression.
- Feasibility of both positive mass perturbations when
  \(h\le .1\) times the largest reference mass.

One nonblocking extension limit was identified: a future stationary
boundary exactly at a cost-box endpoint should cause an explicit rejection
of a zero boundary FD step. All eight retained cases are interior; their
actual positive step sizes and boxes are in the numerical record. These
results do not qualify endpoint or saturated future cases. Such an
extension requires new source identity and fresh numerical artifacts.

The root agent separately reviewed the STABILITY.md derivation: FIFO block
length, common-mass minorization, geometry sensitivity and the explicit
two-dimensional small-gain condition. That mathematical review is distinct
from a floating-point spectrum and does not establish a global theorem for
the default controller.
