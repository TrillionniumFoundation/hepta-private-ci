# Can a slow refractory state predict the remaining spikes?

The one-state fixed-reset cell has one interspike period at fixed drive. To test a minimal extension, allow a slow refractory state to relax after successive events, sₖ₊₁=γsₖ+(1−γ)s∞. With constant time of flight T and an affine refractory readout, the kth completed interval has the observable form Iₖ=P∞+(P₀−P∞)γᵏ. Its two positive endpoint periods allow increasing or decreasing adaptation. Within one sweep only these total periods are observable; the passage time and limiting refractory time cannot be separated from them.

We supplied each method the first four observed spike times on a known constant-current plateau and asked it to predict all later interval durations. Each new sweep receives its own two amplitude estimates from its three observed prefix intervals. No later observations are fed into the forecast. Candidate common decay rates and shrinkage were scored using 36 sweeps from 12 training donors, then selected from the top three using 13 sweeps from four development donors. The exponential choice was γ=.65 and penalty .02. A two-amplitude inverse-power competitor, with identically sized hyperparameter search, chose power .50 and zero shrinkage. Constant prefix-mean and last-observed-interval controls use the same prefix. The development sources were separate from the 15 external donors. The external records had already been used for the feasibility analysis.

The external task contained 44 eligible sweeps, 15 donors and 817 future intervals. The error is first averaged within each sweep, then within donor, then equally across donors.

| Model | Future interval MAE, ms | Cumulative event-time MAE, ms |
|---|---:|---:|
| Prefix mean | 28.75 | 133.93 |
| Last observed interval | 14.42 | 70.11 |
| Exponential refractory relaxation | 21.28 | 87.14 |
| Inverse-power relaxation | 21.20 | 86.70 |

The exponential-minus-prefix-mean paired difference was −7.47 ms (95% donor-resampling interval −14.99 to +.40). Relative to the last observed interval it was +6.86 ms (−1.12 to +15.84), and relative to power relaxation it was +.07 ms (−.58 to +.67). A slow state provides a possible mathematical mechanism for differing intervals. This specific fitted law did not outperform the simple persistence control on the reused external sample. These are conditional forecasts among sweeps with later spikes. They do not measure whether a neuron will fire again or identify the equity and put gains from biological recordings.

Run `python fit.py` in this directory. The raw prefix times, all later observations and predictions, fit settings and scores are in results.json.
