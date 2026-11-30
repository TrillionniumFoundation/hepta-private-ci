# An exact feasible point can close a weak-exclusion question

The completed fit53 reconstruction recovered all 657 rows and matched the old
matrix, outer-RHS, parent-Q and row-identity hashes. Its one new dual on the
preselected 46-row cutoff-1 subset did not exclude the original ball: the exact
ray maximum displays as 0.21096567480924294, below R²/2=0.22549397181824551.
This new experiment asks whether that particular relaxed system actually has a
feasible point. It does not tune the earlier dual or repeat its computation.

## What a positive certificate would prove

Let A and b be the recorded 46-row subset, and let R² be the original exact sum
of the 147 squared Q words divided by four. If a represented F64 vector x,
interpreted as exact dyadic real numbers, satisfies Ax≥b and ||x||²≤R², the
recorded relaxation intersects the ball. This follows directly from the
definition of feasibility and requires no numerical-optimizer claim.

For every λ≥0, Cauchy gives λᵀb≤λᵀAx≤R||Aᵀλ||. Thus no nonnegative dual
direction can satisfy λᵀb>R||Aᵀλ|| on this same relaxation. This would show that
further dual searches cannot exclude the ball using only these recorded rows.
It would not establish that the original 657-row policy cell is feasible or
that the actual rounded neural policy attains any value threshold.

The proposal is a displacement in the recorded real affine system. It is not
serialized as q0+x into an F64 checkpoint; rounding that sum would create a
different displacement and require its own check. The result therefore grants
no parameter-write, model-quality, actual-policy or production authority.

## One fixed proposal, followed by exact checks

Use the positive support of the single retained new nonnegative direction.
It has 40 positive rows in the recorded result. Form the fixed strengthened
targets b_i+1e-8(1+|b_i|) on that support and make one numpy.linalg.lstsq call
with rcond=1e-12. No support subset, rank threshold, guard or candidate sweep is
performed. This is a numerical minimum-norm equality proposal. Active rows can
be inconsistent or numerically rank deficient, so it need not be feasible.

All 46 original, unstrengthened inequalities are then evaluated with exact
Fractions of A, b and the returned x words. The exact squared norm is checked
against the unchanged rational radius. Only those gates determine whether an
exact feasible-point certificate exists. A failure proves neither emptiness of
the relaxation nor failure of any model. The guard and numerical rank report
are proposal diagnostics, not proof tolerances.

Four manufactured controls cover a feasible point, an inconsistent active
equality proposal despite a feasible inequality system, a numerically feasible
point outside the ball, and invalid-input/deadline refusals before the numerical
call. There are three numerical calls in those controls and no original inputs.

## Original-input scope and custody

The only scientific input is the complete retained 807,830-byte science ZIP
from the successful new reconstruction, SHA-256
`d20144b16fdec1ced6962fceea78baaa44ec977fc404f20df8960bd1d1774a08`.
The complete ZIP and the selected original members are pinned. The prior full
readback already verified all 70 members, 261 arrays and 35 original inputs;
the new admission rechecks the whole archive and the exact numerical inputs.
There are no new graph generations, hidden/head forwards, Bellman evaluations,
training steps or checkpoint writes.

The earlier row-necessity and loss-label provenance is not upgraded. A positive
certificate would be specifically about the recorded relaxed system. Every
result, positive or negative, is retained under a new owned execution and new
cost record. The fixed source and protocol are frozen before the one original
numerical proposal. A process, source or exact-gate failure is not retried.
