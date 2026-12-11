# Query-local decoder follow-up to Circuit B/C

## Reason for this separate study

The preceding local-input, sink-only experiment did not establish that the
leave-one-edge-out selected graph beats equal-query random search. Conditional
errors also suggested that the single affine sink head mixes the A/B selection
problem with weak stored signals. This follow-up freezes four graph templates
and changes the decoder family in a declared factorial comparison. It does not
repair, relabel, or retune the preceding results. The first experiment's local
artifacts were lost when the execution environment was rebuilt after both runs
completed. The original NPZ/source seals are unavailable for independent replay;
observed numerical summaries are not a substitute for them. No result from this
follow-up is an exact replay of that earlier run.

## Fixed data, sources and computation

Reuse the exact 120 upstream files at commit
951e6f06b6b5a0595a3714df7767426f8e71c546, verified by Git blob and SHA-256.
Hidden input/bias/recurrent parameters are the original random initializer once
rounded to FP32; verify this bitwise. No hidden update, BP, graph search, new
message feature, teacher call, or GPU is used.

Seeds 65201/65203/65209, eight Cells, 28 state scalars each, three features each,
40 synchronous steps. Cell 0 alone receives A and its pulse mask, Cell 1 alone
receives B and its pulse mask, Cell 7 alone receives Q. All other input weights
are zero. Final features are only Cell 7's final three messages. Preserve all
self feedback. Graphs are no_cross (0 cross edges), dense (56), fixed two-way
ring (16), and dense with all outgoing B edges cut (49). Do not modify these
graphs based on outcomes. All graph conditions execute the original FP32
backend with the same dense multiplication shapes.

Training 128 and validation 64 original episodes per seed. Original test arrays
are not decoded. Branch counts are recorded, not balanced by resampling.

## Decoder families and explicit extra information

Q is already supplied locally to the sink during steps 30--39. The query-aware
decoders explicitly consume the one scalar Q already present in the sink's
current local input at step 39, with exact contract Q in {-1,+1}. No additional
temporal memory is required for Q in this task.
They never receive A, B, a remote state, a global readout or a new evaluation
label. This changes the decoder interface relative to the original affine head,
and is not a free improvement at identical parameter count.

Let z be the three sink features standardized using that graph's training mean
and standard deviation. Mean/std are computed FP64, then stored FP32, with scale
floor 1e-6. Feature design and deployed predictions are FP32.

- affine4: [z0,z1,z2,1], four parameters. The three slopes are penalized.
- query5: [z0,z1,z2,Q,1], five parameters. The three slopes are penalized; both
  constant and Q coefficients are unpenalized.
- gated8: [z0,z1,z2,Q*z0,Q*z1,Q*z2,Q,1], eight parameters. The six signal slopes
  are penalized; the two query-dependent intercept coefficients are not.
- gated8_centered: two disjoint four-column affine heads, only the Q-selected
  block active in a row. Each branch has its own train-only mean/std and three
  penalized slopes plus one unpenalized intercept. Eight weights, twelve
  normalizer scalars instead of the shared six.

All use a SINGLE global objective mean SSE + lambda * sum of indicated squared
slopes, solved with FP64 augmented SVD at relative cutoff FP64 machine epsilon.
For all four families use exactly the same eight lambdas:
0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, .01, 1. Choose the minimum overall validation
MSE; ties use the first grid entry. There are eight solves per decoder, not an
independent pair of branch lambda searches. The augmented penalty is n*lambda
with n=128 for every family, including the two-block model. Penalty norms depend
on feature coordinates; centered and uncentered gated heads are not asserted to
have identical regularized objectives.

In exact arithmetic affine4 is nested in query5, then gated8. Centered and
uncentered gated8 have the same real affine-per-query function family when
scales are nonzero, but different preprocessing, regularization geometry and
finite-precision behavior. A difference cannot automatically be attributed
only to numerical conditioning. The unregularized training projection inequality
does not guarantee smaller FP32 validation or fresh error.

Store all grid weights before/after FP32 cast, singular values, ranks, selected
indices, normalizers and feature arrays. Also report a clearly labeled FP64
readout diagnostic using the same frozen FP32 design and precast FP64 weights;
it is not another selected deployed model.

## Information checks and proof boundary

Before fitting, on eight fixed validation episodes, negating B must leave sink
features bitwise unchanged for cut_b and no_cross; negating A must also leave
no_cross unchanged. Q is unchanged in these interventions. Adding Q to the
readout leaves the missing-B population MSE lower bound 1/6 and missing-A/B
bound 1/3 unchanged, because the proof already gives Q to the missing-information
oracle. OOD amplitude 1.5 scales the bounds to 3/8 and 3/4. These are population
expectations, not finite-sample pass/fail thresholds.

Mass-error <=1e-4, minimum state >=-1e-7, finite FP32 states/features/predictions.
No cross-episode state, normalization on fresh data, or parameter updates during
evaluation. Graph feature extraction is cached across the four decoder families.

## Independent new evaluation

Seal code, this protocol, independent design review, upstream identities and
all candidates BEFORE a separate process creates new data. ID seeds are
131601,131603,131609; OOD seeds are 141601,141603,141609, in template order.
Use 1024 episodes per split. OOD scales A/B values and targets by 1.5; Q and
timings unchanged. These seeds differ from prior studies. Score every
graph/decoder/seed/distribution, overall and conditional on Q, plus paired
squared-error differences. Intervals are descriptive within-template normal
approximations, not cross-training-seed or broad-population confidence claims.
No graph or decoder can be repaired after fresh access under this protocol.

## Cost and environment

One numerical thread, checked by environment plus Linux process thread count
after initializing both numerical libraries; no GPU or paid API. Internal
deadline 150 seconds, CPU limit 180 seconds, outer wall limit 180 seconds per
fit or evaluation. The execution host/runtime is recorded per run; no cross-host
bitwise identity or speedup is asserted. Source fetch is a separate recorded
6.13 MB operation.
All attempts, exits and errors are retained. This is an independent decoder
test, not a foundation-model, self-organization, online-user or PoUW claim.

