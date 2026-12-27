# A local online rule with no exponential or division by a learned quantity

Let q_i be an endpoint probability vector, y a one-hot outcome
and p = Σ_i w_i q_i with positive weights summing to one. Let

    d_i = q_i−p,    g_i = 2(y−p)·d_i,
    ℓ(x) = ||x−y||².

The gain ℓ(p)−ℓ(q_i) is g_i−||d_i||². The weighted average
of the g_i is zero. For any η in (0,1/4] the exact update

    w'_i = w_i (1+η g_i)

preserves total mass and positivity. In fact
g_i = 2||p−(q_i+y)/2||² − ||q_i−y||²/2 ≥ −1 and
g_i ≤ 4 by the diameter of the simplex.

## The sharp one-step factor

For t≥0, log(1+t) ≥ t−t²/2. For −1<t<0, log(1+t) ≥
t−t²/(2(1+t)). Both follow by integrating u/(1+u).
If g_i≥0, Cauchy gives g_i² ≤ 8||d_i||². For g_i<0 use

    ||p−y||² = ||q_i−y||² + g_i − ||d_i||² ≤ 2+g_i

to obtain g_i² ≤ 8(1+g_i/2)||d_i||². Since g_i<0,
1+g_i/2 ≤ 1+ηg_i. Both signs therefore give

    log(1+ηg_i) ≥ η(g_i−||d_i||²).

The threshold 1/4 is sharp for this inequality. Put one
endpoint δ closer to the true vertex than a prediction at
the opposite vertex. Then g=4δ and ||d||²=2δ². The coefficient
of δ² in log(1+4ηδ)−η(4δ−2δ²) is 2η−8η². For η>1/4 this
is negative. While that limiting prediction would require a
zero weight on the closer endpoint, take its initial weight
positive and arbitrarily small. Continuity preserves a strict
violation at each sufficiently small fixed δ. This calculation
concerns this particular update and proof.

## Integer path

Write Q=2^18 and W=2^24. Each quantized endpoint q_i and
the displayed prediction p̂ use largest remainder rounding
onto the probability lattice. For each coordinate the
rounding error is at most 1/Q. The mixture p before output
rounding is exact on the quantized inputs and weights.
Let H_i=Q²(y−p̂)·(q_i−p̂), an integer, and let h_i=Q²g_i/2.
The difference is bounded by

    |H_i−h_i| ≤ Q² ||p̂−p||∞ (||q_i−p||₁+||y−p̂||₁) ≤ 4Q.

For D=1/(2η), either 2 or 4, and integer mass m_i=W w_i,
reserve

    b_i = ceil(m_i (D Q²+H_i−5Q)/(D Q²)).

Before rounding the sum is at most W−W/(D Q), since
Σ_i m_i h_i = 0. At most four ceilings add fewer than four
units while W/(D Q) ≥16. Redistribute residual units without
subtracting any of the b_i. The multiplier before rounding
is between 1+ηg_i−9/(D Q) and 1+ηg_i. It is at least

    (1−6/Q)(1+ηg_i),

since 1+ηg_i ≥ 3/4 and D≥2. Thus every updated mass stays
positive. Rounding a prediction changes its Brier loss by
at most 4/Q, from the sum of the two errors' L1 norms.
Taking logs and summing on a receiver with K initially
uniform endpoints and T settled labels gives

    Σ_t [ℓ(p̂_t)−ℓ(q_{i,t})]
       ≤ (log K−T log(1−6/Q))/η + 4T/Q.

For comparison to the original unquantized endpoints add
4T/Q. The bound can be summed over receivers, even against
one different fixed endpoint per receiver in the corresponding
subset. Every policy pays its actual application-byte cost.
Add candidate cost minus comparator cost to upper-bound paid
regret. An unused feedback label cannot enter this proof.
The guarantee applies to prompt settlement with the true
label. It does not cover the lagged or cyclic-label controls.

## Range

Mixture numerators and their sum are at most WQ=2^42.
Each product in H is bounded by Q² and its three-term
accumulation by 3Q². The exact final H has magnitude at
most 2Q² by Cauchy. The largest product in the reservation
is below 6WQ²=6·2^60, leaving room below 2^63−1 even when
adding the ceiling adjustment 4Q²−1. The valid-input proof
assumes normalized endpoints and weights and K equal to two
or four. The separate projected-gradient comparison uses
rational reference arithmetic. It is outside this integer
range claim.