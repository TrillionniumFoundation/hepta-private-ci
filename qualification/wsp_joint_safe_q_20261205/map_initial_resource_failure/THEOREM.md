# Exact dyadic verification and finite-menu selection

The safe-action policy-improvement proof is unchanged: every selected action
must lie in the intersection of the linear baseline safe set and the NDU
baseline safe sets at every closed cost context. Since policy does not read
the additional NDU cost, enforcing this intersection for each native State
permits backward induction for both objectives on the fixed finite DAG.

For finite F64 x, x = n / 2^e exactly. Let H be the maximum denominator
exponent of all retained hidden features, and let T be the maximum exponent
of the 147 candidate readout values. Set integer hidden coordinates
h_int = h*2^H and readout coordinates theta_int = theta*2^T. Then

    sum_j h_j theta_j + bias
      = (sum_j h_int_j theta_int_j + 2^H bias_int) / 2^(H+T).

Including the denominator exponents of the fixed terminal scores, delta and
epsilon in one larger power-of-two denominator makes every final score
comparison an exact integer comparison. This is an acceleration of exact
arithmetic, not a relaxation or a different model forward operation.
The actual native reader still has to validate its own F64 computation.

The same argument represents the candidate-minus-original displacement
exactly and verifies its L1/L-infinity budgets after JSON serialization and
reload. Every frozen parameter outside the 147 Q coordinates must retain
its original F64 bytes; all other model fields must remain identical.

The 25 targets were already fixed by the preceding complete joint-action
enumeration. Running one feasibility/min-L1 attempt for each of the 24
not-yet-certified targets is a prespecified finite search. The first target
has a positive exact box contradiction and is reused as such. Selecting the
first exact-feasible target only after the whole map is sealed uses no
held-out outcome and does not justify a claim of globally minimal L1/L0,
optimal policy, or optimal target outside this fixed menu.
