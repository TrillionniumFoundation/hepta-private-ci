# Conditional assignment on fixed decisions

Use Python 3.12 with the standard library. Give finite.py the directory
containing cross.json and repeat.b64, the collected diagnostics from
the six-arm HARTH run and the two-task transfer. No model is retrained.
Keep the subject split, windows and row order as recorded. The HARTH
primary comparison is unchanged.

Take a new independent S/V/W draw for every individual window. The
distribution is the same across all rows. For a group the required number
of correct decisions is the ceiling of its size times the larger of
its own S rate less 0.05 and the lowest S rate in its partition.
Here a partition is one task viewed by subject or by class. An event is
that every group meets its threshold. Mean gain and elapsed time are
separate questions and are excluded from this event.

For a hit mask with integer success weight p out of 100, multiply the
generating function by (100-p + p*z)/100. Integrate the coefficients
strictly below the threshold, reversing failures and successes where
cheaper. A direct enumeration on seven rows checks both directions.
Disjoint groups in a partition are independent. Across partitions each
event is increasing in the same independent correctness bits. For one
bit the covariance of increasing indicators is p(1-p) times the product
of their increments, with p now a probability. Conditioning on the last
bit extends the inequality by induction since the conditional means are
increasing. Thus multiplying both partition probabilities is a valid
lower bound and taking the smaller is an upper bound. Multiply the bounds
over tasks because these draws are independent. Endpoints are rounded
outwards in parts per billion after all comparisons are complete.

The 95 percent cutoff is an exploratory criterion. Of 5,151 integer
percentage triples, 551 have positive gains in all three task means
and meet the 83 group constraints in expectation. Rank by the smallest
expected subject-mean gain, then descending S,V,W. Reject a candidate as
soon as a partial product is below 0.95 since unprocessed factors cannot
exceed one. The first accepted triple, rank 143, is (72,18,10). Its
worst expected mean gain is 0.635056 percentage points. Its conditional
probability of clearing all group thresholds is between 0.955330723
and 0.973511182. At (55,29,16) the corresponding interval is
[0.470459329,0.474384453]. This optimization applies only to the
specified sufficient lower-bound criterion and integer grid. The intervals
are mathematical bounds, not confidence intervals. They say nothing about
new data, new training, correlated dispatch, scoring cost, or actual uptake.
