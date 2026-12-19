# Completion-aware NDU control

Run both data-only reviews from this directory with Python 3:

```bash
python review_actual_outputs.py
python review_completion_outputs.py
```

They check 1,056 and 510 identities/arithmetic/result conditions, respectively.
They inspect previously executed experiments, without new model calls.

The initial natural-media run saved 32 empty representative texts. The later
completion-constrained run completed 16 proposals: all CE gates passed and all
content gates failed. Each gated arm proposed an identical candidate four times.
Cost savings are legitimate utility gains when task requirements are met; they
do not establish improved content. The componentwise content gate is an extra
condition of this experiment, not a universal requirement of NDU optimization.

THEORY_ZH.md contains equations and proofs. REPOSITORY_AUDIT_ZH.md records
coverage. JSON reviews preserve exact scope, source identities and limitations.
Rust execution evidence is recorded separately from these data-only reviews.
