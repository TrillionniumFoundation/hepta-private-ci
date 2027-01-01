# Coupled reflected network: derivative qualification and fixed BP pilot

Date: 2026-12-21. Result: the frozen whole-network and local derivative qualification passed, and the fixed 24-update BP pilot completed. Independent saved-data auditing found no inconsistency in 4,680 distinct composite comparisons. All 3,984 saved SGD coordinate updates are exactly reconstructable, and every saved evaluation logit is reproduced by its saved feature vector and the corresponding readout parameters.

This is a research result for the new reflected profile with eight cells and 166 learned parameters. It uses a numeric warm start from an already trained absorbing-profile model. The 1,495-example development set was already exposed. The development result improved by three correct predictions in this single fixed run; this is not evidence of superiority over a baseline, another architecture, or from-scratch training.

## What was executed

[EXECUTION_PROTOCOL.json](EXECUTION_PROTOCOL.json) fixes the actual cases and training endpoint. [PROTOCOL.json](PROTOCOL.json) contains the earlier implementation contract and recommendations; unexecuted recommendations are not counted as results.

The coupled model uses the separately qualified reflected fields and probability law, same-old-frame lower-to-upper boundary coupling, a learned controller, and a mean/final-boundary readout. The native reverse pass propagates one retained trajectory backward to all 166 parameters and all time-indexed inputs. This execution used ordinary reverse BP and full-parameter SGD. It is not an execution of the zero-body-gradient editing proposals or HIA.

The execution environment was the current workspace CPU. Four phases ran in the predeclared order: compile qualification, qualify, compile pilot, pilot. All exited zero. The scalar/law prerequisite archive was verified and reused without rerunning that prior qualification.

The successful result archive has 76 files, size 1,541,073 bytes, SHA-256 94472892e6683380c82bc417c800b60b46fc2dcfd6655386feb2acaa89803dcd. The frozen input archive has SHA-256 1b97df141b846f83a1f632e0fe9a3223bb5cd2b00c5578470fcd686b7c4f851e. The source snapshot records commit 4556b5f248d6c192203ce439cd6d0a684ed311db. Full per-file and binary identities are retained in [SAVED_RESULTS_AUDIT.json](SAVED_RESULTS_AUDIT.json).

## Whole-network and local qualification

The principal case uses original fit sample 17, label 2, at T=80. Its initial CE was 0.6482203149605947. All 166 parameter coordinates were checked at two central-difference step sizes, and all 400 input coordinates at one step size. A separate T=16 case placed all initial boundaries at the declared B3 knot and used a general logit cotangent, including a dense parameter/input direction. Two forward-only saturation cases used raw biases and initial-boundary parameters at -80 and +80.

| Comparison group | Saved rows | Maximum recomputed scaled error |
| --- | ---: | ---: |
| Full 166-parameter CE gradient, two step sizes | 332 | 2.8963681886e-9 |
| All 400 input coordinates | 400 | 5.4180339180e-9 |
| Eight initial-boundary parameters at B3 knot, two steps | 16 | 2.6967782858e-10 |
| Dense mixed parameter/input direction, two steps | 2 | 2.0690302341e-10 |
| Standalone reflected-law directions | 6 | 4.5837087701e-10 |
| Local Call/Risk phase directions | 128 | 1.3474232967e-10 |

All 750 whole-network and 134 local comparisons satisfied the predeclared 5e-6 limit. Whole-network error is abs(a-fd)/(1+abs(a)+abs(fd)); local error uses abs(a-fd)/(1+max(abs(a),abs(fd))). The audit respected these different definitions.

The qualification retained 566 CE-gradient coordinates: 166 parameters plus 400 inputs. Every corresponding analytic CSV value matches that gradient file. The 90 readout-gradient coordinates were also independently reconstructed from the separately saved pilot sample-17 features, logits, label and softmax CE derivative. Final-time input gradients are exactly zero, consistent with the old-frame cross-layer timing; a nonzero derivative at every input coordinate is not required.

The native qualification reported bitwise equality of retained/omitted primal features and logits, successful saturation legality, and the local mass/positivity checks. The local cases included nonzero refractory release and top-bin mass near 0.4. They recorded 13 law evaluations, one law pullback, 256 phase observations, and 16 phase pullbacks.

The audit did not rerun the finite differences. The saved rows contain the analytic value and central-difference estimate, but not each perturbed run's logits or scalar objective. Their error arithmetic, coverage, agreement with retained gradients and gates were independently checked. The retained/omitted and saturation states are native summaries rather than independently saved pairs of full trajectories. These limitations are explicit in [SAVED_RESULTS_AUDIT.md](SAVED_RESULTS_AUDIT.md).

## Fixed training protocol and update integrity

The initializer contains exactly 166 little-endian binary64 values, SHA-256 a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9. They match both the pinned historical inspection and the parameter tail of the original trained raw checkpoint. Numeric transfer defines an initializer for the new reflected semantics; it does not preserve the original checkpoint's model interpretation or predictions.

The pilot used 24 mean-minibatch SGD updates, batch size 32, learning rate 0.01, with no clipping, adaptive learning rate, early stopping or checkpoint selection. Sample j at update u was (37*(32*u+j)+17)%1000. This visits 768 distinct examples within the first 1,000 original fit examples. The 256-example fit evaluation panel is a subset of those training examples, not a holdout. Development was evaluated exactly once before and once after the fixed endpoint. The official test set was not read.

For every update, the saved next parameter vector is bitwise identical to previous minus 0.01 times the saved mean gradient. All 24 parameter snapshots, all 3,984 gradient entries, norm calculations, sample-index endpoints, reverse-step counters and elapsed training clocks reconcile. The final file is exactly update 23. All 76 body parameters and all 90 readout parameters changed. The total parameter displacement norm was 0.026126629204830446; the parameter norm changed from 35.775141703539006 to 35.777238194032236.

The first batch's CE and all 90 mean readout-gradient coordinates were independently recomputed from the first 32 saved initial-fit rows. Later batches' per-sample logits were not retained, so their mean losses and full gradients remain native reported values; exact SGD reconstruction verifies how those values were applied, without claiming that every gradient was independently regenerated.

## Observed task metrics

The table uses CE recalculated from every saved logit row with stable log-sum-exp. The original summary means differ by less than 1e-15 because of accumulation order. Readout reconstruction from saved features and the appropriate initial/final head has zero error for all 3,502 evaluation rows.

| Evaluation | Initial CE | Final CE | Initial correct | Final correct | Accuracy change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fit panel, 256 training examples | 0.8309671709835367 | 0.8280917655270139 | 195/256 | 194/256 | -0.390625 percentage points |
| Exposed development, all 1,495 | 0.8831609065662779 | 0.8798503950820756 | 1135/1495 | 1138/1495 | +0.2006688963 percentage points |

Development CE decreased by 0.00331051148420225. Its predictions changed on 26 examples: 11 changed from wrong to correct, eight from correct to wrong, and seven remained wrong with a different predicted class. This reconciles the net gain of three. The fit panel had two changed predictions: one correct-to-wrong and one wrong-to-wrong. CE improvement therefore did not imply an accuracy increase on both panels.

The maximum recorded training mass error was 3.219646771412954e-15, and the maximum recorded evaluation mass error was 3.3306690738754696e-15. These are native path summaries, not independently reconstructed full trajectories. The source qualification and parent reflected-law evidence support the finite-grid mechanics, but this single training run gives no distribution over seeds and no matched SNN/Transformer or alternative-law baseline.

## Work and time accounting

| Stage | Omitted forwards | Retained forwards | Network VJP calls | Reverse time steps |
| --- | ---: | ---: | ---: | ---: |
| Whole-network qualification | 1,503 | 2 | 2 | 96 |
| Training pilot | 0 | 768 | 768 | 61,440 |
| Four pilot evaluations | 3,502 | 0 | 0 | 0 |
| Total network work | 5,005 | 770 | 770 | 61,536 |

Local law/phase checks are separately counted above; they are not full-network forwards. The 3,502 evaluation rows consist of two 256-example fit evaluations and two 1,495-example development evaluations. The original reflected-law qualification and its earlier failed compile remain inherited evidence and were not executed again.

| Disjoint process phase | Wall seconds | CPU seconds |
| --- | ---: | ---: |
| Compile qualification | 11.803681250 | 15.725742 |
| Whole/local qualification | 12.614224768 | 8.158423 |
| Compile pilot | 9.698534005 | 12.699583 |
| Pilot, including all evaluations | 15.642069469 | 13.878453 |
| Sum | 49.758509492 | 50.462201 |

The full executor window through archive creation was 56.313383415 seconds. Archive creation took 1.713327064 seconds within that window. Two formatting operations outside it took 5.883285541 seconds. The native training interval was 3.428742760 seconds, including loading batches, retained forward/reverse work, updates, checkpoint writes and trace writes. That training interval is nested within the 15.642069469-second pilot phase and is not added to it again. Native qualification and pilot subclocks are likewise nested. Preparation/transport are not fully measured, and training the inherited initializer has no newly measured cost here.

These are measured costs for this small warm-start run. They are not time-to-quality comparisons, total from-scratch training costs, or evidence that weight editing can replace BP.

## Qualification scope

This result closes an executable finite-grid coupling/VJP/pilot path for the new reflected profile under the frozen cases. [TRAINABILITY.md](TRAINABILITY.md) distinguishes the exact analytic fields from the native finite Taylor branch and explains the limited derivative interpretation. No physical parameter is learned in this run, and finite-grid first-order qualification does not prove a continuum-gradient limit or long-horizon stability.

The stationary verification in [STATIONARY_VERIFICATION.md](STATIONARY_VERIFICATION.md) is a separate continuous single-cell theorem. It does not make this moving-boundary learned network an optimal stationary controller. Broader task quality, multiple seeds, matched baselines, multimodal scaling and quality-matched speed claims remain unsupported by this pilot.
