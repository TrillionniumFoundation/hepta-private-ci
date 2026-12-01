# Q147 repair coverage, fixed-B49 limits and an exact radius exclusion

## Result

This diagnostic uses the already disclosed, failed 128-world confirmation from
`wsp_advantage_repair_20261201`. It generates no worlds, fits no new candidate and
does not change the failed adoption decision. The source is the complete fit53
Renewal checkpoint, not a production trading checkpoint.

There is now a concrete norm-budget obstruction. Twenty necessary action-order
constraints, drawn from twelve retained worlds, imply

`||delta_Q147||_2 >= 3.5772704763671683`.

The original shared radius is `0.6715563592406009`: at least 5.3268358301 times
that radius is necessary for this stated target. An independent verifier reloads
the twelve original graphs (6,811 states), recomputes their restricted optimal
actions and checks the exact rational dual inequality without an optimizer.

The target is **every uniquely optimal action at every retained state, with the
body and B49 fixed**. This is stronger than improvement of the initial value.
The certificate does not say that every useful edit is impossible, that initial
optimality is impossible, or that no unconstrained linear head can implement the
target. All twenty supported comparisons are WAIT versus a terminal submission;
the lower bound is already witnessed by the WAIT row of the readout.

Two other results narrow the remaining work:

| Diagnostic | IID: 64 worlds | OOD: 64 worlds |
|---|---:|---:|
| Worlds with an unavoidable optimum gap when B49 is frozen | 7 | 19 |
| Mean unavoidable gap | 0.0002307721 | 0.0158068902 |
| Largest unavoidable gap | 0.0064076257 | 0.2 |
| Mean possible gain over KEEP with arbitrary continuation decisions | 0.1184140958 | 0.1796691862 |
| Wrong fixed terminal choices at deadline states | 493 | 2,030 |

These are supplied-model utility units. They are neither trading returns nor
statistical estimates from a new holdout. The remaining possible gain shows why
the radius exclusion must not be used to claim that all improvement is blocked.

The complete dataset contains 6,449 exact H49-plus-legal-mask collision groups
(13,479 rows), but none has incompatible restricted-optimal action sets. This
does not prove that the representation is sufficient in general. It means that
exact duplicate features are not a demonstrated obstruction in these graphs.

## Why freezing B49 can itself prevent the full optimum

The policy scores are

`[0, Q_wait(H49), Q_read(H49), Q_repair(H49), 1-2*belief, 2*belief-1]`.

With the body and B49 frozen, the ordering of STOP, SUBMIT_0 and SUBMIT_1 is fixed
at each state. A Q147 edit can postpone a terminal decision; it cannot choose a
different terminal action when it terminates. At tick 6, continuation is illegal,
so no Q147 value can change that terminal choice.

To obtain a valid upper bound for every possible Q147 edit, the diagnostic allows
arbitrary continuation decisions at every state while retaining just the best
fixed-score terminal action. Exact rational backward induction computes the
optimal value in this larger class. It upper-bounds any actual linear Q147 head.
Comparing it with the unrestricted own-law optimum proves the reported gaps.
It does not assume that the original learned belief is a true posterior.

## Radius certificate and numerical envelope

At a state with a unique restricted-optimal action, realizing that action requires
its computed score to beat each legal competitor. With frozen H49, every such
comparison yields a necessary affine inequality `a_i dot delta >= b_i`. Terminal
scores have no editable coefficient. The diagnostic retains 63,301 such
necessary comparisons across 59,256 states.

Each comparison is relaxed by `2^-30 = 9.313225746e-10`. This relaxation accounts
for the original and edited binary64 dot-product errors. Throughout the original
ball, the verified bound for all four possible dot-product error terms is
`1.659131883e-12`, over 500 times smaller. Coefficients are exact stored H49 words;
lower bounds are rounded downward. The proof assumes ordinary binary64 rounding
with gradual underflow, the frozen 49-term readout evaluation, and unchanged
body/B49. It is not a certificate for a different hardware kernel or a refitted
hidden representation.

For any nonnegative weights `lambda`, every feasible edit must satisfy

`b dot lambda <= (A.T lambda) dot delta <= ||A.T lambda||_2 ||delta||_2`.

The LP is only a witness finder. Its convergence or dual tolerance is not trusted
as the proof. After five rounds of deterministic constraint generation, twenty
positive binary64 dual words give

`b dot lambda = 0.11119814546796984`,

`||A.T lambda||_2 = 0.03108463455659497`.

The verifier interprets every word as an exact dyadic rational and proves

`(b dot lambda)^2 > R^2 * ||A.T lambda||_2^2`.

It also reconstructs the source half-spaces and their unique action targets from
the original retained graphs. This establishes exclusion of the shared ball,
not absolute linear infeasibility: `A.T lambda` is nonzero. No solver or random
sampling is used in the independent verification.

## What the new failures say about coverage

The repaired-gradient arm has three occupied actions with negative exact KEEP
advantage, in two IID worlds. They include READ-to-WAIT, READ-to-SUBMIT_0, and
SUBMIT_0-to-REPAIR. Thus the old WAIT-to-READ failure is not a complete catalogue
of the defect. Protecting only the two old graphs leaves other action boundaries
unconstrained. Its worst new advantage is -0.1995371206.

The repaired direct arm has fourteen strictly negative occupied advantages in
twelve worlds. One is only -7.78e-16 under the stored graph's floating words and
is not evidence of an economically meaningful loss. Negative local advantages
can also coexist with gains elsewhere in the same world; the counts are not a
count of negative initial returns. Full world-level gains remain in the previous
sealed confirmation.

All preservation constraints based on `A_KEEP >= 0` admit the zero edit. Adding
more such constraints alone cannot make the safety problem infeasible. A claim
of conflict needs an explicit nonzero progress requirement, a required action
pattern, or a distance-to-target constraint. The radius certificate above has an
explicit action-pattern target and is reported only for that target.

The present evidence supports a coverage problem and a bounded-head limitation.
It does not support blaming exact H49 aliasing, inventing a successful new
candidate, or increasing random trials until a favorable mean appears.

## Information available to a native guard

The reference `Oracle` computes expectations under the checkpoint's declared
physical transition tables, a fitted observation/decoder law, the public prior,
and the complete public schedule of future drives, costs and observation delays.
It conditions only on already completed observations. The graph construction
does not read a future realized label or a future packet payload. Counterfactual
branches are integrated under that supplied law.

This is still a model-based oracle. In the supplied task, future drives and the
schedule are explicitly public; in a market, the realized future path is not.
An actual deployment must supply causal forecast laws or calibrated uncertainty
sets instead. The current exact advantage and value guarantees hold under the
declared own-law and do not establish uncertainty coverage for live markets.

| Component | Can be implemented natively with the present inputs? | Guarantee boundary |
|---|---|---|
| Read model/hidden state, verify protected tensors, edit and roll back | Yes | Parameter identity and authorized edit domain |
| Solve a finite DAG under supplied tables and public schedules | Yes | Exact or enclosed supplied-model expectations |
| Admit an action/edit when every reachable advantage has a robust nonnegative lower bound | Yes, once uncertainty inputs exist | Conditional on complete reachable-state coverage and valid bounds |
| Infer unknown true transition/observation law from a checkpoint alone | No | No empirical coverage proof is supplied |
| Transfer these bounds directly to current trading profit | No | Different model, state interface, objective and uncertainty |

The mathematical next steps are specific: justify a reachable feature/transition
region for nonnegative-advantage preservation; decide whether to expand B49 or the
continuation representation; and quantify what progress is possible within an
explicit norm budget. Each change needs a new candidate protocol and independent
quality data. This diagnostic creates no new training or adoption claim.

## Reproduction

`diagnose.py CANDIDATES CONFIRMATION OUTPUT` consumes the private complete bundle
from the preceding research. `verify_certificate.py CANDIDATES CONFIRMATION
OUTPUT` independently verifies the saved witness. The private inputs and witness
are retained separately; this directory contains source, protocol, aggregates
and content hashes only.

The diagnostic used 5.662244 CPU seconds for 384 exact policy/optimal DP passes,
collision checks and witness finding. Its five LP rounds evaluate linear
constraint products over retained H49; they do not regenerate hidden states or
train a model. Independent certificate verification used 2.010415 CPU seconds.
There are no new hidden/encoder forwards or neural backward passes.
