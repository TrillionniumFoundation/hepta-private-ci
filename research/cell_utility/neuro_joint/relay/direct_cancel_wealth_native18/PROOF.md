# Exact paid pair at the native interface

A frame holds 18 little-endian unsigned 32-bit words. The four
positive integer masses sum to W=2^24. The following four rows
of three probabilities each sum to Q=2^18. The next word is
3 before observation or the label index 0, 1, 2 after payment.
The last word is D=2 or D=4. The output has seven little-endian
64-bit words, three forecast coordinates and four masses.
Any wrong input length, short result area, invalid normalized
state, outcome or rate fails before a result is written. A
forecast-only call receives the sentinel and leaves state alone.
A missing label must never be replaced with a guessed index.
Binding the two calls to the same task and allowing only one
settlement remain host responsibilities.

The largest-remainder rule ranks each coordinate by
4 times its remainder plus 2 minus its index. These keys cannot
tie. The number of strictly greater keys determines whether a
coordinate gets one additional unit. Integer division of the
available masses and index-order residual handling agree with
the Python rule.

For an endpoint row q, displayed probabilities p and label y
in lattice units, write the positive shift for the reservation
as

    D Q² + Σ p_j² − Q p_y − 5Q + Q q_y − Σ p_j q_j.

This is exactly D Q² + H_i − 5Q from direct_cancel_wealth18.
The initial D Q² exceeds Q p_y + 5Q. The completed expression
is positive and each subtracted product is nonnegative. There
is no intermediate unsigned underflow. The companion proof
bounds the final product including upward rounding below 2^63.
Input normalization sums use at most four unsigned 32-bit words,
which cannot overflow u64. Validated rates provide only positive
divisors.

The benchmark checks each task as a pair, verifying both kernels
against the retained prediction and the independent rational
transition before advancing shared reference state. Timed
panels use separate prepared records in that order. They
include indirect calls and output comparison but do not await
real feedback. The copy path reproduces expected output without
running the rule. Its cost is reported separately. These
in-memory application frames are local ABI traffic and incur
no additional simulated inter-Cell exchange.