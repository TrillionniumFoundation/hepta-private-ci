# Encoder-dependent initial values with the original information contract for orders

Exploratory follow-up to the first Lombard transfer trial. The large error
of the old training mean and instability of input persistence in some
modalities motivate changing the initial state. Leave the other 26 sentence
lists and nine former confirmation speakers untouched. Do not train on
Lombard, adapt any statistics there, or import any new recordings to cloud.
Use the same anonymous numerical archive as LATE and train on its 7,680
GRID training records only.

## Two information sets

The input encoder sees the time-zero 0.4 s physical summary x (brightness,
log RMS, absolute change) and the four-character prompt. The writer may
carry a continuous anchor indexed by x. The network allocating inventory,
the purchaser and the recursive evaluator still see the original coarse
tree plus any observation bought at time 2. The anchor is never fed back
to them. Thus the evaluator sees the risk of unobserved variation in
delivery, with the previously frozen observation clock. This is a restricted
policy class. It does not solve a control problem with x publicly revealed
or transfer the result to another filtration. Compare programs with the
same wire available. The old programs ignore the wire. Additional reading
and execution costs are not priced into the inherited tariffs. Report
the before-cost effect and corresponding constant sure fee margin.

## Architecture

Let m and s denote training mean and standard deviation of the future
physical measurements, and r the mean of the training-time input. Define

    y0 = clip(m + s*tanh(a) + beta*(x-r), 0, 1).

Train the intercept a jointly with the coarsely conditioned risk policy,
four delivery heads and the full late correction. Keep the text prior from
the grammar. In the learned version set beta=2*tanh(b) with least squares
initialization clipped to [-1.99,1.99]. In the equivariant version hold
beta=1 exactly. The latter respects a common additive measurement shift
before clipping. The hypothesis may fail if instruments have different
shifts at the two dates. Center *all* physical proposals on y0 with the
same learned offsets as LATE, then deliver y0 plus the cumulative allocated
differences. Limit the remaining head inventory to one each as before.
The cumulative physical forecast is a convex combination of feasible
proposals and the initial value. No forecast at a prefix may change on
replacing the suffix. Keep any latent access strictly before time zero.

Train 24 fits from the original three seeds crossed with leak or paired
first passage, learned or equivariant initialization, constant or recursive
risk. Retain full 46-coordinate late readout in both versions. Keep the
same initial draws for shared parameters, six announced prices, balanced
lottery training, one coarse recurrent pass and 192 full AdamW steps.
Budget the same model storage even for the fixed slope. Optimize the
actual nested objective before integer settlement and check it again
after settlement. Fit post-training purchase rules on TRAIN with the
corresponding preference only.

## Comparisons

Reprice at the common recursive preference. Include same-model exchange
disablement at the same quantity and cost, frozen access versus ignoring
the residual wire, static purchases, never or always purchase, a pure
time-zero arithmetic predictor and the earlier full late architecture.
Report both matched trained anchors and the 2 by 2 training contrasts.
Estimate calendar cost separately. Use old GRID train/development and
their supplements and the now disclosed first Lombard split. No claim of
independent replication, lossless improvement or adoption. No post-hoc
subgroups for decisions.

One new HeptaRuntime T4 request for this different training program,
at most 540 s and 15 GiB device memory. Collect results and parameters
privately. No network code or recordings. Record any unconfirmed request,
never duplicate it. A separate CPU run on compressed histories must be
identified as such and checked against a small full batch.
