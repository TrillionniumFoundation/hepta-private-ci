# Independent static review before model calls

The parent read PLAN.md and the full NATIVE_DERIVATION.patch before sealing.
The review confirmed that the candidate is fixed after the complete 25-target
map, exactly 32 linear and 32 NDU calls are planned, and original joint safe
tables, native score/margin gates and both full-cohort value conditions are
checked. Zero-mean pairs remain in the cohort. Source/resource failure cannot
change the selected candidate. No new model call was made during this review.

Failure paths explicitly clear both overall qualification flags, including
late errors and input identity failure. Per-objective numerical observations
are retained separately from the final combined qualification verdict.
