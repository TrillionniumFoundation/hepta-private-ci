# Does a one-hour change improve the next actual lookup decision?

A new panel after the first UCI 381 route test. Lock this before acquiring [UCI 501, Beijing Multi-Site Air Quality](https://doi.org/10.24432/C5RK5G) by Song Chen, 2017. All 12 stations, individual tables and no borrowing across sites. This is a different panel in the same city, with overlapping historical dates and potentially shared measurements. Report as a temporal replication within this task family. No claim of geographic independence. Reuse only the threshold 75, protocol and algorithm decisions, never UCI 381 counts.

## Timing and availability

Use adjacent local hourly rows. Fit counts from 2013-03-01 through 2015-12-31 with current and next hour both strictly before 2016. Freeze weights for every current hour starting at 2016-01-01 whose next hour exists through the end of February 2017. One preceding observed hour from training may be retained at the boundary. Skip no start for a missing current or previous value. Missing target is unanswered, costs two lookups and is excluded from loss and updates. Independent stateless queries after the freeze have no pending learning transaction. Count all gaps or duplicates and stop on a malformed calendar. This is a chronological replay. Current values at later steps can reveal preceding targets. Bind the implementation before acquisition, produce a digest of all ordered outputs before scoring, and check the prediction function only uses the current and previous observation, current hour and frozen counts.

## Arms fixed now

Bin nonmissing current values by the 26 cuts
`5 10 15 25 32 38 44 50 56 62 69 75 81 87 94 100 110 122 136 150 170 195 225 260 310 400`
(equality goes right), plus a missing bin. Fit the parent with Jeffreys smoothing. Compare the following fixed forecasts in Q20, with half-integers rounded upward and the high side selected at a tie.

* **Direction** uses one of four children per parent. Use unavailable if either observation is absent, decreasing if current minus previous is at most −5, increasing if at least 5, and central otherwise. No use of the start of a session.
* **Clock** replaces direction with the hour divided into four consecutive six-hour periods.
* **Resolution** splits each finite parent interval into four equal-width subintervals beginning at zero, the top interval at 450, 500 and 550, and the missing bin into a single occupied slot. This is a current-only control.
* **Latest** uses the parent. **Coarse** uses the seven original UCI 381 intervals fitted from scratch. **Persistence** uses 0 or 1 by the current threshold and 1/2 if absent. **Half** uses only 1/2.

All three split arms have exactly 28 parent and 112 child count slots. A child's prediction is the child's number of positives plus 32 times its rounded parent probability, divided by its number of observations plus 32. Each count slot stores two 16-bit integers. Account for history and routing separately. Fit and evaluate using actual HIA calls and independently re-evaluate the integer recurrence. Record all calls, bytes and missing targets. Only logical read counts are compared in this panel, no daemon dispatch, no measured physical read speed. A true hit costs one, a miss followed by the other side costs two.

## Decision

Require direction to have strictly lower pooled Brier and fewer logical reads than **each** of latest, clock, resolution and persistence. Against latest also require strict improvement on both metrics at the same station at least 9 times among 12. Keep every miss, tie and null. Also report matched disagreements, the exact Brier decomposition against latest and month-level outcomes. Use no station as an independent statistical replicate, make no claim about net costs, and do not revise this gate after opening the data. Post-hoc diagnostics do not change the result.
