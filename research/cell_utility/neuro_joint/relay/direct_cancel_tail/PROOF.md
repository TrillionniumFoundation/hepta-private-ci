# When does the second destination matter?

Use the categorical model and gain identity in direct_cancel_value.
The visible reservation fixes a base exception flag B. Leg i has
departure, normal and cancellation probabilities d_i,n_i,c_i. Conditional
on the model, statuses of different keys are independent. G_i is
the expected unhalved Brier reduction from observing leg i. Fix a
per-status price p. All arms also acquire the same mandatory booking
record. Optimize expected net gain relative to no status lookup.

After choosing i, a departure resolves the answer. On normal status
the residual problem discards i and retains B. On cancellation it
discards i and activates B. Compute the net marginal values x_j and
y_j for each other leg by the same gain formula on these two residual
states, subtracting p from each. Define X=max(0,max_j x_j) and
Y=max(0,max_j y_j), including the stop option even for an empty suffix.
For the remaining single decision these are exact under the model.
The value of choosing i first under adaptive continuation is

    A_i = G_i - p + n_i X + c_i Y.

Take the best first action, including stopping at zero. The strongest
pair with the second identity fixed in advance can still skip its
second query on either observation. Its value for first choice i is

    P_i = G_i - p + max(0, max_j [n_i max(x_j,0) + c_i max(y_j,0)]).

A fixed order must use j after a nondeparture if it planned a second
query, giving the same expression with x_j and y_j untruncated inside
the weighted sum. All controls include plans with fewer queries.
Linearity makes randomizing before observing any leg unnecessary for
the stated unconstrained expected objective. The quadratic number of
pairs is sufficient. For each fixed i two linear leave-one-out scans
supply all second-step values. Plan computation reuses only current
reservation features before outcomes. All policies then make their
own actual local status calls. No arm borrows another's results.

## Equality

For a given i the adaptive continuation dominates the precommitted
pair. Equality requires one second identity that reaches the
corresponding branch maximum whenever that branch has both positive
probability and positive attainable net value. A zero branch maximum
imposes no condition because stopping is permitted. If no branch is
active both may stop. This follows by summing nonnegative shortfalls.
For the *best* plans equality holds precisely when their common
no-question option is optimal or at least one adaptive-optimal i
satisfies that intersection condition. With at most two available
legs, or B already true, the two methods necessarily agree in value.
Equal value does not force identical actions in a tie.

## Strict example, independent exhaustive check

Take B false, p zero and three independent legs in D,N,C order,
with integer weights (1,2,5), (1,3,4), (2,5,1), all divided by eight.
The best single question uses the third leg. Two-step greedy and the
optimal fixed pair both have expected residual loss 207/1024.
The adaptive solution starts with the first leg, follows a normal
answer with the second, follows cancellation with the third and stops
on departure. Its loss is 204/1024. Three legs are necessary for a
strict improvement over the optional pair. The example was found by
synthetic search before this experiment. It is a witness, not a
statistical result about the public data.

The test oracle directly enumerates all worlds, observation trees
and probability masses of the resulting transcript groups. For a
group of weight w and per-answer masses u it accumulates the risk
w minus sum(u²)/w, plus actual expected fees. It does not call the
gain or posterior routines to form those risks. It covers both B
values, zero and nonzero prices, point masses, stops and the strict
example. Realized fixture Brier plus price can reverse any ordering
of expected model gains. All estimates use already studied simulator
inputs, and all selections remain read-only.
