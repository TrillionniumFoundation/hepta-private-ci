# Single-word, randomized and averaged decisions

## Legal information and prices

Use direct_cancel_context8's healthy no-gap replay, one
ordered task at each participating receiver per round until
it finishes. At eight earlier tasks the first common exchange
has completed. The same condition is checked against the
recorded pre-exchange equality of local and synchronized
endpoints. Every comparison of paid losses uses earlier local
statuses only. Current observations are disclosed after the
slot decision. The four new flags use reservation fields already
bought at the receiver and the fixed advisory date. The
selection study separately reconstructs the reservation schedule
to recover those fields. No new observations cross an edge.
The count of distinct keys uses the public fixture's canonical
deduplication. Only its greater-than-one flag is used.

Each soft table has eight four-coordinate probability rows.
For a row w in nonnegative integers summing to W = 2^24−1,
send its first three entries as unsigned 24-bit big-endian
fields. A receiver checks that their sum does not exceed W
and reconstructs the last. The total is 72 bytes. Seven
downlink transfers of the existing joint pilot add 504 bytes.
The original deterministic decision table costs 14 extra bytes
per pilot on those same edges. The preinstalled variants
suppress this surcharge only. All candidates still pay for the
joint pilot and synchronized updates even for constant tables.
The matched comparator is separately charged whichever full
candidate bill is being tested. The individually priced
benchmark chooses the cheapest pure deployment after losses
and prices are known, independently in each scenario.

## Two meanings of a soft route

Let Q = 2^18. Define the integer residual vector of endpoint i
on event t as its three Q18 words minus Q times the outcome
unit vector. The integer Gram matrix G[s,c] sums their pairwise
inner products over events of scenario s in slot c. It is
positive semidefinite by construction. Write x = w/W in the
simplex, suppressing s and c when clear. A randomized route
incurs expected squared loss in Q² units

    S(x) = sum_i x_i G_ii.

This identity requires the specified draw probabilities on
the fixed path, including conditional on the outcomes. A fresh
independent draw per task suffices. A random preselected table
also gives the same expectations for fixed histories when its
marginals match. Correlations change the realized distribution.
No action may change the subsequent stream, feedback or slot
assignment. Deterministically reporting the exact averaged
forecast instead incurs

    A(x) = xᵀ G x,
    S(x) − A(x) = sum_{i<j} x_i x_j (G_ii + G_jj − 2 G_ij).

The difference is a weighted sum of squared distances and is
nonnegative. The averaged forecast is represented by three
integers over QW. There is no second quantization.

The expectation criterion fixes a common rule before the
worst scenario is assessed. The minimum of the expected gains
need not equal the expectation of the minimum realized gain.
With one slot and two conflicting one-hot endpoints, duplicate
each endpoint to make four. On two scenarios with the two
opposite outcomes, either endpoint loses 2 in one scenario.
Equal randomization loses 1 in expectation in each. An
observer choosing the scenario after seeing the draw can
force 2. Exact equal probability averaging loses 1/2 in each.
This example concerns the continuous simplex. Odd W can
approximate its half-mass split within one count.

## Integer certificate for each finite family

Put U = 3125 Q². The exact signed margin in a scenario is

    f_s(x) = b_s − 3125 sum_c L[s,c](x_c)

in 1/U units, with L either S or A. Here b_s is the minimum
pure loss plus price less the candidate bill in those units.
One application byte is worth U/100000 units when priced.
Use a single feasible x for all scenarios. Its smallest
margin is a lower bound on the best common minimum. For
any distribution a on scenarios,

    min_s f_s(z) ≤ sum_s a_s f_s(z).

Take the affine upper tangent at x of each concave f_s.
In the sampled case the loss is already linear. For averaging
the lower tangent to A at x is 2 xᵀ G z − A(x), since the
difference is the nonnegative quadratic form of z−x. Sum the
gain tangents with weights a, maximize independently in each
slot by taking its largest vertex coefficient, then add the
constant terms. This upper bound covers every continuous common
table, hence also every representable table. No exchange of
the maximum and minimum is assumed.

The numerical log-barrier proposes x and a only. An integer
verifier recovers every margin, variance identity, routing
charge and bound from the archived inputs. The stored lower
bound, per-scenario margins and dividends use denominator
U W². Pressure sums to M = 10^12. The upper bound uses
denominator U W² M. Hard margins retain denominator U.
The verifier depends on Gram matrices being sums of actual
residual products as checked by replay. Arbitrary untrusted
symmetric arrays would require a separate definiteness check.
