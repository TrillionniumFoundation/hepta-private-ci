# Independent three-seed aggregation plan

This is a reviewer aggregation plan frozen before this reviewer reads any
scientific output of the new exact-source replay tasks. It is not a recovered
copy of the historical prose protocol and creates no new training arm, update,
threshold, seed, numerical tolerance, or holdout.

## Cohort and provenance

The original executable contract registers seeds 65003, 65017, 65029 and the
eight arms listed in the individual validation plan. Track all 24 seed-arm
slots. Each seed requires its own actual source SHA, cloud identity, original
artifact hashes, and separately sealed independent validator. A source built
by changing a literal seed is a newly reconstructed launcher, and must not be
described as recovered original bytes. Shared module and input fixture hashes
must remain identical to the original executable contract.

These seeds reuse the same historical 6744/750 training/validation split and
3498 official-test observations. They are optimizer/random-initialization
replicates on one development benchmark, not three independent datasets or a
new holdout. The earlier no-CUDA failures and any new refusal, numerical failure,
timeout, malformed artifact, or incomplete arm remain in the outcome ledger.

## Completeness and quality

Report separately: cloud execution status, artifact-validation pass, completed
128-update arms, .80 and .85 validation-quality attainment, and the original
strict RK4 23-versus-46 step logit gates. Do not equate these statuses.

For every slot, show checkpoint-128 validation/test integer correct counts,
accuracy and cross entropy if available; otherwise retain the exact reason for
absence. Use the fixed checkpoint, not whichever checkpoint or seed has the
highest observed accuracy. Report all arms, including short-duration, even-only,
and tanh controls. Three-seed aggregates require all three seed records and
display median and range beside individual values. Partial aggregates are
explicitly labelled by their available and expected denominators.

Do not pool repeated test predictions into a fictitious sample of 10494
independent test examples. No population-level or multimodal conclusion,
novel-holdout claim, or confirmatory statistical significance is inferred from
three optimizer seeds on this exposed development cohort.

## Cost and censoring

Keep update-loop wall time, CUDA event time, fit time including evaluation,
whole-arm time including refinement, preflight/bootstrap, and cloud lifecycle
cost in distinct columns. No cost is labelled end-to-end unless its stated
scope actually covers the entire measured workflow.

The .80 and .85 comparisons use only the first observed registered checkpoint
meeting that fixed validation threshold. Preserve the update index and method
clock. An unreached target is right-censored at the original 128-update budget;
its capped time is not a successful time-to-quality and is not substituted into
a speedup ratio. For a pair of methods, display the number of paired qualifying
seeds out of three. Any median baseline/candidate time ratio is computed from
the individually paired qualifying ratios, with the pairs explicitly listed.
Do not call that conditional ratio an all-seed speed advantage if any seed is
missing, failed, or censored. Show absolute times and attained quality as well.

Arm order is fixed in the original source. Shared hardware, software and budget
control some cost differences but do not remove order, warmup or scheduling
effects. Original timestamps are audited for arithmetic and scope; independent
forward replay does not independently remeasure the past GPU timing.

## Permitted interpretation

The study evaluates small recurrent classifiers on a historical development
benchmark under ordinary backpropagation. It can test the specific full-phase,
priced readout and discretized-flow mechanisms at the fixed budget. It does not
demonstrate BP-free training, general foundation-model advantage, event-sparse
hardware savings, biological validity, or long-context/multimodal scaling.

Any comparison of priced conjugate and additive native dynamics must retain
their different equations: the priced conjugate model is not the exact solver
for the additive-price differential equation. The half-step comparison is a
same-weight numerical diagnostic, not a formal continuous-ODE error bound.
