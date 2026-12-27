# Compare conditional cells with a centralized learner under the same query budget

Reuse direct_cancel_read's pinned public simulator and task definitions.
Retain the account split and count overlap both by flight/date and number.
The archive database, date rates and predecessor tests are familiar.
This is a new comparison on reused data. Read-only shadow recommendations
cannot approve, execute or send a cancellation. Do not alter the database.

Fit from one training scan using every distinct known flight/date once.
One category D means departed, C means airline cancellation, N means
neither. Use an add-one prior per category. Never use exact key identity
to retrieve a training status for a test prediction. Partition disjoint
training labels by the low bit of the first SHA-256 byte of UTF-8
'cancel-cell-v1/' plus flight number, slash and travel date. Use this
partition for the half-label controls. Record how many distinct labels
and usable conditional labels each branch receives.

One group uses only the mandatory reservation lookup. The other buys
one additional actual status query for the earliest travel date, breaking
ties in reservation order. All methods get the same observations for
the same budget. No trained ordering or unrequested answer is visible.
For unknown legs compare these ten configurations plus one exact recheck.

1. Calendar rule predicting D for strictly earlier dates and N otherwise.
2. Global categorical frequencies.
3. Categorical frequencies by dates before, on or after policy day.
4. Categorical frequencies by exact travel date.
5. Binary departure by date with global conditional cancellation.
6. Global departure with conditional cancellation by date.
7. Departure by date from half zero, cancellation given nondeparture
   by date from half one.
8. The reverse assignment.
9. A categorical date table using only half zero.
10. A categorical date table using only half one.
11. Separate departure and conditional cancellation tables by date,
    using all the same labels and prior as the full categorical learner.
    Check exact equality with that learner for every prediction.

A binary departure cell has prior counts one departure and two other,
a conditional cell one cancellation and one other among nondepartures.
Known queried status is used exactly. Combine unknown legs with a
conditional independence approximation, then use the fixed policy
logic. Characterize the dependence assumption and show a counterexample.
Do not count this fixed topology or hand-coded policy as autonomous growth.

With a locked fit, produce a pre-audit aggregate commitment to ordered
per-request forecasts and actual read totals, excluding raw identifiers
and contents. Only score after verifying that commitment. Use exact
rational probabilities. Choose the most probable answer, breaking ties
in order refer, decline, confirm. Report unhalved multiclass Brier loss,
accuracy and false confirmations on valid fixtures, and separately
audit unsupported cases. Keep request-level and equal-account summaries,
per-account paired comparisons against the calendar and three-period
rules, and exact and flight-only overlap subgroups. Record full training
scan and held read counts, distinguish the shared implementation from
per-arm deployment costs, and show aggregated table traffic using an
explicit fixed counter encoding. Keep all failures and both label splits.
No simulator record leaves the local process.
