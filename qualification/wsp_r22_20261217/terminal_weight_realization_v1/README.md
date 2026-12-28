# Terminal weight realization — execution preparation

Status: **constructed qualification PASS; real realization job not submitted**.

This package attempts to realize the already frozen CB-v2 common terminal policy
with actual shared F64 parameters. It does not rerun policy search, change its
targets, read a holdout, or deploy a model.

## Frozen arms

| Arm | Mutable parameters | Exact budget |
|---|---|---|
| ORIGINAL_BIAS_ONLY | Original b2[3] word | Absolute difference at most4 |
| NEW49_ROW_BALL | W2[3,0:48] and b2[3] | Sum of49 squared F64-as-real differences at most16 |

The second family is a disclosed extension. The original radius4 was not a
49-dimensional profile. Both retain the original full4x48 GEMV and F64 sigmoid,
all other branch words, and the original shared A prefix/Q outputs.

The scalar proposal intersects exact-real strict signs, then takes one nearest
representable in-domain word. The new row proposal uses a fixed convex
minimum-norm halfspace problem with margin2^-20 and a fixed numerical proposal
buffer2^-30. It runs closed-form dual-coordinate updates, without BP/autograd,
and stops at the first predeclared checkpoint with exact postserialization
primal admission. Numerical exhaustion alone never establishes infeasibility.

Exact dual bounds separately check requested margin and zero-margin closure.
A bound uses max(lambda dot b,0); a positive value with zero A-transpose-lambda
is a contradiction, while nonpositive values cannot be squared into a false
positive bound. None of these real-affine exclusions is promoted to an
all-physical-F64 or all-beneficial-policy exclusion.

## Execution evidence required

The runner binds the completed v2 receipt and imports the sealed v1 IR before
revalidating the original302 inputs. It explicitly counts the extra one
existing parent gzip and32 existing FORWARD reads needed for full physical
routing. It verifies the exact original ROG numerical profile and all15066
cached original p/z words before fitting.

A candidate is serialized, applied only to an owned private image, read back
into the validation callback, and evaluated with the original full4x48 shape
on all15066 old hidden vectors. All64 active targets must match. The2234
zero-occupancy T6 classes are free to follow the actual head, rather than being
forced to v2's canonical STOP completion. The unchanged original64 root-law
evaluators and original group/risk gate must then agree exactly with the
v2 target's complete laws and objective. Only a restored private image can
produce a successful arm receipt.

This is cached final-head execution, not a new encoder/first-layer forward.
Private F64 transactions and QP orchestration here are Python host code, not
a newly claimed HIA kernel. No original data/model file is writable.

## Constructed qualification already executed

QUALIFICATION.json is the byte-identical copy of QUALIFICATION_ATTEMPT_1.json:
15 groups passed in2.777953112 seconds, using15069 constructed F64 head rows
and128 calls to the unchanged original whole-law function. No actual target,
hidden array, checkpoint, or private scientific input was read.

The checks cover exact ball boundaries and one-ULP rejection, strict scalar
intervals containing no F64 word, shared QP primal/dual evidence, nonpositive
dual numerators and zero dual vectors, unauthorized/nonfinite/extent rejection,
the real source decoder's STOP tie, known-image inverse restoration and unknown
image/inode refusal, complete target receipt bindings, and -O refusal.
A complete15066-row constructed integration deliberately changes all2234
inactive completions from STOP to CALL while retaining every root law and gate.

The local NumPy version recorded by qualification is not the ROG profile.
Actual scientific dispatch must separately pass the pinned Python3.12.16,
NumPy2.3.5/OpenBLAS identity gate.

## Files and provenance

- realize_core.py: numerical proposal, exact rational margin/budget/dual checks,
  scalar interval, full payload mask and actual4-row decoder.
- realize_io.py: completed v2 target binding, old output reads, complete physical
  row coverage, unchanged original64 root validation.
- owned_shadow.py: ordinary synchronous known-image swap/readback/inverse.
- run_realize.py: source/resource/numeric admission and the single fixed run.
- policy_core.py, retained_io.py, resume_ir.py: unchanged published CB-v2 modules.
- qual_projection.py, qual_route_t6.py, qual_terminal_substitution.py,
  qual_objective.py: exact original functions used in constructed qualification;
  the real runner checks them against its locked original source bundle.
- DESIGN_ZH.md and PROTOCOL.json: mathematical scope and frozen method.
- SOURCE_LOCK.json, EXECUTION_INTENT.json and MANIFEST.json: dispatch/publication
  identities; the H request remains owned by the parent agent.

No claim of minimum-norm optimality, fresh-data quality, production admission,
all-network optimality, or fair49-dimensional training superiority is made.
A same-target/same49-ball Adam/GD comparison will use a separate frozen protocol;
the earlier single-bias Adam is not that comparison.
