# Independent fixed-Q147 primal-dual certificate

## Result

The unchanged `closest_highest` candidate is feasible for every one of the
19,801 original rational constraints. One predeclared NNLS proposal over the
38 rows whose exact slack was at most 2^-24 produced 38 nonzero, nonnegative
multipliers. An independent Fraction checker then verified every original row,
the Q increment norm, and the exact primal-dual gap identity. The numerical
optimizer's success flag is not a premise of the certificate.

| Quantity | Value |
|---|---:|
| Candidate objective P | approximately 0.005478127027423062 |
| Certified dual lower bound D | approximately 0.005478126203503294 |
| Exact gap P-D, displayed approximately | 8.239197687844843e-10 |
| Gap / candidate objective | approximately 1.5040172757221736e-7 |
| Half of stationarity residual squared | approximately 1.085917068625856e-30 |
| Complementarity term | approximately 8.239197687844843e-10 |
| Minimum original-row slack | approximately 2.3282939327117557e-10 |
| Distance to the unique fixed-polyhedron optimizer, outward upper bound | 0.000040593589858116376681 |

`RESULT.json` contains the exact rational values. Its gap is strictly positive;
this is a quantified bound, not a declaration of exact optimality or a pass
against a tolerance chosen after seeing the result. The displayed distance is
rounded outward by integer arithmetic and checked by exact squaring. The
relative gap above is a descriptive scalar derived from the exact gap and P;
it was not used for selecting the proposal or an acceptance threshold.

The completed objective can decrease by at most the gap within this particular
fixed polyhedron. The nearly zero stationarity term and positive
complementarity term show where this certificate's gap comes from. They do not
prove that no better dual certificate could exist, and do not certify any
increase in model utility.

## Exact claim and limits

The problem is min 0.5 ||q-q0||^2 subject to the original Cq >= rhs, with Q147,
Belief49 and safe witnesses fixed as in the pinned inputs. All finite binary64
candidate, center and multiplier words are interpreted as exact rational
numbers. The source solver's extra 2^-32 numerical tightening is not substituted
for the original right-hand sides. For any nonnegative multiplier vector,

D = lambda^T(rhs-Cq0) - 0.5 ||C^T lambda||^2

is a lower bound, and the verifier proves

P-D = 0.5 ||q-q0-C^T lambda||^2 + lambda^T(Cq-rhs).

Unselected multipliers are zero. All terms, all feasibility checks and the norm
comparison are exact. Candidate Q and Belief words match the pinned NPZ
bit-for-bit; the independent Q norm matches the upstream exact record. The
Belief increment norm was **not** independently recomputed, because its original
center is absent from these four diagnostic inputs.

This result is limited to fixed B / fixed witness Q147. It is not a joint196
optimum, a proof over all possible witness policies, a global NDU optimum, a
fresh-world result, or a model-quality comparison. No candidate was changed; no
Actor, model forward, random draw, new world or holdout evaluation was run. The
four pinned inputs were the only scientific inputs read.

## Freeze, execution and resources

The exact sources, protocol and four input identities were frozen at
2026-12-17T17:10:16.812265+00:00 and preserved in a separate immutable Library
archive before the diagnostic started at 17:11:11.534879+00:00. The two recorded
UTC timestamps come from this executor; the Library receipt establishes the
stored artifact identity, not an external trusted timestamp authority.

Actual execution exited 0 in 8.335289353002736 seconds (8.078539012996771 seconds
inside the diagnostic). NNLS ran once, returning in about 0.54 seconds. Its
predeclared child deadline was 60 seconds; the outer process deadline was 300
seconds, with a 240-second internal soft deadline. No deadline fired. Peak
parent RSS was 167,364 KiB. Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0 were
recorded. Six analytic arithmetic checks passed as part of this one execution.
These checks are not model tests.

`diagnose_fixed_q147.py` separates proposal generation from `exact_dual.py`,
which has no model, random, optimizer or filesystem import. The fixed active-set
cap was 2,048; exceeding it would have skipped NNLS without truncating rows or
claiming a nontrivial certificate. No retry, regularization or threshold change
was used. The create-only attempt directory and `NNLS_STARTED.json` retain the
single-attempt identity. Input and source hashes were checked before and after.

## Public and private evidence

The public whitelist contains only the independent source, mathematical proof,
frozen protocol and identities, exact scalar results, timing and process logs.
Raw NNLS multiplier words, selected original row indices and the exact sparse
witness are preserved separately in a private Library artifact; they must not
be added to public Git. The original checkpoint, constraint rows and NPZ are
not copied into this public package. Their SHA256 identities are in the
protocol and result. Reproducing the certificate requires access to those
pinned private inputs and the private witness; this public report does not
pretend that hashes prove input provenance or outcome authenticity.
