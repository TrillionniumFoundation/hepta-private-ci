# Fixed-router retention analysis

This is a read-only mechanism analysis of the already consumed final pool from the calibrated router experiment merged in main 7b19b2269f57776d464d0f5364dd601a2765ba2b.

The original primary result remains fixed at candidate 1/full and threshold -541442. The analysis preserves that result and computes the complete feasible tradeoff of the same archived parent predictions, child predictions and integer route margins. Every row has already been exposed by the original final evaluation and the full repository audit.

## Questions

1. Can any permitted integer threshold preserve every originally correct old row while meeting the original minimum of 1522 correct new rows?
2. How many of the original errors arise from choosing an incorrect child over a correct parent, from withholding an otherwise correct child, and from both available predictors being wrong?
3. What change in attainable retention and transfer occurs between the 160-row development panel and the consumed 3823-row final panel?

## Exact derivation

The original routing rule selects the child exactly when its archived integer margin m is greater than threshold t. Let H contain the old rows where the parent is correct and the child is wrong. Zero old regressions is equivalent to t being at least max(m_i for i in H), subject to the original permitted interval [-16777216, 16777216]. Equal margins switch together.

On this archived panel the parent has zero correct new rows. Consequently the number of correct new rows is the number of correct child predictions with m greater than t. It is monotone nonincreasing in t. The smallest feasible zero-regression threshold therefore gives the largest attainable number of correct new rows under exact old retention.

The script also enumerates every constant-decision threshold interval with integer arithmetic. An independent direct row scorer checks both endpoints of every interval, the original frozen threshold, and the derived retention boundary. The interval enumeration and the bound must agree.

## Evidence and cost

The complete final archive SHA-256 is 87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d. The archived intact result SHA-256 is 32a3c60bea10430d9dfda8897de475e582cd693e51970ec9b170de248e8e4e45. The corresponding development result SHA-256 is 968bec466305c5e48353cebaaeaf7b2d771fc7e4c8e187cf438edf590d82b6e3.

The outputs retain all intervals, all harmful old rows, complete row-level error attribution, source hashes, and actual CPU and wall time. The procedure executes zero model forwards, zero fits, zero native effect calls and zero new independent tasks. Any boundary reported here is descriptive of these consumed observations. Adoption remains false.
