# Can the exact recursive update retain the old teacher and react to the new?

This is a test of a two-output agent decision readout, inspired by the
soft editing objective in [RLSEdit](https://arxiv.org/abs/2601.15686). No LLM
weights, factual edits or transformer internals. Use only previously exposed
public simulations. No promotion, learning from future events, or payment.
Use the same frozen binary 64 features plus intercept and the normalized
order of the visible telecom transfer experiment. The readout issues only
tool versus reply decisions. Ties count as errors. Every baseline sees the
same projection, target, and exposed cohorts.

Start at the exact prior Q24 joint weights from original 7,725 rows,
including GPT and Claude, airline and retail. The 55 original held-out
o4-mini tasks test retention. For each of the first 76 telecom task IDs,
observe only the original successful GPT/Claude demonstrations in the
assistant view, never user-side calls. Use the final 38 task IDs for
out-of-prefix evaluation of GPT, Claude and o4 including failures and
all trials. Freeze those partitions. Measure after 0,4,16,38,76 entire
tasks and score each task once before consuming any of its actions.
No reward or outcome target in learning. This studies pure imitation.

The primary objective is squared loss plus 4 times squared distance to
the prior, plus 1/16 times squared prediction changes on every original
source input. Compare coefficients 0,1 and source held fixed. Include
a hard preserve-all-source-predictions comparator, using the numerical
null space of the old Gram with an explicit rank check, and the same
ridge in that subspace. Also compare a fresh zero-centered fit without
anchors. For the primary perform a task-wise inverse recursion with
Woodbury, and a one-action inverse recursion. Check every task endpoint
against a fresh solve from cumulative moments and exact Q24 readout.
Recompute the 76th endpoint after removing the original first nonempty
task, after excluding eight nonempty tasks, and after excluding all 76.
Use the inverse downdate, and a direct rebuild on the retained set. Report
conditioning, inverse mismatch, coefficient errors, Q24 mismatches and
decision errors. Rebuild on failure, do not discard any mismatched prefix.

Count old and new task-weighted pooled and per-domain hit rates and binary
Brier of the clipped tool coordinate, without presenting it as a calibrated
probability. Give paired task-level 95% bootstrap intervals (4,000, seed
24122673) at the last checkpoint. Require strict Brier benefit against
source in each target domain-by-teacher comparison, no observed hit decrease,
and upper endpoint <=0.005 Brier increase with hit loss <=0.005 per old
domain. Treat these as diagnostic intervals. Compare the speeds of action
recursion, task recursion, cumulative direct solves and cumulative CG with
a shared normal residual stopping criterion and equal quantization. Include
first setup and initial prior, with the input matrices available. Warm up
each and take five shuffled runs. Report total state and withdrawal cost.
Do not infer a speedup over deep BP from a linear quadratic control.
