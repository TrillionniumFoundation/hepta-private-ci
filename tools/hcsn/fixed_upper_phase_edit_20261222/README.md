# Implicit phase map and no-BP local target editing

This package adds a globally unique implicit-Euler step for the new
two-state Call/Risk phase model, together with a direct inverse from a
supplied next margin to the required drive. A prior-centered ridge solve
then edits only affine input U and bias.

The guarantee is conditional on known internal targets and the same old
states. It does not discover targets from labels or solve temporal
credit assignment. [THEORY.md](THEORY.md) states and proves the conditions.

## Files

- [implicit.py](implicit.py): unique-root step, immutable trace and analytic discrete VJP.
- [edit.py](edit.py): target-drive inverse, ridge edit and ideal-target realization bound.
- [residual_audit.py](residual_audit.py): complete actual/target residual budgets for stored numerical states.
- [qualify.py](qualify.py): fixed deterministic derivative, energy, editing and negative-case checks.
- [QUALIFICATION.json](QUALIFICATION.json) and [QUALIFICATION.npz](QUALIFICATION.npz): original executed evidence.
- [RESIDUAL_AUDIT.json](RESIDUAL_AUDIT.json) and [RESIDUAL_AUDIT.npz](RESIDUAL_AUDIT.npz): additive residual inventory; original evidence unchanged.
- [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md): peer formula/code review and its numerical caveat.
- [MANIFEST.json](MANIFEST.json): exact publication paths, sizes and hashes.

## Observed results

| Check | Result |
|---|---:|
| Interior/constant-region full Jacobian FD error | at most 1.14e-10 |
| Lower C1 contact FD error | 2.54e-8 |
| Upper C1 contact FD error | 1.59e-7 |
| Teacher inverse drive error | 1.67e-15 |
| Teacher normal-equation residual | 1.62e-15 |
| Teacher next-state error, maximum | 1.844e-7 |
| Teacher next-state bound, maximum | 1.911e-7 |
| Rank-one edit vs closed formula | 3.74e-17 |

FD uses step 2e-6 and checks every entry of the 6-by-9 state/drive Jacobian
for five cases. The scale is abs(error)/(1+abs(reference)+abs(actual)).
C1 joins are generally not C2; central differences across them can have
first-order truncation error. These rows are not mixed with interior
precision.

The 24-anchor teacher example has full feature rank 4. All individual
next-state errors satisfy their bounds; comparing maxima alone would
not suffice. A sentinel prohibits neural VJPs during inverse construction,
ridge fitting and actual realization. The 38 VJP calls in the report
belong only to separate derivative verification.

Two negative cases are retained. Identical inputs and old states with
conflicting margins leave irreducible drive residual norm 0.7283248510
and state error 0.03001417. With inputs/parameters unchanged but old x
shifted by 0.02, the original target error becomes 0.02034449, far beyond
the original same-old-state bound 1.16e-7.

The exact-root energy inequality is
\(E^+\le(E+hC)/(1+h\lambda)\). The numerical check includes state-equation
residual corrections; 32 fixed cases pass, with maximum dynamic residual
6.66e-16.

Implicit Euler also shifts the linear oscillatory threshold. At h=0.1,
continuous critical B=6.259485086 has discrete spectral radius 0.999550304.
The discrete linear unit-circle weight is 6.400719461. This is not a
proof of a nonlinear Neimark--Sacker bifurcation.

## Residual accounting

The historical verify_realization output uses the exact-target real
formula plus an explicit 2e-12 comparison tolerance in its qualifier.
Floating-point inverse targets can have nonzero residuals themselves.
For complete retained-state diagnostics use complete_bounds in
residual_audit.py: it includes both actual and target scalar residuals,
and both recovery residuals.

The additive audit checked all 27 source NPZ array identities. Maximum
actual/target scalar residuals were 5.55e-17 and 1.11e-16; both recovery
residual maxima were 2.78e-17. The complete bounds still cover every
teacher anchor. The audit used no root solve, VJP or parameter update.

Neither binary64 budget evaluation is an outward interval certificate.
The theorem is a real-arithmetic statement with explicit residual
terms; numerical comparisons retain their stated tolerance.

## Reproduce

Use new output names from the repository root:

~~~sh
python3 tools/hcsn/fixed_upper_phase_edit_20261222/qualify.py \
  --output tools/hcsn/fixed_upper_phase_edit_20261222/QUALIFICATION_REPRODUCTION.json

python3 tools/hcsn/fixed_upper_phase_edit_20261222/residual_audit.py \
  --qualification tools/hcsn/fixed_upper_phase_edit_20261222/QUALIFICATION_REPRODUCTION.json \
  --output tools/hcsn/fixed_upper_phase_edit_20261222/RESIDUAL_REPRODUCTION.json
~~~

Original ROG qualification job: 1a2a105e4f8-d253-f2cd, exit 0, no stderr,
one CPU quota, 1 GiB cap, 60-second timeout. Actual measured wall time:
0.030983 seconds. It performed 544 scalar roots, 6331 function evaluations,
38 derivative-verification VJPs and three ridge edits.

The additive residual audit was job 1a2a10ad8f6-d253-f381, exit 0, no stderr.
Its measured wall time was 0.004934 seconds for 144 channel evaluations.
These timings measure this tiny deterministic verification, not learning
speed, accelerator throughput or end-to-end time to quality.

All physics and existing scientific sources remain unchanged. There is
no dataset access or real-data training in this package.
