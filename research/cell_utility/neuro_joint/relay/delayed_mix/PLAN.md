# Bound excess loss when complete feedback is late or missing

Follow up the public [three-expert study](../task_mix/PLAN.md) using
exactly its locked coefficients, splits, eligibility and teacher panels.
These trajectories have been scored. No new labels, fine-tuning or held
out claims. Bind plans, fitted files, proof checks and code before replay.

## Irrevocable decision and accounting

Use a single squared error $(p-y)^2$ per decision and the mean over all
eligible decisions for a complete task. Treat the existing pooled
expert's clipped binary64 prediction q as the reference for each step.
The proposed p is the substitution route over three experts with
initially equal weights, updated only when a complete task's feedback
arrives. Keep forecasting weights fixed during a task.

Set cumulative allowance C to 1/50 in task loss units. A second run
sets C to zero. For current spendable balance B assign b=B/2, rounded
down to a multiple of $2^{-2148}$. For each decision clip p to

$$
[0,1]\ \cap\
[1-\sqrt{(1-q)^2+b},\,\sqrt{q^2+b}].
$$

Every delivered s must lie inside this interval. Verify the largest
excess for either binary label using exact integer arithmetic on
the actual binary64 values, including subnormals. Use a square root
rounded toward the safe side. Require exact equality with q if b=0.
Prove necessity of this interval and impossibility of a different
zero-cost prediction under arbitrary labels.

Reserve b while producing the task, release b minus U when it ends.
U is the task mean of per-step worst-case excesses. On a matching
complete receipt only, refund U minus actual excess once and update
the expert mixture. Missing tasks retain their reservation. Check
at every transition that remaining balance + unsettled U + settled
excess equals C, except while predicting when the active reserve is
also counted. Include gains rather than clipping signed differences.
Prove that all prefix sums of actual excess are at most C regardless
of feedback delivery. Test duplicate receipts, malformed and incomplete
labels, unknown task keys, out-of-order returns and key reuse. Require
no mutation on rejection. The trusted evaluator supplies actual labels.
Do not infer account ownership or payment eligibility.

## Conditions and comparisons

For both task orders already used, all six panels and all three seeds,
run these fixed return schedules. Number tasks by arrival from zero.

- Immediate after the task.
- Delayed by 3 additional tasks for even indices and 0 for odd indices,
  with earlier tasks settled first when several are due together.
- Same reordering with every fourth task's receipt withheld (index
  divisible by 4).
- All feedback withheld.

At the end drain due receipts for nonmissing tasks. Never use future
feedback to revise earlier decisions. Validate all arithmetic against
oracle labels only in the evaluator after the complete path, retaining
prefix checks. Separately time routing, label processing and accounting.
Report per-panel loss and hit rate, maximum cumulative excess over the
reference on every prefix and every seed, number of delayed, missing
and inverted receipts, clipping, end balances and peak open tasks.
Compare the plain unguarded proposal and an unguarded substitution
route with prior pooled mass $\exp(-2C)$ and remaining mass split
equally. Derive why the latter gives the same excess bound under
immediate feedback. Check it empirically under each schedule, without
claiming a general delayed guarantee. Verify the immediate plain route
against the previous study.

Test exact ledger conservation, exact equality to the reference for
zero allowance, no prefix overspend for positive allowance, and whether
the guarded route actually improves Brier over the reference in all
panels. Disclose all failures, costs and the restriction to the same
observed trajectories. No online execution or network test.
