# Shared-clock moving-feature representation probe

This experiment asks whether a moving-boundary state and a margin/Risk readout preserve useful pen-stroke information that the fixed-boundary Call/Risk phase representation lost. It is a fixed-representation diagnostic on the same 128 fit and 256 repeatedly exposed development examples. It cannot establish a new test-set result, biological spiking, multimodal pretraining performance or a replacement for representation learning.

The exact execution contract is in PROTOCOL.json. Real input trajectories and fitting require its sealed status, an explicitly supplied matching protocol SHA and the published commit identity. The immutable candidate snapshot and synthetic qualification record what was checked before those real operations. Root controls publication and authorization; this directory introduces no scheduler or automatic scientific retry.

## One trajectory, four new heads

The frozen moving network has two layers of three cells. Each cell stores (x, v, actual boundary). Its body contains 78 fixed affine coefficients: 36 in the input layer and 42 in the upper layer. There are 18 evolving state coordinates. Both drive and boundary-target logit depend on the layer input. All upper-layer messages are physical margin/Risk coordinates taken from the **macro-step-start lower state**. Call/Risk readout arms do not change that internal coupling.

| New arm | Selected top observations | Features | Learned head parameters |
| --- | --- | ---: | ---: |
| moving_mr_last6 | Step 9 margin/Risk | 6 | 70 |
| moving_cr_last6 | Step 9 Call/Risk | 6 | 70 |
| moving_mr_history48 | Steps 2 through 9 margin/Risk | 48 | 490 |
| moving_cr_history48 | Steps 2 through 9 Call/Risk | 48 | 490 |

All four heads use the same body and full state trajectory. They receive their own fit-only population mean and standard deviation with floor 1e-4, plus an intercept. Their prior is zero, including the intercept. The unchanged CE/Newton solver minimizes sum cross-entropy plus one half of the squared head norm, with lambda 1 and the original fixed line-search and stationarity settings. No body weight is fitted or edited.

The initializer is completely specified in the protocol: PCG64(seed), layer-ordered U, V, bias noise and offset noise; affine matrices use 0.2/sqrt(message width), both additive noise scales are 0.05. Biases are centered at drive 0.8674255121664852 after subtracting the reference message contribution. Boundary offsets use the exact logit corresponding to reference boundary -0.5 in the constructor's boundary box. The initial state of every cell is (-0.2, -0.2, -0.5). Head initialization consumes no random numbers.

## The ninth step is a real pipeline flush

Under the shared old-state clock, top-layer step 8 cannot see external observation 8. Observation 8 first changes the bottom layer. A genuine ninth macrostep with external input exactly zero lets that new bottom state influence the top. Repeating the eighth observation would change the experiment, so no input is repeated.

The runner integrates nine macrosteps at dt=0.8, each with four RK4 substeps. The selected eight-time readout uses top steps 2 through 9, with time followed by cell followed by channel. The final readout uses step 9. Full saved arrays also include the initial state and the otherwise unselected first top output. The integration time is 7.2 model units; it has no established biological or original pen-time calibration. The flush adds computation and latency and is included in every reported forward phase.

The synthetic check seeds a top step-8 margin loss and obtains an exactly zero cotangent for input 8. It then seeds top step 9, checks a nonzero input-8 path, and verifies that derivative by central difference. The actual step-8 forward outputs also remain bitwise equal under the input-8 perturbation. This checks the clock semantics at the assembly boundary; it does not infer task quality.

## Previously evaluated baselines remain fixed

The reservoir6, reservoir48 and raw-input40 baselines come from all five already completed history-probe artifacts. BASELINE_IDENTITIES.json binds each ZIP, its four members and 27 selected numeric arrays. The loader checks the six current input/label/row-ID arrays, fit normalization, zero prior, lambda-1 solver contract, head, logits and metrics. It retains the old per-seed protocol, source and environment identity.

No baseline optimizer or reservoir trajectory is rerun. Their heads have 70, 490 and 410 parameters. The reservoir has 30 fixed input-matrix coefficients and six state coordinates; raw40 has no recurrent body. Even a matched feature width therefore does not match body parameters, states, integration work or delay.

Seed 11's old baseline timing came from Colab v2; the remaining four came from ROG v3. Reusing those endpoints does not create a contemporaneous same-host speed comparison. New baseline validation time is an archive and finite-dimensional consistency cost, not a newly measured training time.

## Endpoint order, diagnostics and retained failures

The runner first extracts fit trajectories, freezes all four standardizers and fits the four heads in protocol order. Only after all four returned endpoints are fixed does it extract new development trajectories or calculate development logits. Returned nonstationary endpoints remain visible. An exception stops the seed and preserves completed sample prefixes, partial optimizer traces and the latest accepted trial head, including the case where a deadline fires before the next saved Newton state. A failed seed is not replaced.

Every arm receives the same predeclared diagnostics: exact constant columns from ptp==0, column ranges, stable translated-centered within-cell channel correlations, and standardized-design singular values/rank/condition. Physical margin/Risk Jacobians with respect to x and actual boundary are saved at every state and summarized with determinants and singular values. Stop-region and upper-extension occupancy are reported. These measurements do not select an arm or alter its features.

The 48-dimensional design contains the corresponding final six columns and the same intercept. For an exact regularized fit, its optimum objective cannot be larger than the final-six optimum. Retained finite-iteration endpoints need their actual gradient gap allowance in that check. This nesting gives no development-performance guarantee.

Known development outcomes from the original probability pilot, probability history probe, fixed-boundary phase pilot, phase diagnostics and all-five fixed-body head refit informed this candidate. Their exposure is explicit. The head-refit improved fit CE and all-five development correct counts versus joint Adam, but its mean development CE worsened and it did not give a robust improvement over the original frozen phase body. The present candidate retains all seeds and four representations without selecting the best result.

## Files and execution

- assembly.py constructs the frozen network, initializes its fixed coefficients, adds the flush, extracts all states and the four readouts, and implements diagnostics and trace encoding.
- saved_baselines.py performs bounded archive checks and reuses the pinned old endpoints.
- run_seed.py enforces the sealed protocol, fixed source closure, environment, budget and endpoint ordering.
- qualify_candidate.py runs only synthetic assembly, causality and finite-dimensional derivative checks. It performs no optimizer iterations or real-data trajectories.
- BASELINE_IDENTITIES.json preserves the precise old-baseline and per-array provenance.
- PROTOCOL_CANDIDATE.json and CANDIDATE_MANIFEST.json preserve the pre-execution contract and source identities.

The per-seed command, after root has sealed and published the protocol, is:

    python -B tools/hcsn/fixed_upper_moving_feature_probe_20261222/run_seed.py \
      --seed SEED \
      --data tools/hcsn/fixed_upper_pilot_20261222/data \
      --out NEW_SEED_DIRECTORY \
      --protocol-sha256 SEALED_PROTOCOL_SHA \
      --frozen-commit PUBLISHED_COMMIT

All five seeds run serially on the one selected ROG Python 3.14.4 / NumPy 2.3.5 / SciPy 1.16.3 / mpmath 1.3.0 environment with all listed BLAS thread variables set to 1. Each receives 600 seconds total, including a 555-second science deadline and 45-second packaging reserve. Cloud preference and the observed fallback reason are recorded before the first run. Output has exactly RESULTS.json, TRACE.json, PARAMETERS.npz and OUTPUTS.npz in MOVING_FEATURE_SEED_SEED.zip; full optimizer matrices use lossless NPZ references.

The first synthetic invocation failed before construction because a generic run_seed import resolved the old pilot module after path setup. Its original qualifier and failure receipt remain in the directory. The qualifier now imports this directory's runner by its explicit file path. No scientific source, protocol, real forward or fit changed in that fix.
