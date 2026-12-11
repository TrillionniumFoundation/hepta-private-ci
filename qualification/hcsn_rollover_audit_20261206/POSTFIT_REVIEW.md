# Independent postfit review: attribution and clock qualification

Reviewed 2026-12-06 America/New_York (2026-12-07 UTC).
The 54 candidates were published before fresh evaluation at commit
cdf084b10243e3fc1bd791d73a49b2cbfcc4f2c4.

## Finding

The financial HCSN representation retains a real, narrow advantage on the
original delayed-query generator and its amplitude variant. The full
factorial and local quadratic controls substantially improve the evidence.
However, the same frozen heads fail strongly under changed timing, input
noise and internal clock refinement. These failures survive independent
checks of the stored data, targets, normalization, heads and predictions;
they are not explained by a swapped target or a broken timing mask.

No claim of robust continuous-time encoder learning, general BP replacement,
or superiority to a trained Transformer follows from this experiment.

## Evidence identity and independent checks

- Candidate seal SHA256:
  55b0ae0bae26f242a84c8759f8e7e92151e3ca221189bba827e3b6db83736ac3.
- EVALUATION.json SHA256:
  e75270e36bac828ba316861f24070f923e01d7c210f627c4a9e26538a6099152.
- Independent verifier source SHA256:
  b74264cb5caf572e8bb89debce5e641a78a863b8629e2be501befedec4478be3.
- Verification receipt SHA256:
  f1da3152cd153dcc609031fea0f8ea8df0bf4db4375a2a154606f24c151159f1.
- Population-semantics checker SHA256:
  1b6f41d2587b61d46313a6ac92f5b4e84b0bba964821ac6498f4de4585953337.
- Population-semantics receipt SHA256:
  9830bedf03e0d4171c6b2feb9fcbcb442fd41882e974da7c344f7d63326766c7.

All sealed source and evidence hashes matched. The independent verifier
checked all 54 candidate records, all 432 archived ridge candidates, the
training-only FP32 normalization, coefficient casting and actual FP32
validation-based selection. It recomputed all 648 evaluation MSE rows and
108 clock comparisons from raw predictions. Replaying all ID heads from
archived ID features was bitwise exact (maximum difference 0).

This artifact verifier does not independently replay the hidden encoder.
The separately recorded prefit qualification checked complete short
evolutions against dense linear solves, sharing rates and feedback.
The artifact review and dense-solver review establish different, limited
facts; neither is described as a separately derived full-model proof.

## Actual scores

Mean MSE across six retained initializations and two common populations,
512 episodes per population. These are 648 evaluation rows, not 648
independent experimental replicates.

| Arm | ID | Amplitude | Timing | Noise | Internal half step | Internal quarter step |
|---|---:|---:|---:|---:|---:|---:|
| HCSN | 0.0000213435 | 0.000229734 | 1352.583 | 1.85499 | 279.808 | 641.006 |
| Financial force / polynomial map | 0.0000955282 | 0.000625619 | 994.955 | 13.7674 | 760.155 | 1762.488 |
| x force / financial map | 0.000429122 | 0.00161453 | 4.62526 | 0.0991704 | 10526.796 | 23975.118 |
| x force / polynomial map | 0.000715258 | 0.00208692 | 7.41042 | 0.0306183 | 954.029 | 2160.165 |
| Affine force / financial map | 0.000230971 | 0.000818348 | 129.859 | 4.57088 | 7881.159 | 17824.032 |
| Affine force / polynomial map | 0.000366124 | 0.00124463 | 251.304 | 3.23398 | 5187.424 | 11696.060 |
| Quadratic force / financial map | 0.0000374906 | 0.000564599 | 46.1406 | 0.457638 | 18485.794 | 42409.203 |
| Quadratic force / polynomial map | 0.0000728131 | 0.000595818 | 22.8767 | 0.284535 | 13624.564 | 31295.010 |
| Structured tanh | 0.00116497 | 0.0814384 | 431.008 | 70.8395 | 29.0342 | 65.0869 |

The zero-output predictor has MSE 0.3507094213 on every condition except
amplitude, where it has MSE 0.7890961979. Thus all nine timing scores and all
internal-refinement scores exceed this elementary reference. HCSN noise
MSE also exceeds it. Relative ranking among failed models is insufficient
evidence of a usable robust model.

HCSN has the lowest aggregate ID and amplitude MSE. Versus the quadratic
financial-map control, it wins five of six initialization means in both
conditions, not all six. Against the quadratic polynomial-map control it
wins five of six on ID and six of six on amplitude. It wins all six ID and
amplitude initialization means against the other listed controls.

On timing HCSN has the worst aggregate MSE among the nine arms. On noise
it loses to both x-force controls in every initialization. These negative
comparisons must remain visible beside the positive original-task result.

## The changed-timing labels are correct

The second independent script consumes the already saved populations and
creates no random data. On both populations, every message occupies exactly
four contiguous mask samples. Original starts are a=0, b=14..20 and query=30.
The timing condition spans a=0..4, b=12..24 and query=29..35; the query
continues to the final observation. Message values and query identity are
preserved exactly, and the target reconstructed from the marked a/b values
and query sign is bitwise equal to the stored target on all episodes.

Amplitude scales both value channels and the target by 1.5, leaving masks
unchanged. The noise condition leaves masks and latent targets unchanged;
the two realized noise standard deviations are 0.0299141 and 0.0301047,
consistent with the declared 0.03.

The runner repeats ID samples by two/four and divides dt by two/four.
Checking this transformation on the saved ID arrays preserves the same
piecewise-constant physical signal and one-second horizon. Fine input
arrays were reconstructed from saved inputs, not independently archived
during the original encoder execution; this limit is explicit.

## Mechanistic interpretation

The original x-force control was nearly silent. In the sealed training
rollouts the mean expected event count per cell is approximately 0.18730
for financial force, 0.37904 for quadratic force, 0.01490 for affine force,
and 3.14e-7 for x force. The quadratic control matches a local minimum,
location and curvature; it does not match the global event rate. It is a
meaningful stronger control, but not a completely tuned generic family.

All recorded probability paths remain finite, with maximum mass error
4.5299530029296875e-6 and no reported negative state. This does not bound
readout sensitivity. For fixed head w and training scale s,

    delta_prediction = delta_features @ (w / s).

The HCSN effective raw-feature coefficient norm ||w/s||_2 across the six
sealed candidates is 3.606e4 to 1.462e5. This supplies a concrete mechanism
by which small systematic feature differences can affect the output; the
norm is an upper-bound sensitivity, not an equality or a full causal
decomposition of every observed failure.

For HCSN the mean ratio of half-to-quarter output RMS difference to
coarse-to-half difference is 0.538532, ranging from 0.414153 to 0.702058.
The shrinking difference is compatible with an approximately first-order
discretization error while the head is calibrated to a particular coarse
clock. It is not a convergence theorem, and it does not mean that either
finer-clock task score is acceptable.

## What is and is not closed

| Audit item | Current status |
|---|---|
| Missing force/map factorial arm | Implemented and evaluated with exact identity checks. |
| Nearly silent generic baseline confound | Quantified; affine and quadratic controls added. Full tuning-matched family comparison remains open. |
| Untested timing and input-noise robustness | Tested with independently checked labels; current heads fail. Robustness is not closed. |
| Eight-cell selected-head clock transfer | Tested at two finer internal clocks; current heads fail despite finite conserved states. |
| Evidence identity and numerical head replay | Sealed and independently reproduced from archives. |
| Independent full hidden-model derivation | Not established by artifact replay or the shared-rate dense solver. |
| General replacement of hidden BP | Not established; this remains frozen features plus fitted readout. |
| Multimodal/native production integration | Not established by this finite NumPy experiment. |

The fit phase took 4.18340 seconds and full evaluation 141.80490 seconds
after imports on the current CPU. Evaluation encoder time sums to
139.03795 seconds, while head application sums to 0.05225 seconds.
These numbers describe the stated finite workload, include no cloud/GPU
claim, and demonstrate why head-update speed alone is not total learning
or deployment speed.

## Review of the proposed repair, before its new evaluation

Training a new head with independently generated timing/noise and multiple
internal-clock views is a justified next experiment. It changes the
training distribution and data/feature budget and must have a fresh seal
and fresh populations. For 256/128 latent train/validation examples and
six views, report 1536/768 encoded trajectories but only 256/128 distinct
latent targets. All nine arms must share these views and retain all six
initializations.

Previously held-out nuisance distributions included in this training are
now seen nuisance generalization. An unseen internal dt=.003125 is a
separate clock-transfer condition. A maximum normalized validation-MSE
selection rule does not turn an average-MSE ridge solve into an analytic
minimax optimizer; state both objectives accurately.

A fixed internal clock adapter can establish invariance to external
packetization of the same compatible signal. It does not establish
invariance to changing that internal clock and cannot erase the original
half/quarter-step failures. If a canonical interval contains conflicting
external values, the adapter must explicitly define aggregation or reject
the incompatible input; dropping a change silently is not signal
preservation. Report the engineering adapter and internal-mesh transfer as
separate results.
