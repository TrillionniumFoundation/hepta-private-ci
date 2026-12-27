# Direct posterior editing and two equivalent gradient steps

Consider one period at one receiver. Its three pilot counts
c_j include only allowed pilot requests, deduplicated within
each contributing pilot Cell. Put h_j=c_j+1 and n=sum h_j.
The start distribution is h/n. If a cap K is active, let
a=min(n,K), otherwise a=n. The change scales concentration,
preserving the initial mean. Let e_j count distinct new
statuses already available for this period. Let E=sum e_j.

The direct estimate has positive numerator A_j=a h_j+n e_j
and denominator B=n(a+E). On a newly available nonnegative
batch d with total m, the update is

    p'_j = (A_j+n d_j)/(B+n m)
         = p_j − (m p_j−d_j)/(a+E+m).

The second expression is one ordinary gradient descent step
in probability coordinates on one half of the sum of unhalved
multiclass Brier losses over the new batch. Its direction
sums to zero and the step stays inside the simplex. For ordinary
unhalved Brier the step size must instead be halved. This is
a batch-sum convention. A batch-mean convention requires
multiplying the step size by m for nonempty batches.

The categorical negative log likelihood has coordinate gradient
u_j=−d_j/p_j. Its natural gradient in probability coordinates
is (diag(p)−p pᵀ)u. This vector is tangent and its inner
product with every tangent v under the categorical information
metric sum_j v_j w_j/p_j equals the directional derivative
uᵀv. Its entries are −d_j + m p_j. An additive natural
gradient step in these same probability coordinates with the
same denominator therefore agrees exactly. The implementation
verifies integer identities after cancellation and clearing
denominators on every nonempty update. Positivity is supplied
by the pseudocounts, including for empty rows.

In logits z with p=softmax(z), ordinary cross-entropy descent
uses gradient m p−d with respect to z. Its next probabilities
are softmax(z−(m p−d)/(a+E+m)). These generally differ
from the direct update. For example, start from three equal
pseudocounts and observe class 0. The additive result has
first component 1/2. The first logit probability becomes
exp(1/4)/(exp(1/4)+2), strictly less than 1/2. A performance
difference is confounded by parameterization. This test cannot
justify replacing arbitrary backpropagation with a single edit.

## Information and grouping

Assign all remaining dates of a flight number to one receiver.
The pilot combines multiple copies of the same public key
if several owners observed it. The new keys are globally unique
within their stream and absent from every booked itinerary.
Each contributes at most once to one pilot-independent online
stream. An eight-round transmission contains cumulative counts.
A receiver subtracts its previous remote total, rejects a
decrease and adds the nonnegative delta at most once. The
healthy binary tree sends exactly the other seven Cells' total.
The tests include empty intervals and an identical repeat.
No asynchronous extension or mutable status is assumed.

All methods see the local new outcome after displaying their
forecasts. The synchronized deployments additionally see the
cumulative remote batch after a scheduled barrier. The direct
posterior is invariant to regrouping already delivered increments.
Logit descent can depend on batch partition and order. Neither
can use a remote outcome before delivery. Forecasts are mapped
to Q18 only for display. Exact direct state and double precision
logits persist. Equal remainders go to the earlier category.
The calendar control predicts departed before the advisory date
and neither otherwise.

The pilot metadata census first queries all training details
and associated status keys, then inspects remaining reservation
itineraries without statuses. It takes only flight numbers and
date keys from the catalogue. The in-memory public fixture is
parsed in full by the simulator library. No status for a new
key enters the estimator until the corresponding read-only
query. This is a software visibility rule on a trusted replay.
The archive itself has been used before.

## Charges

One ring installation uses eight 46-byte transfers. A dense
installation and each healthy binary-tree exchange use fourteen,
including confirmations. The isolated pilot costs zero. A panel
with longest receiver stream T pays 644 floor(T/8) additional
bytes when synchronized, even when the last epoch will not
benefit a later prediction. Combined is two independent panels,
each paying for the entire setup and census. The evaluation
harness shares observations across hypothetical policies with
identical acquisitions. The individual tariff prices every
independent run as declared, including duplicate pilot lookups.

Let U=3125 × 2^36. Displayed integer Brier losses are multiplied
by 3125. Each application byte costs U/100000 and each read
U/10. Signed gains subtract the candidate's total from the
comparator's. Free byte price and identical communication
bills give equal margins on matched paid streams. A read-free
calendar is an extra sensitivity case when independent requests
are supplied externally and there is no requirement to settle.
The fixed threshold is positive gain against every baseline in
every scenario. No search over alternatives enters this test.
