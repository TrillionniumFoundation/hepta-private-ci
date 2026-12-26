# Exact single-coordinate editing and the matched gradient

For a fixed cell and slot, let y₁,…,yₙ be the maximum direct
party fares it observed on n distinct completed dates. The last
observation for a given date is incorporated only at its close.
Use one coordinate of a linear one-hot readout. Its cumulative
loss is the sum of (w−yⱼ)²/2. When n is positive the unique
minimizer is Sₙ/n, with Sₙ equal to the sum of fares. No update
to another coordinate is needed. The empty coordinate uses zero.

On the nth available example the backward derivative is w−yₙ.
A normalized gradient step from the previous solution gives

    wₙ = wₙ₋₁ − (wₙ₋₁−yₙ)/n
       = ((n−1)wₙ₋₁ + yₙ)/n
       = Sₙ/n.

The first step has unit learning rate and starts the induction.
Both methods therefore give identical unrounded predictions, squared
errors, and threshold decisions. If all other service transitions
are deterministic the complete message and budget histories also
agree by induction. This identity depends on the one-hot model,
unregularized equal weights, coordinate-specific example count,
identical initial state and exact arithmetic. For example at a
first observed fare of 100, the fixed half-step predicts 50 while
a direct update predicts 100. Rounding 201/2 down to 100 loses a
strict improvement over 100. No advantage over all backpropagation
follows from a difference against a fixed learning rate.

In this 12-date test the accumulated integer numerator is bounded
by 12(2³²−2), and the observation count by 12. A packed state using
one 64-bit unsigned sum and one byte of count needs 3456 bytes for
384 slots at one cell, excluding the current day's collection and
all program overhead. The normalized gradient can use the same
representation. For the half-step, the exact numerator over a
denominator 2ⁿ is at most (2ⁿ−1)(2³²−2), which also fits. Python
object sizes differ from this representation. A generic rational
implementation and a reduced arithmetic implementation need not
have equal throughput.

## Forecasts cannot certify a purchase

Only same-date, already observed, complete transfer prices may
be sent. The forecast can admit a sender that has yet to see an
expensive direct option locally. A strict improvement against the
receiver's actual confirmed direct quote still requires a fresh
tool check. With fixed inventory it lies in the previously evaluated
complete coverage. Publication is monotone before quotas. It need
not be monotone after quota allocation. For example place an extra
forecast-admitted price at an otherwise empty early boundary and
leave a public balance of one opportunity. It may be irrelevant
to all buyers. A useful later same-day-approved price now has no
authorization. The earlier apparent improvement spent an opportunity
without creating revenue. The tests exercise a concrete reachable
version of this example.
