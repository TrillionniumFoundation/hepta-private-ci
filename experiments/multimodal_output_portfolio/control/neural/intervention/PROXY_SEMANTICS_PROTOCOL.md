# Proxy utility and semantic calibration diagnostic v1

This is a post-hoc diagnostic of already-observed intervention data. It changes no generator, controller, gate, utility coefficient, or data split. It is not a new independent experiment or a deployment claim.

## Frozen comparison
Construct all 64 clean factor templates from the published synthetic equations. The no-input baseline is fixed before this diagnostic is evaluated: uniform over the 60 training-support factors excluding a=b=3; text uses the four categorical marginals (floor 1e-12 then normalize), continuous modalities use the template mean. This minimizes separate expected CE/MSE among constant outputs, apart from the stated finite text floor. It does not minimize the nonlinear utility and has no access to evaluation labels. Compare every frozen model, reading context, path and split, with no best-seed filtering. Report quality, individual factor accuracy, joint correctness/agreement, and loss-gradient shares. No significance claims from correlated paths.

## Independent surrogate and semantic checks
Use q_m=exp(-loss_m), U=.55 mean(q)+.45 prod(q). Verify stored utilities. For every row verify min(q)>=max(0,(U-.4125)/.5875) in numerical tolerance; this is a surrogate bound, not a probability of correctness.

The 64 text codewords have four tokens and minimum Hamming distance two. Under the exact full-codebook likelihood decoder, loss_text < 2 log(2)/(4 log(8))=1/6 suffices for correct factor ID. For each continuous template, squared distance to the nearest other template divided by (4 * dimensionality * loss normalization) gives a sufficient loss threshold for nearest-template correctness. Derivation belongs in the accompanying note. These conditions are specific to the known finite template family. Check implications on retained loss and factor arrays with a conservative 1e-6 diagnostic margin, and separately exercise positive synthetic witnesses. Floating-point diagnostic margins are not outward-rounded certificates.

## Scope and costs
Input result and table SHA256 are bound. Baseline formulas and source hash are retained. Outputs are descriptive quality comparisons; no free-baseline compute, wall-clock speed, learned-belief, general multimodal semantics or human-preference calibration claim. All 21 paths use labels only for retrospective evaluation. No actor may use these truth-dependent thresholds at inference. Source frozen before this run; diagnostic itself was motivated by observed zero joint semantic metrics.
