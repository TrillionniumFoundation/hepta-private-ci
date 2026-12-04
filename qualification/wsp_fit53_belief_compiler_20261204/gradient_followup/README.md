# Actual fit53: information-matched gradient training equals the LP edit's native quality

**Provenance correction:** the input already contains the historical 147-word Q
edit; it is not the untouched trained endpoint. See
[the exact reconstruction audit](../provenance_erratum/README.md). The frozen
gradient plan, candidate, native comparison and raw receipts are unchanged.

The fixed projected-gradient comparator reproduced every one of the LP edit's
792 target actions and the same native policy-value interval. It trained only
the same 49 allowed Belief-head words, starting from the frozen derived `d64fe724...` research checkpoint.
Its serialized F64 endpoint satisfies every exact acceptance constraint and
both parameter budgets. The identical rounded internal squared-hinge objective
is exactly zero, so its objective suboptimality is rigorously zero for this
finite convex problem. There is no remaining under-convergence explanation for
the equality of model quality in this comparison.

The single observed gradient fit took 0.350431 seconds; the accepted LP solve
took 0.074984 seconds. Both are small CPU computations. This example does not
demonstrate that gradient fitting wastes substantial compute. The LP produces
a sparser edit and a smaller L1 displacement. The gradient endpoint has a
smaller largest-coordinate displacement. Those are different secondary
properties, rather than different native policy quality.

This follow-up adds evidence to the original qualification without changing its
plans, original failure, safety successor, candidate or control receipts. The
original README's statement that a matched gradient baseline was missing is a
historical snapshot; this follow-up closes that particular gap.

## Prospective plan and exact common task

Before the first observed gradient update, `PLAN.md`, `gradient_train.py`, the
input package and self-contained provider source were frozen in `SEAL.json`.
The plan SHA is
`78bfb1e1bfc8aa383f9feb6fb2e43a1eb9c3ca57cfa90d5c23b6a69da1dedb83`;
the original seal SHA is
`95899b32c659fdefc76ec5d7bc4feeb832a53ab93dfa17df2eed96b51d2c8cf7`.
Both methods see the same previously disclosed 792 native hidden vectors,
fixed terminal-permutation action targets and 1018 action inequalities. This
is neither a new holdout nor a full-network cross-entropy benchmark.

The 49 coordinates are the 48 weights in the last output row plus its bias.
All 4275 other network words, the encoder, three continuation heads and
non-network JSON values are protected. Both methods use displacement budgets
L-infinity at most 16 and L1 at most 128, including the bias. The original
acceptance margin is delta = 2^-20. Both construct proposals with internal
2*delta margin and verify final serialized words against the original delta.

The gradient problem is

    min over C: f(d) = ||max(A d - b, 0)||_2^2 / (2*1018),
    C = {d: ||d||_infinity <= 16, ||d||_1 <= 128}.

`A` and `b` are the identical represented F64 action rows used by the safety
LP. The LP's extra absolute-value variables do not enter gradient training.
An exact rational check establishes ||A||_F^2/1018 <= 8. One fixed FISTA run
uses step 1/8, original-head initialization d=0, no restarts or line search,
and numerical Euclidean projection onto the same box/L1 intersection. It checks
the current iterate every 1000 steps and stops at the first checkpoint with
maximum internal residual at most delta/4. There is no best-iterate selection,
LP warm start, alternative algorithm, hyperparameter search or native feedback
inside fitting. The caps were one million iterations and 300 cooperative
training seconds. The run stopped after 11000 iterations.

The reference is the standard accelerated-proximal recurrence of Beck and
Teboulle, SIAM Journal on Imaging Sciences 2(1), 183-202 (2009),
[DOI 10.1137/080716542](https://doi.org/10.1137/080716542). No ideal
exact-projection rate is claimed for the floating-point trajectory; the
endpoint certificate is computed on reloaded words using rational arithmetic.

## Arithmetic checks and convergence

The fixed origin finite-difference control checked all 49 gradient coordinates;
the maximum discrepancy was 3.7574e-12 against the preregistered 4.7784e-7
bound. Three projection controls passed. The final verifier requires exactly
1018 right-hand sides, preventing a truncated zip from silently reducing the
verified domain. OpenBLAS reported one thread; the environment was Python
3.12.16, NumPy 2.3.5 and Linux x86-64. Peak RSS recorded by the process was
33444 KiB.

At iteration 10000, the floating objective was 2.32165e-12 but maximum residual
was still 6.36993e-5, above the fixed stopping threshold. The run continued.
At iteration 11000, the current iterate had zero floating residual. Serialized
F64 words were then reloaded: all 1018 internal residuals and the exact
squared-hinge objective were zero. The separate original-delta acceptance
check also had zero violations. Because f is nonnegative and this bounded
endpoint attains zero, it is a global optimum of this specified convex loss.
This does not imply minimum L1, minimum L0, a globally optimal neural policy,
or optimality on unobserved states.

For transparency, evaluating the already fixed LP head under these exact same
rounded A/b words gives six tiny internal violations and objective
1.9661631360669417e-34. The earlier LP diagnostic counted five violations under
the unrounded rational solver right-hand sides; downward F64 RHS conversion
explains the difference. Its original-delta constraints remain exactly
satisfied. Nothing was refit, relaxed or replaced to obtain this comparison.

## Native quality and edit comparison

| Property | Accepted direct LP edit | Fixed gradient endpoint |
| --- | ---: | ---: |
| Allowed edited words | 49 | 49 |
| Actually changed F64 words | 12 | 49 |
| Protected network words | 4275 | 4275 |
| L1 displacement | 4.0697250816335755 | 6.1994199529805565 |
| L-infinity displacement | 1.0096545247576265 | 0.4716880812241655 |
| Original-delta exact action violations | 0 | 0 |
| Native target actions matched | 792 / 792 | 792 / 792 |
| Actions changed from frozen derived checkpoint | 90 | 90 |
| Stop/continuation actions changed | 0 | 0 |
| Native negative/unresolved states | 0 / 0 | 0 / 0 |
| IID root gross gain | exactly 0 | exactly 0 |
| OOD root gross gain | [0.047371050094125774, 0.0473710500992648] | identical endpoint words |
| Uniform two-world mean gross gain | [0.023685525047062884, 0.023685525049632405] | identical endpoint words |

The qualified native reader receives full checkpoints and public schedules,
not externally supplied hidden vectors or graphs. It regenerated both complete
state graphs, compared all state identities and branch words, and evaluated
both full policies. The gradient candidate matched the LP/structural target
action on all 442 IID and 350 OOD states. All four protected Stop/Q score words
remained byte-identical on every state. The 2 IID and 88 OOD terminal action
changes are exactly the same as for the LP endpoint.

The original full Runtime CI executable, SHA
`7bf3ea2506fd580ffd8849f3dfe26ce931578a9a2bb264977584aec5ee95c238`,
then performed one immutable artifact/quality/inverse roundtrip. Its complete
792-state guard accepted the gradient endpoint, checked the candidate payload
and reproduced the full 419464-byte original source in a separate restore
artifact. The original source was never modified. The owned isolated Runtime
exited on EOF and was reaped. This is not a live model-pointer rollback or a
new crash-compensation experiment. The original no-op and negated controls
remain retained, with no repeated control evaluations in this follow-up.

All 28 recorded native comparison checks passed. The historical field
`retained_inputs_and_runtime_bytes_unchanged` rechecks the prior source packet
and Runtime. `POSTRUN_SOURCE_CHECK.json` separately re-reads this follow-up's
candidate, driver, plan and result after execution; all four match their pins.
The sealed driver was not rewritten after the independent review raised that
scope distinction.

## Recorded cost, including construction and validation

| Recorded phase | Seconds |
| --- | ---: |
| LP failed primary construction/solve/exact checks, retained history | 0.430804 |
| LP accepted successor construction/solve/exact checks | 0.555562 |
| Accepted LP solve alone, included in preceding row | 0.074984 |
| Gradient input extraction/binding from the common constraints | 0.369699 |
| Gradient numeric process, including controls and exact endpoint checks | 0.696955 |
| Gradient arithmetic/control preparation, included in preceding row | 0.196715 |
| Gradient fit, included in numeric process | 0.350431 |
| Gradient serialization/exact check, included in numeric process | 0.133421 |
| Independent gradient/LP endpoint recheck and candidate construction | 0.375503 |
| Gradient native reader/owner procedure, including checks | 0.264175 |
| Gradient reader alone, included in native procedure | 0.046291 |
| Gradient owner client roundtrip, included in native procedure | 0.062734 |

The process loader total was 0.823623 seconds, which includes the 0.696955-second
numeric process and must not be added to it. The former LP qualification's
0.750651 seconds included three readers, two nonempty owner roundtrips and an
empty-edit refusal; this follow-up ran one reader and one owner, so those totals
are not a like-for-like latency comparison. The shared threshold probe,
16.540749-second cold reader build, original CI binary and existing native
feature audits were reused. Source preparation, proof/review work, provider
failures and transfer latency are outside the optimizer stopwatches. These are
individual recorded runs, not repeated hardware performance benchmarks.

## Provider failure and observable execution identity

The official Colab route reported an existing allocation_unknown blocker. It
was not bypassed. The current deployed Kaggle adapter's source confirmed that
lowercase `--accelerator cpu` disables GPU/TPU. One authorized private script
submission used Internet disabled and a 600-second provider ceiling. It
returned HTTP 499 with remote_effect_unknown. Its same-request status remains
UNKNOWN/MAY_HAVE_BEEN_SENT, without a kernel, version or session identity.
The official same-request resume returned HTTP 403 for kernels.get.

The request was not resubmitted, replaced with another key or cancelled using
an unproven session. Its unknown ledger remains unresolved. Following the
originally authorized fallback, a separately sealed execution-route amendment
ran the identical numeric source and input on the current cloud executor CPU.
That is the only observable comparator, not proof that no remote computation
ever occurred. No unavailable Kaggle result can replace this endpoint based
on quality. The experiment must not be described as a successful Kaggle or
Colab computation. `PROVIDER_ROUTE.json` records the bounded observation chain.

## Scope that remains open

These are two already disclosed worlds with a frozen stored-T/C endpoint law.
Research edit cost is zero for the comparison; independent operational cost
and environmental law authentication are absent. The IID root has zero gross
gain, so any positive edit fee prevents an all-root net noninferiority claim.
The reported values are not financial returns.

The B49 task changes terminal direction only. It leaves the same continuation
deficiencies present for both endpoints, including the large OOD gap between
the selected terminal value and the normalized finite-graph oracle. Closing
that gap requires a separately specified continuation experiment; repeating
this already converged Belief fit would not address it. No unseen-world,
First-Passage/Reset, complete NDU or production-adoption claim follows.

## Verification and retained private material

Run `python verify_followup.py` to check the published aggregate package.
With the retained private task directory and prior B49 evidence available, use
`--private-task PATH --lp-private-evidence PATH` to independently verify input
and endpoint words, all exact constraints, native row/action equivalence,
cohort-quality byte identity and restoration receipts. This verifier performs
no optimizer step, neural forward, cloud submission or Runtime operation.

`PRIVATE_EVIDENCE_PINS.json` binds the 348084-byte numeric input, embedded
provider script, 392-byte final head, full checkpoint and original native
request/response archive. Actual weight arrays and state rows are not copied
into this review directory. `SEAL.json` intentionally also names these omitted
private inputs. Their omission does not replace their recorded hash bindings
with synthetic data.
