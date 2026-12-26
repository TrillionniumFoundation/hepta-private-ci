# Same-tick decisions and response coding

Each of three streams has a fixed teacher and a reliable common tick
ordinal. No assignment is postponed to the next tick. In the explicit
one-byte control the stream names the teacher, the tick names the
request, and a single byte after the tick signals assignment with or
without a return subscription.

## Causality

Consider the completed reports prior to advancing the clock to the
current release. Let a/b be a teacher's exact posterior, with
0<=a<=b. Outstanding previously subscribed labels have total weight h
for this task. If some return now, let their weight be u<=h and their
success mass v between zero and u. Then

    a/(b+h) <= (a+v)/(b+u) <= (a+h)/(b+h).

Both extremes are attainable when all pending labels return and
are uniformly zero or one. Thus treating all outstanding reports as
present but unknown gives the exact same endpoint test as allowing
arbitrary availability and values. A teacher can be chosen ahead of
the pulse when the lower-end winner, with original tie order, beats
every rival's upper endpoint, or when the override budget is exhausted.
The prior [certificate proof](../direct_needed_bits/PROOF.md) applies.
No actual future arrival time or bit enters the test.

If forced, include the decision in the pulse sent to that teacher.
The peer handles previously outstanding reports first and places
the new assignment in its own queue at the current tick. If uncertain,
wait for the current tick responses, score normally and send an
explicit byte. In both cases the dispatcher recomputes the ordinary
choice once all responses are known and checks the resulting action
and subscription. Once the fifth override occurs, its own message
and all later ones lack a subscription. Both endpoints still drain
all earlier subscriptions.

## Indexed responses

For one teacher let n<=152 be the number outstanding before a tick.
Order that list by issuance. A report with index j in this list
and success z has value 2j+z. The values 0 through 253 fit one
byte. Values 254 through 303 use byte 254 and the excess 0 through
49. Byte 255 ends the tick. Reports refer to positions before any
removals. Send strictly increasing positions and remove them in
descending order. Thus the new lists coincide regardless of which
requests finish first.

## Grouped responses

For k distinct positions j_1<...<j_k use the colexicographic rank

    r = sum_{u=1..k} choose(j_u,u).

By induction the subsets ending at j_k occupy the consecutive
range from choose(j_k,k) through choose(j_k+1,k)-1. Recover each
largest position greedily and subtract its binomial coefficient.
Append the k success bits below the rank, lowest bit for j_1.
There are exactly choose(n,k)*2^k such words. Send a single count
byte in place of the old marker and then the minimum fixed number
of whole bytes for that many words. Reject lengths or ranks out
of range. In particular, k=0 requires only the count byte.

Only the sorted positions and return values within a common tick
are preserved. The sub-tick chronological order of completions is
not encoded. Counts, weighted means and the no-refund counter use no
such ordering, so each decision is unchanged. This property would
need rechecking for an order-sensitive online optimizer. A shared
tick, retained pending list and reliable delivery are required.
All clock bytes, markers and child controls remain charged. Omitted
task-key and fixture transmission are not free in deployment.
