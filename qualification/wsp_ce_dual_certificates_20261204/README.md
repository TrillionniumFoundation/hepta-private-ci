# Certified objective gaps for twelve frozen CE readouts

All **12 predeclared native CE heads** satisfy the original `1e-7` target.
The largest certified upper bound on the remaining regularized training
objective gap is **less than 2.714e-10**. An independent 150-digit directed
Decimal implementation encloses each complete primal and dual value inside
the primary 128-fractional-bit integer intervals. No weights were fitted or
modified in this qualification.

Start with [REPORT.zh.md](REPORT.zh.md), the unchanged
[primary theorem](primary/THEOREM.md), and
[REPLAY.md](REPLAY.md). Exact numerical evidence is in
[CERTIFIED_GAPS.json](primary/CERTIFIED_GAPS.json) and
[INDEPENDENT_AUDIT.json](independent/INDEPENDENT_AUDIT.json).

This closes the absence of an objective-gap certificate for these twelve
fixed-feature CE baselines. It does not certify all 207 continued candidates,
classification accuracy optimality, a nonlinear encoder, trading returns,
or production admission. The original public test task was already exposed;
this qualification opens zero validation/test arrays and makes no fresh-blind
claim. Prior validation metadata remains visible in the provenance archive.

## Contents

| Directory | Evidence |
| --- | --- |
| `primary/` | Seven byte-exact frozen source/plan files, actual certificate, witness identities, arithmetic controls and execution receipts |
| `independent/` | Separately implemented 150-digit proof, unchanged plan/narrative, complete audit and supervisor receipt |
| `evidence/` | Twelve actual integer Q NPZs and twelve original frozen model NPZs in one ZIP, payload identities, exact gap table and input manifest |
| `prior_identity/` | Original v1/v2 selection seals and retained file identities from the frozen-readout experiment |
| `review/` | Independent static mathematical/source review and explicit wording/scope notes |

`FROZEN_HEADS_AND_Q.zip` contains 24 byte-exact NPZ files. Each frozen model
archive retains its original three CE candidates and iteration traces;
only the twelve named primary candidates are certified. No feature cache,
raw market data, pocket4 private weights or private trading observations
are included. Full feature-array replay requires the externally retained,
hash-pinned public MHEALTH-derived training cache.

## Local archive verification

```bash
python verify_evidence.py .
```

This checks the complete file manifest, all archived NPZ/file/payload
identities, exact Q row/column margins, selected model/lambda chains and
interval containment. It does **not** recompute the objective without the
external training features. See `REPLAY.md` for the two original checker
entry points and immutable input requirements.

This is an isolated research archive. It changes no runtime execution,
admission schema, dependency policy, owner gate or live model. Repository
CI is not claimed green; the local evidence verifier is a separate check.
