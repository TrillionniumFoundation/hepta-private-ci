# Real STOP decoder-affine parameter VJP audit v1

This protocol is fixed before computing the new parameter derivatives. It uses
already opened control-v2 evidence only; it performs no training, policy
selection or performance comparison. All declared cells are retained.

## Fixed inputs and scope

- Seed 11, both hepta and ordinary frozen original generators.
- Existing latest-arm root evidence for test (N=1024, seed920505, ood=False)
  and ood (N=1024, seed920606, ood=True); take the first32 rows in original order.
- The initial latent is all_open__root_features[:, :12]. The latest residual
  arm has the original generator's initial state; no residual refinement is run.
- Original checkpoint generator heads.m.0 are fixed 12-to24 affine+tanh;
  only heads.m.2 weight/bias are differentiated: (32+32+36+108)*(24+1)=5200.
- Independently regenerate all1024 target rows using the frozen base dataset
  factor sampler and target equations; cast targets to float32 as the source
  does, then use float64 throughout the derivative audit.
- Bind source SHA9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804,
  original manifest520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d,
  v2 result457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365,
  v2 manifest e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c,
  and narrow checkpoint reader
  b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5.
  Verify every used checkpoint/evidence byte count and SHA against its manifest.

## Objective and derivative

Reconstruct text logits, tanh audio and sigmoid image/video. Use the original
normalized text CE and modality MSE, q_m=exp(-loss_m), and
U=.55*mean_m(q_m)+.45*product_m(q_m). Compare reconstructed STOP losses and U
with both none__* and path0 evidence under an absolute float32/64 allowance3e-6.

For eta0,4,8 use J_eta=CE_eta of the32 U values under uniform empirical mass.
This is an empirical cross-request objective for a derivative check, not the
conditional hidden-target CE of the recursive experiment. Initial MAC/fee is
constant and would only shift J; no action, posterior or probability is learned.

Analytically differentiate through true U, the text softmax, tanh/sigmoid and
the final affine layers. Store all5200 partial derivatives, all U/loss values,
risk weights and modality features. Freeze risk weights when applying this
first-order VJP; do not differentiate a second copy of those coefficients.

## Independent checks

An independent scalar-only float64/math forward reconstructs every head and
loss without calling the analytic gradient routine. It checks each U and J
against the vectorized implementation to2e-12.

Use ten predetermined unit directions: one sin(index+1) direction in each of
eight head weight/bias blocks, then dense sin(index+1) and cos(index+1) across
all5200 parameters. For every cell and direction evaluate centered differences
at h=1e-4 and1e-5; retain all240 derivatives. Absolute allowance is5e-9 plus
1e-6 times the magnitude of the analytic directional derivative. Never pick
the best step or direction. Also verify the text common-logit-shift null
direction, finite gradients, positive risk weights summing to1, mean-utility
eta0 gradient, and eta ordering of the same empirical objective.

Save complete JSON, all four compressed array artifacts, source/protocol/input
hashes, execution time and a manifest on ROG. Use one CPU core and<=180 seconds;
no Torch/GPU/new cloud training is required for this local algebra audit.

## Limits

The saved latent is held fixed. This verifies the real final-head parameter
chain only, not encoder/core/refiner derivatives or full H2 training. The
float64 calculation is a smooth real-valued interpretation of saved float32
weights and features, not differentiation through IEEE rounding. The two
architectures and test/ood results are all reported, without superiority,
generalization, calibration, optimality or deployable-cost claims. All source
evidence predates this audit; the exposed splits cannot become sealed holdout.

