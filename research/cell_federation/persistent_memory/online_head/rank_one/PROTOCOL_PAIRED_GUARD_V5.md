# Paired-control guard correction V5

This is an explicit prospective semantic correction before any rank-one build,
control or model execution. The V1 registration and V1–V4 benchmark sources
remain preserved in their source-review directories.

Independent review found that the paired request used PreserveLogits at zero
input. The production integer finalizer intentionally gives that goal exactly
zero tolerance, regardless of maximum_constraint_residual_q24. At prefix one,
the registered unconstrained ridge oracle has first-row words plus/minus 4 and
bias words plus/minus 4. Its actual zero-input logits are plus/minus 4Q whereas
the active anchor's logits are zero. Both arms would therefore correctly return
IntegerResidual. The original maximum residual of 64Q did not relax Preserve.

The paired workload now explicitly uses ReplaceLogitsQ24([0,0,0,0]) for that
zero input, with the same existing maximum_constraint_residual_q24 = 64Q.
The maximum raw-logit drift 1024Q, L2 limit 8, positive minimum objective
improvement, integer finalizer, active anchor, lambda, fixtures, pairing,
repetitions, timing boundaries and 32/320 original-evidence roster are unchanged.
Only R09–R12 use this corrected finite bounded-target goal. Production Preserve
semantics and R05's strict Preserve rejection control are unchanged.

The oracle derivation itself is unchanged: with prefix n and alternating target
words of magnitude 12, the exact bias is sum(target)/(n+2). Its absolute value
is at most 4, and nearest integer rounding therefore gives bias magnitude at
most 4. Thus the actual zero-input logits satisfy |logit| <= 4Q < 64Q at every
registered prefix. This is a bounded-zero-target control, not exact output
preservation. Head words remain bounded in magnitude by 8, also within the
existing finite movement budget. Every candidate still has to satisfy the
original exact integer objective and other production guards at runtime.

The independent original-byte checker continues to require the exact bias/head
oracle, exact objective, original prediction returns and equality across both
arms. A hypothetical refusal in V1 is documented by static source reasoning,
not counted as an executed failed trial. Any later observed refusal/failure
remains an actual failed result with no substitute or automatic retry.
