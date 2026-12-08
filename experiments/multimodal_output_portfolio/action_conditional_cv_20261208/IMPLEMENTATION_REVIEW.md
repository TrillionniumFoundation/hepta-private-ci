# Action-conditional control variate: implementation and evidence boundary

This is a new, prospective paired study following the completed media-CV study. Its 16 training endpoints and fresh evaluation populations have **not been executed**. The source implements an auxiliary action-value control variate for the same delivered service entropic moment plus 0.05 complete anchor objective. It does not replace the delivered observer with a proxy or claim a task-performance improvement.

## Objective and update order

For an actual stochastic decision, the original actor likelihood-ratio coefficient is `F_used = F_raw - b`, where `F_raw` is the canonical text-RB risk plus 0.05 pre-emission anchor and `b` is the completed-prior risk-only historical mean. The independent critic predicts a residual `q(features, b)`, so its raw prediction is `b + q` and the action control variate is `c = q.detach()`.

The loss adds `lambda * (delta - delta.detach())`, with `delta = sum_legal(p * c) - c[A] * logp[A]`. The subtraction occurs before the scalar is added to the reference loss. Its numerical contribution is exactly zero; its derivative removes a sampled action residual and adds the exact finite legal-action conditional sum. Legal entries are selected before multiplication, avoiding zero times negative infinity. Probabilities and the generator-to-state-to-actor path remain live; only the independent critic values are detached. Episodes sum all their actual decision-node corrections, then the batch averages its five episodes.

Both formal arms use the existing media CV with coefficient one. Their only registered model-gradient difference is action coefficient zero versus one. At coefficient zero, or when all legal residual predictions are zero, the implementation returns the original loss graph itself. This preserves unused-parameter `None` semantics at every historical baseline, including a nonzero baseline. A zero head represents zero residual, rather than a raw value of zero.

Each complete batch performs these operations in order:

1. Freeze the completed-prior history and an immutable critic snapshot.
2. Execute all five registered requests using independent owned streams, then read back actual media, traces and fee ledgers.
3. Replay the same trajectories with live model features and the frozen critic; keep complete reference loss and canonical actor labels.
4. Compute actor and generator gradients from one common scalar graph, preserve `None`, clip each registered group to five and perform one model Adam step.
5. Fit the separate critic once to the now completed, detached TRAIN node features and `F_raw - old_b` labels. Its update is available only to the next batch. A batch with no stochastic nodes performs zero critic optimizer steps.
6. Commit completed history and save the complete model/critic/double-Adam checkpoint and ordered update prefix.

The critic has 12,121 inputs, seven outputs and 84,854 parameters. It uses `tanh(input)/sqrt(12121)`, explicit zero initialization without random draws, and its own Adam optimizer. Old model critics remain frozen. There are no hooks or monkeypatches. The critic never changes the policy's forward action probabilities directly.

Model and critic Adam calls each have durable started/returned journal entries, separate from committed joint updates. A partial failure is retained and cannot masquerade as a complete endpoint. Checkpoints omit transient `.grad` values at complete step boundaries. Both owners clear gradients before their next update; qualification explicitly checks strict restoration and the cleared states. There is no automatic retry or partial-run resume command.

## New numerical and execution owner

All 111 inherited d78 members remain byte exact. The log-complement kernel is copied exactly from source `2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a`, kernel SHA `2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6`. New core, state, model, execution, runtime and replay owners explicitly bind that kernel and their new source profile. The original graph-free inference and ordinary-law helpers remain unchanged.

The source does not silently reuse the former Colab numerical qualification. Before entering the new 64-request neural qualification, the selected runtime must execute the unchanged external 2b2be numerical qualifier: all 89 kernel API attempts, 57 successful forwards, 32 specified rejections, 114 autograd calls and 684 returned gradient arrays. The fixed trace, high-precision reference, protocol, ordered case identities and all sixteen ordinary tensor/gradient byte parities are checked. Its actual result SHA is a required CLI input.

The actual eighteen-field environment must exactly match that numerical receipt. The 64-request qualification retains the original numeric result bytes and binding. Every later command also checks that its explicit numeric result SHA equals the one frozen in the neural qualification. Different cloud images need their own full numerical qualification; environment checks are not weakened to accommodate a provider. Full raw numerical retention is an additional dispatcher gate, not a claim made by the scalar receipt validator.

Four original initial packets are imported as exact model tensors, including their original heads. They are then owned by the new execution snapshot. Each formal arm starts with identical model weights and a fresh zero auxiliary critic. Historical execution qualifications are not inherited. Eight old trained media-CV packets are used only for structural qualification; their old-runtime task scores are not the primary control arm.

## Registered scientific population

| Population | Definition | Actual multimodal requests |
| --- | --- | ---: |
| Numerical gate | Fixed external kernel qualification | 0 |
| Neural qualification | 12 historical endpoints × 2 contexts, plus 4 initial endpoints × 2 updates × 5 requests | 64 |
| Formal TRAIN | 4 ancestors × 2 replicates × 2 newly trained arms × 32 updates × 5 requests | 2,560 |
| Fresh SELECTION | 20 models × 49 fixed candidates × 8 sources × 2 draws | 15,680 |
| Fresh TEST | 20 models × 16 sources × 4 draws × 5 budgets × 4 policies | 25,600 |
| Formal total | TRAIN + SELECTION + TEST | 43,840 |

The 64-request qualification also runs eleven component checks, records 256 actual media files, performs eight actual model updates, and demands four strict checkpoint roundtrips. Twenty-four finite-action probes retain five complete named-gradient forms, including actual `None`, parameter flags, shapes, features and logits. Their fixed nonzero probe critic is diagnostic only. The two negative controls keep full scale and resolution coverage; no seed or model is altered to force a detectable difference. Correct identities retain the declared absolute/relative tolerance. These probes concern the finite policy law; they do not establish a whole-codec gradient theorem.

The raw finite-action parameter-gradient upper bound is 938,948,160 bytes, before metadata and checkpoints. Qualification checks at least three times that bound plus 512 MiB of free space, allowing original files and an archive to coexist. Final actual bytes, raw-member counts and independent archive verification must be reported. Reference-versus-capture complete media-loss gradients are compared bytewise and their tensor hashes retained; those additional complete-loss vectors are not saved as raw tensors.

TRAIN sources and owned streams match between the two new arms. The SELECTION and TEST namespaces are new and distinct from all earlier DEV/TEST data. Selection evaluates all 49 candidates, then freezes one affordable service-moment optimum for every model and budget with fixed-index tie breaking. No TEST result selects a checkpoint, critic, coefficient or schedule.

The primary contrasts are eight matched new action-one minus action-zero dynamic-policy service CEs, and each new model's dynamic policy versus its own selected fixed policy and STOP. Greedy comparisons are descriptive. The 2,000 shared bootstrap resamples cluster the sixteen TEST sources. They do not measure general training-seed uncertainty, provide multiplicity correction or certify global optimality.

## Checks completed before scientific admission

The 23 new Python modules passed actual ROG Ruff F, Ruff format, Ruff F and repository `just fmt`; AST comparisons verified formatting preserved semantics. The five files that implement the explicit per-runtime numerical gate were then formatted and checked again, with all other 130 source members unchanged. Original pre-format and pre-gate drafts are retained in provenance.

Five pure statistical/population contract tests were executed locally with no Torch import and no model requests. A separate pure numeric-receipt gate check accepted the real historical result only under its same declared environment and rejected missing/reordered/altered cases, bad counts, failed rejection checks, missing byte-parity fields and mismatched environments. A synthetic changed-environment fixture tests only the generic interface; it is not evidence that any new runtime has qualified.

The complete eleven-component, 64-request neural qualification, the 16 new endpoints and all fresh SELECTION/TEST requests remain pending. Historical numerical success and source review do not substitute for those executions.

## Delivery and remaining operational gate

Scientific dispatch belongs to the runtime owner, with one canonical attempt per declared scope and complete failure retention. The original twelve packet files total 168,683,064 bytes; their verified compressed transport is about 94.9 MB. Normal private input staging is being prepared. No hundreds-of-code-jobs transfer, public exposure of private inputs, or change to the fixed twelve-model population is part of this protocol.

The previous owned Colab runtime was released through the normal collect lifecycle. A supported reusable owned-runtime capability is available, but this document does not promise that a particular prior VM or its files remain present. The scientific source, input bytes, runtime qualification and model-qualified receipt must all be ready before admitting the new study.
