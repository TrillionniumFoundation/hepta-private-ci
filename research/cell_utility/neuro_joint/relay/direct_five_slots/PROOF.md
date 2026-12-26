# Placement and receipt controls for a five-override budget

A no-refund limit of six permits at most five changes, since
each different teacher consumes 1.2. With no responses the
prior queue always proposes its training leader. In airline
that leader is the fallback. In retail the first five requests
go to the leader, and all later requests go to the fallback.
This identity requires neither knowing the horizon nor reading
any reward. A local saturating counter taking values 0 to 5 is
enough, using three logical bits. The teacher map and domain
are assumed installed, as in the queue study. A central
dispatcher can still send the same two-byte selection ordinal.
Independent cells without a common dispatcher would additionally
need a shared order or a budget allocation protocol. Online
scores alone cannot establish that such coordination is free.

For a fixed lag, past selected reports determine each proposal,
which, together with the spent count, determines the next
assignment. The previous [delay certificate](../direct_lag_range/PROOF.md)
therefore applies by induction with the counter added to the
state. A receipt that changes time after the fifth override can
change an unused proposal, but the actual teacher remains the
fallback. This experiment keeps the full subscription to match
the original implementation. Turning it off early would require
another accounting. The uniform-lag range uses one common delay
in the two domains. No favorable delay is selected for deployment.

For the exact random control, enumerate all 81 sequences of
length four within each complete task. Every sequence contributes
an exponent vector (a,b,g,q) where a and b count requests to the
two nonfallback teachers, g is the integer success difference
versus the fallback, and q is ten times the change in success
minus the switch count difference. The first switch always uses
the domain's training leader as previous teacher. Both the actual
sequence and the fallback pay that entry charge.

Multiplying the task polynomials adds these exponents. Truncating
at a+b>5 is exact since the two request counts never decrease.
Every global assignment restricts to exactly one path in every
task. Thus the sum of the coefficients at final counts (a,b)
must be choose(n,a) times choose(n-a,b). This mass check is made
for every valid pair. Combining domains convolves the integer
histograms for the same pair of domain counts. The distribution
is uniform *conditional* on these counts. For an observed feedback
policy the counts are hindsight information. It is an attribution
control and cannot be followed ahead of time without additional
assumptions. For the original retail five slots the counts are
fixed in advance, so uniform sampling without replacement is
possible with a known horizon. Consecutive slots rotated through
that horizon hold adjacency fixed and vary starting phase.

Let a fixed comparator consume the same requests and no reports.
The field charge for a path with N requests and a full subscription
is 2N extra receipt bytes with reliable delivery including late
arrivals. A lost report can still cost its attempted bytes.
Additional key information may be charged separately. If an arm
has realized success-minus-switch advantage G, a receipt byte
price b and other incremental costs C, there is a positive net
advantage only if G > 2N*b+C. Negative C can arise from differences
in teacher cost. None of these offline comparisons establish
revenue or an operational distribution of clock offsets.
