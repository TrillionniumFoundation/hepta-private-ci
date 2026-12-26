# Common state without an activation message

Under the trusted full-recipient premise both the root and
scheduler recover the same set of final quotes. They know the
number of keys, the packed price dictionary length L and the
response length R. No buyer assignment, gross savings or current
response is needed for this estimate. A fixed policy is part of
the session configuration. Let S be the actual gross bytes saved
on the other six downlinks if the map is usable.

At a nonempty window both ends evaluate the same selection rule.
A declined window sends no extra status. The position counter is
advanced, with no outcome update. When attempted the root gets
the map or drops it after transmission. Use of a valid map gives
S−R−1−c, and fallback gives −R−1−c, where c is the price of one
extra write. The status byte goes on the following regular
downlink and is charged here once. For the gross-feedback rule
append two more bytes, equal to S on success and zero otherwise.
The amount fits because the six packed price fields each have
at most 32 keys with a finite 16-bit amount.

The root can update when it produces the receipt. The scheduler
must consume the receipt before deciding in a consecutive window.
By induction the two states immediately before each decision
are equal. There is no request, no extra write on the status path
and no cross-deployment history. This proof requires a common
calendar, a reliable confirmation path and no incompatible
time-dependent policy. An omitted status leaves the window
unresolved. A planned counter and a forecast do not establish
agreement after a link outage.

## Partial feedback

All private user histories other than the stated map observations
are outside the decision. A pseudocount estimate q asks if
5 L q is strictly greater than R+1+c. This forecast estimates
five avoided copies. Some recipients may already know the price,
or require a correction as providers. Both the forecast and the
extra-feedback estimate may be wrong. A failure can suppress the
next purchase. An unasked opportunity then cannot improve q.
The gross variant's test with a prior 5 L is

    previous realized gross + 5 L > (attempts + 1) (R+3+c).

With identical past and the same visible F, one possible world
drops a sent map while another delivers it with S>R+1+c.
Any policy querying with positive probability loses against never
querying in expectation in the former. A policy that never tries
cannot capture the latter. There is no universal pointwise
dominance, even when the final keys are known for free.

## Exact stress distribution

For n active opportunities with success bits z, enumerate all
2^n strings. A path with k positive bits has probability

    p^k (4−p)^(n−k) 4^(4−n) / 256

when independent success probability is p/4, for p from zero to
four. Use 0^0=1. The integer weights sum to 256 by the binomial
identity. The small maximum n comes from this public sample.
Hidden bits are used only to evaluate the counterfactual arms
that would have purchased them. Keeping the number of failures
fixed and taking minima and maxima gives an order sensitivity
range. These are stress cases, not observed packet-loss rates.
Neither the hindsight best fixed policy nor the sum of positive
per-window savings is available online. The latter is an upper
bound for the registered choices on a fixed trace. The status
policy cannot opt out of failed purchases retroactively.
