# Predicting how many times a cell fires from four observed spikes

On the previously used external Allen panel, the count-trained boundary mixture predicted 14.26 further spikes per donor-weighted sweep, against 15.13 observed. Its full-plateau ranked probability score was 2.4995. A matched gamma-process model obtained 2.5032. The paired difference was −0.00364, with a 95% donor bootstrap interval of [−0.01240, 0.00581]. This score measures the entire count distribution. A distinct prior physical model selected for event-time likelihood generated 59.32 spikes on this panel. The new result narrows the count calibration discrepancy, while the gamma comparison identifies how much of the improvement is shared by an ordinary duration law.

## A finite analytic forecast

At the fourth observed event, freeze the predicted inward speed and volatility for the remaining constant-current window. At the kth future reset choose a positive deterministic distance a_k. With unit inward drift and diffusion scale c in dimensionless time, each interarrival time is the hitting time of a Brownian motion with drift +1 to a_k. By spatial homogeneity and the strong Markov property the sum of the first n independent passage times is the first passage to A_n = sum_{k=1}^n a_k of the same drifted process. Thus at dimensionless time t>0 the exact survivor of the count N is

$$
S_n=P(N(t)\ge n)=\Phi[(t-A_n)/(c\sqrt t)] + e^{2A_n/c^2}\Phi[-(t+A_n)/(c\sqrt t)].
$$

This remains true for deterministic unequal reset distances. A fixed refractory delay before each flight can be subtracted from available time; the data analysis uses zero added delay from the fourth-spike origin. Adaptation uses event age, and the most recent observed prefix interval can calibrate the sweep's time unit. Feeding a newly simulated interval back into the drift would change the law. For a finite cap K, the expected transmitted count is the sum of S_n through K, while its derivative in the log time-unit parameter is minus t times the sum of the passage densities. The finite-interval absorbing law and the neural reset schedule have separate roles. Moving the genuine contract boundary by scaling nominal coupon and principal realizes the chosen distances at fixed asset reset, as in the parent history_hit study. The experiment models event clocks and contains no direct observations of prices or tissue-level membrane forces.

The comparator uses independent gamma waiting times with shape a_k/c² and common scale c². Each step has the same conditional mean a_k and variance c²a_k under both families. The sums depend on A_n in both models. Training and development used identical grids, prefix inputs, mixture sizes and donor weights.

## Proper-score fit and external comparison

At each n≤128 score the probability S_n against the indicator that the observed count exceeds n−1, then sum the squared errors. This is the ranked probability score for the count capped at 128. Mixtures draw one component per trajectory. With D=S_1−S_0 and event indicators Y, the least-squares solution projects the donor-weighted ratio <D,Y−S_0>/<D,D> to [0,1]. Ordinary projected gradient also reaches that solution in one step when given the reciprocal exact curvature. Neither method incurs hidden-layer credit allocation for this scalar fit. Forming features and selecting candidates still costs work. No speed advantage over an equally adapted optimizer follows from this formula.

The grid was fit on 36 sweeps from 12 donors, selected on 14 sweeps from four other donors, then evaluated on 44 sweeps from 15 additional donors. We evaluated all sweeps that triggered the four-event prefix, including four with zero subsequent firings and 659 total future events. The maximum observed count was 63. Prior work analyzed these same external recordings. The new protocol and choices were frozen in sequence before the present external run. These are exploratory replications on existing data.

| Forecast window | Static boundary | Adaptive boundary | Boundary mixture | Matched gamma mixture | Poisson, latest period | Deterministic latest period |
|---|---:|---:|---:|---:|---:|---:|
| Full remaining plateau | 4.3314 | 2.9054 | 2.4995 | 2.5032 | 4.3216 | 5.3689 |
| First 100 ms or less | 0.4960 | 0.3084 | 0.2981 | 0.3048 | 0.4540 | 0.3444 |
| First 250 ms or less | 0.9867 | 0.6107 | 0.5834 | 0.5913 | 0.9245 | 0.9989 |
| First 500 ms or less | 2.0161 | 1.3515 | 1.2061 | 1.2111 | 1.9595 | 2.4311 |

Lower is better. The paired full-window difference relative to static was −1.832 [−3.876, +0.117]; it was −0.198 [−0.264, −0.141] at 100 ms. The shorter windows overlap and their intervals are descriptive, without multiplicity adjustment. Full-window first-event Brier was 0.0339 for the mixture and 0.0222 for the deterministic latest-period control. Event existence and count distribution reward different predictions. The parent [generic lognormal AR](../history_hit/REPORT.md) had simulated count CRPS 3.244. Its event-law fit, simulated clock and uncapped score differ; its published value is context for this experiment. A fair intrinsic-mechanism comparison is provided by the matched gamma model above.

A 250,000-trajectory independent sum-of-Wald draws test agreed with six analytic survivor values within 0.00152. A central-difference check of the mean-count derivative yielded maximum scaled error 3.14e−11. Training set alpha was 0.840156 by both the direct solution and the curvature-adjusted gradient step. Sample-level forecasts, donors and bootstrap intervals for all four windows are in scores.json.

Run from this directory, passing the parent qualification/hcsn_joint_flow_20261130 directory to counts.py with train, then score and verify. The program relies on the existing history_hit/paths.py to preserve data provenance. The derived count law can feed a differentiable network; the biological experiment evaluates one conditional count channel.

## Using the analytic count as a differentiable network output

torch_counts.py consumes active probability on a known margin grid, refractory mass with a known remaining delay, and an ordered reset schedule. It marginalizes the entire specified population over future first-passage counts in one call. It models a frozen-coefficient forecast window following the native network. Releasing the freeze, adding shared group noise or unobserved feedback within the horizon requires a new joint law. The completion-of-the-square expression uses erfcx on its nonnegative half-line to evaluate the reflected Gaussian probability.

torch_check.py connects this output to the ordinary final state of the original two-layer HeptaContinuousSpikingNetwork. Its count loss reaches the input, first input projection and final-layer price force parameters. With one FP64 batch, an input-direction BP derivative of 0.0041916869487 matches a central difference of 0.0041916869340. In FP32 the corresponding pair in its own random fixture is 0.01930087 and 0.01928855. The independent SciPy distribution agreed to 1.12e−16. Gradcheck covers reset distances, horizon, drift, noise and both refractory delays, and a separate outward-drift test checks the defective hitting law. At horizon equal to the initial remaining refractory delay the count probabilities vanish. These tests use PyTorch 2.6 CPU. To replay with the package checkout, set PYTHONPATH to the parent runtime/src and run python torch_check.py here.

The new forecast does not extrapolate the original finite-volume stepper exactly. That stepper places reset mass on neighboring grid nodes and synchronizes the refractory transition to its own step. The continuous forecast instead takes the observed population as initial state and applies the specified positive reset distances and physical delays. Strict right censoring is applied to the deterministic control as well as the observations; no record in the reported study changed under this edge-case check. The scoring stage checks the four source fingerprints stored with the fitted choices.

All implemented distributional scores cap the count at K. Using the same formula for an unbounded count additionally requires nonexplosion. A positive refractory interval suffices; so does divergence of the ordered cumulative distance for continuous progress bounded on each finite window. With zero refractory time and summable gaps, infinitely many thresholds can be reached in finite time. The selected positive, saturating distance families have divergent cumulative distance. An independent unequal-gap, two-cohort convolution and joint directional-derivative check is recorded in peer_checks.json. The seven-atom fixture illustrates that deterministic reset and a two-atom grid reset can have different future event probabilities.
