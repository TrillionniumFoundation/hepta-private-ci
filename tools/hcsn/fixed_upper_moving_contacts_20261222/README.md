# Moving-phase refinement through C1 contacts

This isolated study separates a correct finite-algorithm VJP from a
gradient that accurately approximates the declared continuous model.
Both predeclared fixtures passed on the first run, with no parameter
search, discarded level, data fitting or frozen-source change.

## Fixed experiment and results

The model, initial state, held (u,K), exact boundary law and macro
duration T=0.8 stay fixed. Only RK4 substeps change across
2,4,8,16,32,64,128,256. The lower fixture starts 0.03 below b0 with
drive 1.6. The upper starts 0.03 below H with drive 2.0. Both use
initial compatible cost 0.4, v0=0 and target K=0.57.

| Diagnostic | Lower contact | Upper contact |
|---|---:|---:|
| Value error, N=2 | \(4.4942\times10^{-5}\) | \(1.5891\times10^{-4}\) |
| Value error, N=256 | \(7.4670\times10^{-11}\) | \(4.2314\times10^{-11}\) |
| Jacobian error, N=2 | \(3.9895\times10^{-3}\) | \(8.5847\times10^{-3}\) |
| Jacobian error, N=256 | \(4.7986\times10^{-7}\) | \(5.4354\times10^{-7}\) |
| Maximum fixed-map FD error | \(4.7803\times10^{-11}\) | \(1.5794\times10^{-10}\) |
| Reference Jacobian tolerance disagreement | \(3.5569\times10^{-12}\) | \(3.2701\times10^{-11}\) |

Values contain seven endpoint state/channel outputs; Jacobians include
all five old-state/control coordinates. DOP853 integrates the ODE plus
variational equations at two tolerances. Agreement is numerical evidence,
not an interval enclosure.

**The upper gradient error is not monotone:** N=4 to N=8 increases it
from 0.000999842 to 0.001611797. Every level is retained. Fixed-map FD
at N=8 still agrees near \(10^{-10}\); it tests a different property
from continuous-gradient resolution.

## Theory and every-level contact audit

[THEORY.md](THEORY.md) specifies the compact region and C1,1 regularity
needed for conservative global state O(h²)/sensitivity O(h) bounds.
Finitely many transversal contacts and analytic field pieces improve
these sufficient bounds to state O(h³)/sensitivity O(h²). They are not
guaranteed observed ratios or a fourth-order claim at contacts.

RK4 endpoints alone do not define a continuous path. The separate audit
defines a C1 cubic Hermite interpolation through saved endpoints with
original-field slopes. Exact rational polynomial coefficients and
derivative minima prove its xdot is positive at all 16 fixture/level
combinations. Since b decreases, each contact function is monotone.
Endpoint signs prove exactly one required crossing and no other contact
at every level.

At N=256, event-time differences from the ODE reference are
\(1.832\times10^{-10}\) and \(1.873\times10^{-11}\). The rational
certificate concerns this declared interpolant, not exact field
evaluation or an interval enclosure of the true ODE. Original
endpoints, objectives and gradients are unchanged.

## Reproduction and evidence

[PROTOCOL.json](PROTOCOL.json) predates execution.
[QUALIFICATION.json](QUALIFICATION.json) and
[QUALIFICATION.npz](QUALIFICATION.npz) retain every level, 80 identified
arrays, both continuous references and four complete FD Jacobians.
[EVENTS_AUDIT.json](EVENTS_AUDIT.json) retains every interpolant count,
speed and exact derivative minimum.

Use fresh output names from the repository root:

    /usr/bin/python3 tools/hcsn/fixed_upper_moving_contacts_20261222/contact_study.py --output tools/hcsn/fixed_upper_moving_contacts_20261222/REPRODUCTION.json

The separate audit reads the original retained qualification:

    /usr/bin/python3 tools/hcsn/fixed_upper_moving_contacts_20261222/contact_events_audit.py --output tools/hcsn/fixed_upper_moving_contacts_20261222/REPRODUCTION_EVENTS.json

Qualification job 1a2a12927fa-d253-f8bc exited 0: 56 step evaluations,
112 pullbacks, 12539 reference RHS evaluations, about 0.5203 seconds.
Audit job 1a2a1311c99-d253-fa1c exited 0: 1036 endpoint-field evaluations,
two target inversions, zero step/pullback calls, about 0.0357 seconds.
There are no real-data rows or parameter updates. These costs are
correctness experiments, not training benchmarks.
