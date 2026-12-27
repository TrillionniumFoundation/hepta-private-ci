# Two spellings of the same posterior

In the notation of direct_cancel_shift8 the input frame consists
of eight little-endian u32 words. It contains three strictly
positive masses A_i, their sum B, pilot denominator n and
three purchased increments d_i. The valid domain requires

    3 ≤ n ≤ 3,323
    B mod n = 0
    m = sum d_i ≤ 5,552
    C = B + n m ≤ n(n+5,552).

The pilot used at most 3,320 raw observations. The cumulative
increments include at most 5,552 distinct test statuses. These
bounds include all legal replay states. They also permit some
states that the archived schedule never visits. The host
controls observation timing, correct state ownership and the
mapping of inputs to tasks. The local kernels cannot check
whether a caller actually bought an input.

The seven little-endian u64 outputs are the three pre-update
probability numerators at Q=2^18, the next three exact masses
and their denominator C. A zero increment makes the first
operation a forecast without state change. Subsequent updates
use verified paid observations or the nonnegative differences
of consecutive delivered partial sums. In one local event the
settlement recomputes its pre-update forecast. No upcoming
outcome is present in the earlier call.

The direct update writes A_i + n d_i. For the gradient form
take the sum of half-Brier gradients g_i=m A_i/B−d_i and
step n/C from A_i/B. Multiplication by the new denominator C
gives the same integer, implemented without negative temporaries
as

    (A_i C + n d_i B − n m A_i) / B.

The numerator is B(A_i+n d_i) so the division is exact.
A compiler may simplify this freely. A programmer implementing
the gradient in its reduced form could use the direct routine
itself. Timing this expression tests that implementation choice.
It gives no algorithmic separation for the underlying learning
rule and does not represent deep network backpropagation.

Before the first validation branch the three u32 sums fit
in u64. Before division n is at least three and B positive.
The validated C is below 2^25. Even the unreduced sum of two
products in the gradient numerator is below 2^51, and the
subtraction cannot underflow. Q A_i < 2^43. Each rounded
probability is obtained by floor division of Q A_i by B and
one possible extra unit. The tie rank 4 times the remainder
plus 2 minus the category index is distinct for all coordinates.
Every division uses a checked positive divisor.

The harness recreates the preceding primary forecast for each
query in order and compares it with the previous full decision
commitment. It checks each receiver's final state separately
against the direct aggregate and verifies the previous transport
bill. All native outputs must equal the expected words in the
warmup and each timed pass. Timed calls receive prepared inputs.
They measure the local arithmetic, interface and comparison
without simulating a wait for feedback or chaining native calls.
