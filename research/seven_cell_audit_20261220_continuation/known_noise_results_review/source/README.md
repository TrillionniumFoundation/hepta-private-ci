# Independent completed-study review

This reviewer imports no producer numerical, generation, reporting, native-runtime,
or fitting code. It makes no native calls and produces no additional study samples.
It checks already retained inputs and targets only after explicit root authorization.
The original fixed 32 cases remain 8 seed units, regardless of review computation.

`review_math.py` solves physical-unit backward-Euler equations and the two-column
instrument moment system by generic `fractions.Fraction` Gaussian elimination.
The other modules re-fold all saved integer observations, check actual native
before/after frames and parameter bytes, and reconstruct complete free rollouts,
exact squared errors, every fixed comparison and all eight seed signs.

Before review, the five Python files and this description are copied into a new
source capsule with SHA256 manifest. Run only its copied `run_review.py` using the
root-authorized source, fit and result pins and the artifact manifest entry pin.
The entry and exit evidence hashes are recorded. Failed review attempts are kept
in separate new directories; a corrected reviewer must receive its own new source
capsule. A checker failure never licenses changing the study or its endpoints.

The review checks actual call counts, native nanoseconds, scoring visits, restored
models and the sums of the recorded stage ledgers. It cannot retrospectively prove
unrecorded process isolation, wall-clock exclusivity, or forward canary bytes that
the pinned forward transport checked but did not retain. Published stage runtime
receipts remain records of those runs; offline review time is additional cost.

Usage after authorization:

```text
python -B source/run_review.py --study RESULT_ROOT --source-root PRODUCER_SOURCE
  --source-pin SOURCE_SHA --fit-pin FIT_SHA --result-pin RESULT_SHA
  --artifact-pin ARTIFACT_SHA --output NEW_REVIEW_OUTPUT
  --authorized-completed-study
```

The separate IV error-bound note is a derivation only. It introduces no new cutoff,
arm, threshold, data generator, optimizer, study endpoint or native qualification.
