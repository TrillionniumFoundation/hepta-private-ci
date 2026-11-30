# Native reverse-mode training through a full regenerative network

The corrected 110-bin Hepta encoder now exposes a native reverse-mode vector–Jacobian product. A single call accepts the incoming cotangent on all output features, reconstructs a per-channel 20-tick forward tape, and returns gradients for the six independent physical gains and every raw input coordinate. It differentiates the continued and immediate-hit branches separately. At a coincident live-bin representative and moving wall, the ordinary two-sided gradient can fail to exist. The implementation uses the crossing branch there. Finite-difference checks were performed on regular inputs.

For one cell let U be the incoming live-state cotangent after accumulating margin/price output ports and V the incoming refractory cotangent including its current hit port. From p' = pK+r e_reset and r'=pF, the earlier live mass receives KU+FV; earlier refractory receives U_reset. The local sensitivities for drift m and wall jump d are p·[(∂K)U+(∂F)V]. Contract feedback sends the drift derivative to prior price moments, physical gains and sensory drive. Changing the current wall also changes the difference from the old wall and scales the emitted prices. Reversing layer two transmits cotangents through its tanh drive and tanh wall into the first layer's five ports before reversing layer one. This order retains feedback through time and across layers.

In the interior, four Toeplitz/Hankel FFT products implement the transpose and its two translated Gaussian-kernel derivatives with the same exponential balancing as native_fft. The first/last bins, swept mass, direct reset mass and F derivatives are handled explicitly. One time step costs O(N log N); the per-coordinate tape costs O(TN) and each coordinate is released as soon as its gradient has been computed. This reference is exact to floating-point tolerance on the tested regime. It does not expand a parameter-sized collection of independent trajectories. There is no quantization step in the differentiated graph.

Random loss cotangents and directions tested independently written SciPy forward code at eight, 31 and 110 bins, with single-channel lagged walls and three-channel cross-driven walls. Across these six cases the maximum central-difference discrepancy was 2.91e-9 for coordinatewise physical gain derivatives, 1.81e-9 for a full waveform direction, and 1.57e-9 for a simultaneous waveform and six-gain perturbation. Separately, with each actual fitted readout's cross-entropy cotangent on 12 source samples, discrepancies against 12 central-difference forward probes were below 2.94e-10 on all eight official tasks.

| Dataset | Held correct before → after one internal gradient update |
|---|---:|
| ArrowHead | 98 → 98 |
| BasicMotions | 31 → 30 |
| GesturePebbleZ2 | 108 → 109 |
| GunPoint | 107 → 106 |
| ItalyPowerDemand | 932 → 959 |
| JapaneseVowels | 359 → 360 |
| PickupGestureWiimoteZ | 27 → 31 |
| RacketSports | 124 → 124 |

Total held correct rose from 1,786 to 1,817 of 2,124 with a source-loss checked step, including +27 on ItalyPowerDemand. Four tasks improved, two declined and two tied. The output head stayed fixed. The measured 12-forward central sweep on matched 12-sample subsets took 4.91–7.49 times the native vector–Jacobian call (median ratio 5.27). The backward call includes its forward replay and also returns the entire input gradient. This comparison measures gradient-evaluation cost for six parameters against a numerical central sweep; it does not compare architectures or assert a pretraining speedup. Shared-CPU timing variability remains. The differing update direction and six independent gains preclude interpreting the previously reported three-gain Fisher update as a controlled optimizer comparison.

Build with `python build.py NATIVE_FFT_DIR --out /tmp/libhepta_reverse.so`. Run `python verify.py`. For independent validations use `python check.py NATIVE_FFT_DIR FFT_ENCODER_DIR RENEWAL_RESOLUTION_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY /tmp/libhepta_reverse.so`. The task command is `python study.py DATA_DIR NATIVE_FFT_DIR FFT_ENCODER_DIR RENEWAL_RESOLUTION_DIR RENEWAL_STACK_DIR CONVEX_SPEECH_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY /tmp/libhepta_reverse.so DATASET --out results`.
