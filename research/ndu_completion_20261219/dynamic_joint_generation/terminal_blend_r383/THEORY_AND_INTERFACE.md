# Terminal output combination: source-backed delta

SOURCE_ONLY; zero AST/import/model/backward/risk/H/isqrt/provider execution. D8/D9 remain existing foundations. The increment is the original quadratic MSE, a real terminal output consumer, and explicit generation/cache/mixture costs.

The original terminal is G=-1/4-(1/2)MSE_image-(1/4)MSE_speech, with fixed task weights and no MSE clipping. image_models.HCSNImage.decode ends in sigmoid; speech_models.HCSNSpeech.decode ends in tanh. ContextStream.decode itself checks only finite64 and shape, so the new port additionally checks every admitted asset and emitted output in [0,1] or [-1,1]. training_data.load checks target ranges [0,1] and [-1,1), with fixed speech length 1..4096. The loader copies source into target: this is reconstruction, not a proof about unavailable targets in general generation. Source/target cannot be registered as skip assets.

CompositePrefixTable.prepare performs two advances/decodes for EACH modality. This is counterfactual preparation, not a live episode's free cache. LiveCompositeEpisode retains only current outputs. Its exposed tensors can be changed externally; the new cache must clone, bind identity/version/content, and reject mutation. stop reads targets only for research evaluation, never as a selector input.

The minimum physical control freezes a generation prefix and stopping time, then combines TWO actually successful decoder outputs of ONE modality:
z(t)=(1-t)z1+t z2, 0<=t<=1.
The other output is unchanged. No cross-modality addition, no scoring-weight change, no hidden/gate/reset feedback. Seal/commit prevents further original-state evolution.

With the original total budget of two advances, nontrivial decoder-only assets require two real advances of the same modality. A second modality with two decoder assets would require four advances and is outside the original budget. Baseline0 is not a decoder asset. The unchanged other output may remain the original baseline, but is not registered as a blend asset.

All concavity conclusions are conditional on a fixed asset bank/law/coordinate alignment/cost and stop schedule. Choosing the bank or changing generation according to t is an additional outer control problem.

## Exact quadratic payoff and common box

For the selected modality, lambda=1/2 (image) or 1/4 (speech), Delta=z2-z1, r=z1-y, and mean over the original valid coordinates:
G(t)=G(0)+B t-A t^2, A=lambda mean(Delta^2)>=0, B=-2lambda mean(r Delta).
Thus G''=-2A<=0. A uses outputs; B ordinarily uses the evaluation target. A training teacher may calculate B, while a deployment actor must not receive targets, quality tables or the teacher optimum.

For a same-modality simplex mixture:
||sum u_k z_k-y||^2=sum u_k||z_k-y||^2-(1/2)sum_kl u_k u_l||z_k-z_l||^2.
Mixing actual outputs differs from mixing saved scores. An interior optimum can exist, but neither superiority to the best asset nor a model gain is guaranteed. Identical assets must be reported as degenerate.

Real convex outputs retain the original domains. Therefore MSE_image<=1, MSE_speech<=4 and G in [-7/4,-1/4], span 3/2, BEFORE extra fees. Frozen event costs c in [cmin,cmax] give Y in [-7/4-cmax,-1/4-cmin], D=3/2+cmax-cmin. Require beta D<=1; constant costs do not enlarge span. A common deterministic convex continuous C(t) can be subtracted after F by cash equivariance, once only. Event-dependent t-costs require per-event concavity and a full new box. Counting only nonzero weights can make cost discontinuous; the new kernel executes and charges both products, addition and clamp at every t, including endpoints.

## NDU Hessian and smoothness

For fixed P, beta>=0 and delta>0, F(Y)=E Y-beta delta(sqrt(1+Var(Y)/delta)-1) is globally concave in Y and monotone on the complete common box beta D<=1. Pointwise concavity of Y, followed by monotonicity and concavity of F, proves F composed with Y is concave. No affine-surrogate truncation is needed.

Let psi=sqrt(1+v/delta), g=grad Y, c=Cov(Y,g), d=1-beta(Y-mu)/psi. Then
grad F=E[d g],
Hess F=E[d Hess Y]-(beta/psi)[Cov(g)-cc^T/(delta+v)].
Cauchy-Schwarz gives (a^Tc)^2<=v Var(a^Tg), so the bracket is PSD. On the complete box d>=0 and E d=1. If ||HessY||<=L_Y and ||g||<=G_bound uniformly, ||HessF||<=L_Y+beta G_bound^2; an external common C adds L_C. No additional (1+beta D) factor is needed on L_Y. General laws require the usual dominated differentiation premise.

For the minimum scalar fixed-fee blend, image |G'|,|G''|<=1; speech |G'|,|G''|<=2. Hence L_F<=1+beta or 2+4beta. These are fixed-bank control bounds, not global NN-parameter smoothness.

A common increasing H with H'>=m on the complete RHS inverse domain preserves maximizers. A concave RHS FW gap Gamma gives Q gap<=Gamma/m. In t in [0,1], a derivative interval [l,h] gives Gamma_upper=max(0,-t*l,(1-t)*h). The fixed objective, law, fees, clock and feasible domain must all match this interval.

## Source consumer and cost ledger

The opt-in successor observes initial baselines only as NONASSETS. After each successful live tick and matching actual advance/decode receipts, it clones selected decoder outputs. Assets retain generation, prefix, tick/event receipts and private tensor identity/version/content. There is no source/target asset argument and no PrefixTable.prepare call.

Live current outputs are checked against captured identities. Preparation validates both clones, seals the episode, clones the unchanged output, and executes two separate products, one add and one clamp at every weight, including endpoints. Assets/current outputs are rechecked, the whole output pair is prepared, then committed without changing hidden state. Further original gate/tick/outputs calls require ACTIVE and are refused after sealing.

blend_terminal does not score targets or feed target quality into the mixture. Its Fence.check(content=True) can nevertheless hash registered frozen data, including target tensors, for integrity. The port module itself has no target argument or target-value read. stop is a one-time research evaluator, with two modality terminal-scoring calls and retained started/completed prefixes; these counts exclude integrity hashing. It scores the committed pair and subtracts the declared port fee. This machine scalar is not a strict interval. The owner must save private_tensors_to_retain() in finally, including decoder clones, unchanged-output clone, arithmetic intermediates and failed prefixes. Hard kill/OOM collection remains the outer owner's duty.

All clone/arithmetic tariffs are declared positive rational utility prices, not measured hardware cost. The final prepaid_setup_fee mirrors the ENTIRE base+selector+replanning extra_setup_fee. Its invoice identity must bind the shared owner ledger. This port does not re-charge the setup invoice. Matching fields alone does not prove invoice application. The prior draft called this selector_prepaid_fee; the final name removes that ambiguity.

Let b be clone price/byte, and M,A,C be multiply/add/clamp prices/element. Fixed-bank fee:
image: 45312 b + 784(2M+A+C);
speech: 71808 b + 4096(2M+A+C).
This includes two decoder clones and one unchanged other-output clone. Unsupported banks still owe completed copy work. Validation, hashing, allocation, serialization and other host work remain explicitly unpriced.

Original fixed-path completed dense MACs: both initial encoders250368; two image advance/decode133120, total383488; two speech advance/decode557056, total807424. Learned gate calls add the original1944 MAC each. Fixed masks do not erase selector work. Full counterfactual preparation is940544 MAC and is not selected-live work.

The port fee is subtracted at terminal evaluation. Earlier mask-generation fees and the original one-atom setup backup retain their original placement; do not charge twice or move them across H. Existing fixed_policy_value has no blend consumer yet: old value tables, strict bands, teacher policies and comparisons require a new complete terminal/cost backup. The port adds no H call or tick.

## Floating-point bridge

The theorem uses exact real lifts of frozen binary64 assets. Deployment chooses t=n/65536 for integer0<=n<=65536; both weights are exactly representable and sum to one. This is a finite subset, not equality with the real interval.

Conditionally on CPU binary64 round-to-nearest, separate eager multiply/multiply/add, no overflow and the bounded inputs, the product/add absolute error is less than epsilon_o=2^-51, including a conservative subnormal allowance. Fixed clamp to the modality interval is projection onto a set containing the ideal output and cannot enlarge this error. It always executes and is charged.

Conservatively image MSE error<=2epsilon_o+epsilon_o² and speech<=4epsilon_o+epsilon_o². Original preferences give the two-modality quality bound2epsilon_o+(3/4)epsilon_o²; this is conservative for the minimum one-modality blend. It concerns exact evaluation of returned output words and excludes machine MSE reduction, rational-fee conversion/subtraction, H approximation and selector/model errors.

Source inspection does not establish the IEEE/kernel premise. The module retains LIVE_NUMERIC_BRIDGE_PENDING. Saved-word exact comparison can establish the actual candidate's output error without claiming a uniform hardware theorem. Strict scoring should lift complete output/target words and rational fees, rather than treat a floating residual as an interval.

On the complete net-payoff monotone box, |F_machine-F_real|<=epsilon_quality and |Q_machine-Q_real|<=epsilon_quality/m. An exact-model FW gap Gamma bounds regret to the best rounded deployment control by Gamma/m+2epsilon_quality/m, before other evaluation errors. The ideal continuous optimum against one rounded candidate needs one point error; identify the comparator.

If an ideal proposal is rounded to the nearest control grid without recomputing its gap, |Delta t|<=2^-17 and |G'|<=2 give at most2^-16 RHS or2^-16/m Q error. If Gamma already certifies the deployed grid point against the whole real interval, this term is already covered and must not be added again.

The before-fee quality box is proven. Net-payoff span and H inverse admission require all tariff amounts, placement and source profiles. No new F/H evaluation occurs here. Statewise teacher optimization does not prove unseen-input actor performance.

## Qualification obligations, not completed tests

The next normal owner must bind these exact sources, tariffs and real decoder provenance. Required checks include mutation/range failures; missing or mixed-generation assets; endpoints/interior weight; identical and nontrivial banks; fixed kernel counts and fees; output immutability; seal/commit rejection of further gate/tick; one-time target evaluation and failure prefixes; target-free actor inputs; complete private tensors and stream receipts.

No synthetic record is claimed as actual decoder work. No heldout selection, original-joint replay, model execution or provider request is part of this delivery.
