# Training-trajectory amplitude control for a financial risk port

Frozen after the three-arm credit / American put / off study and before this experiment was run. Use the same historical UCI Spoken Arabic Digit test split and report its historical status. The measured mean final risk RMS differed by about 3.77× for put versus credit. This study separates that amplitude difference from ordering across the four log-margin atoms. It prescribes no holdout-based tuning.

## Calibration using only the training split

For each seed 71, 137, 263 separately, initialize the two-layer six-unit, four-atom original finite-volume credit-loss encoder with FP32 parameters, dt=.25. Refit its 48 mini-batches of 24 with the original fixed sampler, optimizer, labels and cross-entropy. This auxiliary fit also supplies the current credit baseline. At its sealed training endpoint, replay the same 1,152 training exposures with their multiplicities from the standard reset state. For every timestep, layer and unit retain the active mass vector m (including mass loss) and contemporaneous principal interpolation weight u∈[0,1]. Use u recovered from the actual transmitted boundary. No test input enters this stage.

Within each layer, pool time, units and training examples. With responsibilities a₀=1−u, a₁=u, compute Mₑ=Σ aₑ m mᵀ / Σ aₑ. For every current principal fraction v in [0,1], define M(v)=(1−v)M₀+vM₁. This convex mixture of empirically weighted second moments is an explicitly specified reference distribution; these two soft endpoint populations are not literal observations conditioned on a single exact principal. Store the matrices, responsibility sums, empirical active mass summary and checkpoint. Every alternative pays for or explicitly reports the common auxiliary training and training-only capture.

## Four prespecified models

Let C(v) and P(v) be the original interpolated four-vectors of monetary debt loss and true American put quotes. For Q=P, or Qⱼ=P_{π(j)} with fixed zero-based π=(2,0,3,1), choose

    gain_Q(v) = sqrt[(C(v)ᵀ M(v) C(v))/(Q(v)ᵀ M(v) Q(v))].

At each physical step use the native population's emitted mᵀQ(v) times this gain, in both its next feedback and final head readout. Scale the initial state risk with the gain at v=.5. The off arm in the preceding study already supplies the no-risk comparison. The four new scores are the refitted credit endpoint, unscaled true put, matched put and matched spatially permuted put. Every trainable target starts at the identical random weights and performs the same 48 Adam updates on an identical index list; the common auxiliary fit/capture precedes the three alternatives. The matched port is a derived neural feature in monetary units; it is not itself the fair price of the original American claim. The permuted feature is an artificial negative control. No trainable gain has been added.

The identity equates the second moment of the total population payment under M(v) for every v, not just endpoint table norms or individual atoms. Actual trained trajectories and their held RMS can shift. Report regularity and denominators, FP64 numerical checks on 101 equally spaced v, and realized train/test end-of-sequence RMS. Distinguish the reference-distribution guarantee from the observed post-training values. Numerical evaluation uses FP64 for the scale and the original FP32 transport/quote readout.

## Scoring

Use the unchanged official data file hashes, interpolation and normalizers, fixed seed order, one CPU thread and 2,200 original speaker-disjoint test rows per endpoint. The official dataset has no row-level speaker identifiers and the research line has seen this test set. Seal all endpoints before held scoring. Primary shape-control question: matched put improves held top-1 over matched permutation in every seed and has NLL no higher in each. Stronger claim: it also improves both metrics versus credit in every seed subject to the same strict accuracy and weak NLL inequalities. Give all numerical and paired outcomes even if either claim fails. Secondary comparisons against raw put and the known flattened MFCC result are descriptive. Preserve hashes, all held logits, weights, covariance matrices and matching checks; charge preprocessing, auxiliary training/capture, per-arm fit, complete held scores and whole-process wall time. No follow-up tuning on these outcomes.
