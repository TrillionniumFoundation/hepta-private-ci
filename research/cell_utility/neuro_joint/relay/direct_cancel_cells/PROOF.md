# A two-cell factorization with an exact centralized control

For each distinct training flight/date key observe departure D,
nondeparture without cancellation N, or airline cancellation C. Each
profile bucket has counts d,n,c and total m. The direct predictive
vector is (d+1,n+1,c+1)/(m+3). One binary cell estimates departure
probability A=(d+1)/(m+3). The other estimates cancellation among
nondepartures, B=(c+1)/(c+n+2). The combined vector is
(A,(1-A)(1-B),(1-A)B). Since 1-A=(n+c+2)/(m+3), this is exactly
the direct predictor, including previously unseen dates. The binary
prior on departure assigns two pseudocounts to nondeparture. An
independent fair one-one prior on both branches would change the result.

The conclusion holds when counts and priors align. Global versus
day-specific branches and the disjoint-label versions need not agree.
In the latter cases a training key is assigned by a fixed hash to one
of two halves. Every relevant departure cell consumes the departure
indicator of its assigned keys. The conditional cell receives only
nondeparture examples for its own assigned keys, selected by the
training observation collector. The collector reads the entire set for
all comparisons, including those that would discard half the labels.
No predictive arm reacquires discarded labels at deployment.

## From leg distributions to policy distributions

If the purchased observation is a departure, return unit probability
on referral. Otherwise let h be true when the reservation alone already
satisfies an exception or the queried leg is cancelled. Across the
remaining legs multiply each leg's nondeparture probability to give P
and each leg's N probability to give Q. For h true set Q to zero.
The answer distribution in deterministic tie order is (1-P,Q,P-Q),
respectively referral, decline, request further confirmation. Empty
products equal one. This algebra assumes conditional independence for
unqueried legs. For two perfectly correlated legs each equally likely
departed or available, the true probability of at least one departure
is one half, while the formula gives three quarters. Equal marginal
probabilities alone cannot identify joint success. The role of the
earliest-day query is fixed independently of train and test outcomes.

This same hand-specified policy logic is given to all arms. The
architecture and labels are supplied by the benchmark designer. The
identity establishes equivalence of probability vectors, selected
actions and unhalved multiclass squared error. It offers no evidence
for automatically discovered modularity or a training-speed advantage.

## Cost and audit boundary

The raw public tool collector stays local. Represent a deployable table
as four bytes of profile, branch and unsigned row count followed by
a four-byte bucket index and three or two unsigned 16-bit counts
per row. Check inverse parsing byte for byte at the value level.
No row is omitted from a branch when its conditional count is zero.
All fields are big-endian. Distinct branches are separately framed and
charged. The table experiment covers local serialization only. It has
no remote handshake, transport header, feedback collection fee or
model execution receipt.

Commit to the ordered forecaster outputs before independent audit.
Given the frozen roster and program, iterate held reservation keys in
sorted order internally, budgets in the declared order and all model
outputs in POLICIES order. Stream a JSON list of exact rational strings
per request and budget with a newline separator into SHA-256. No key
or reservation body is published. Verify the commitment before the
full-read scoring pass. This is an integrity check on known reused
fixtures. It cannot make prior exposure disappear. Counterfactual
recommendations remain offline, including mistaken confirmations.
