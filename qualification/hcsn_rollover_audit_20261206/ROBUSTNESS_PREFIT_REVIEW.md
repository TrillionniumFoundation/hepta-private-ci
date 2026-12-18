# Robustness follow-up: independent prefit review

Decision: **proceed with the fixed 54-candidate fit and separately sealed fresh evaluation**.

Reviewed on 2026-12-06 America/New_York (2026-12-07 UTC). This review preceded
the follow-up fitting and fresh evaluation. The previous attribution failure
remains part of the evidence and is not overwritten.

| File | Reviewed final SHA256 |
|---|---|
| ROBUSTNESS_PROTOCOL.md | 31c551dd4beafe69f404712b52c2b0f2e0dfb07589b3deb24b657fdb508098af |
| robust_head.py | 4892704fae45a0bdbc85119ebd9142d7c40dc64d59c10d5017a950ff49a7ba94 |
| clock_adapter.py | cb4f6d6dd20f44cb70d34e7c5969855a06643f1b7694cd3a1d238c146673a670 |
| run_robustness.py | 7cb4b45b7f1fe68b8ff44a7726e35ad9f707fb56e0aab09287fed2430cb17126 |

## Reviewed properties

- Every arm loads the same original frozen hidden arrays for each of the six
  retained initializations; no favorable seed is selected. The exact parent
  candidate archive hash is checked before fitting.
- All arms share 256 independent latent training episodes and 128 validation
  episodes, with six views each. Feature and target ordering agree. The
  1,536 and 768 encoded trajectories are not independent latent samples.
- Normalization derives from the complete training feature matrix only.
  Training and validation features and targets have explicit shape and
  finite-value checks. Stored normalizers, coefficients and predictions
  use FP32.
- The ridge augmentation uses sqrt(1536 * lambda), with an unpenalized
  intercept. Its objective is mean training squared error over the six-view
  mixture, not an analytic minimax objective.
- Selection uses the first strict minimum of the maximum of six actual
  FP32 validation NMSEs. Each denominator is the corresponding validation
  target's zero-output MSE; fresh evaluation does not enter selection.
- All 54 candidates and 432 grid heads remain archived. The new seal covers
  complete hidden arrays, training/validation views, features, grid heads,
  selected normalizers and heads, sources, all four clock tables and runtime
  versions/thread settings. Evaluation checks candidate coverage and creates
  an exclusive marker before generating fresh populations.
- The unseen internal dt=.003125 evaluation is a genuine new clock condition
  relative to this training mixture. Timing, amplitude and distractor
  distributions represented in the training views are seen nuisance
  generalization, not the previous experiment's untouched nuisance tests.
  Joint timing-plus-noise or arbitrary task transfer is not established.
- Costs record every view's feature extraction and validation work, head
  fitting, generation and total phase time. New-versus-old accuracy cannot
  be presented as a matched-data-budget gain.

## Independent qualification and final diff

The reviewer independently ran the label-free clock qualification: all nine
arms produced bitwise-identical canonical input arrays and final features
under the three supported external representations. Every arm rejected
external intervals .01, .003125, 0 and NaN. The separate seven-example
diagnostic preserved timing targets and repeated physical inputs; it did
not use either fresh evaluation seed.

That run preceded the final schema-only edits. The final diff was then
reviewed: target-shape/finite guards, explicit 54-candidate coverage, and
the protocol's episode-reset clarification. None changes valid numerical
trajectories, fitting arithmetic or test population generation. The exact
final file hashes are recorded above. No task-fit result was used for this
review's decision.

## Scope of the clock adapter

The adapter supports uniform external constant intervals that are positive
integer multiples of a fixed internal .00625 step. It repeats each value
onto the same internal grid and explicitly rejects finer or noncommensurate
intervals. This avoids silently dropping a within-cell input change.

Each forward call starts a fresh episode. The verified contract therefore
concerns alternative representations of a complete batch episode, not state
persistence across arbitrary streaming calls. It also does not prove
internal-mesh invariance, exact continuous dynamics, or an analytic reset
solution. The original internal half/quarter failures remain valid results.

No blocking implementation, leakage or comparison defect was found. This
allows the stated finite experiment; it is not a promise of recovery or a
large-model capability claim.
