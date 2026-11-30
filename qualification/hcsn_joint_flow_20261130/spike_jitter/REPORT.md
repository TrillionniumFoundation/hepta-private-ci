# Do frozen boundary upcrossings predict finer human spike timing?

On 110 held-out stimulus sweeps from 15 human donors, the frozen slow-drive cell produced 1,174 upcrossings and the Allen curator recorded 2,059 spikes. At the original ±10 ms tolerance there were 170 one-to-one matches. Shifting predictions by +100 ms gave 163. A conditional clock preserving each trial's observed spike count in every 200 ms interval and imposing a 2 ms refractory period gives 138.89 expected matches. The donor-equally-weighted F1 improvement was 0.01330. Its one-sided Monte Carlo p-value was 0.05090, increasing to 0.18265 under joint assessment of five tolerances. This panel provides evidence of coarser stimulus-linked timing and leaves ±10 ms donor-level precision unresolved.

## Primary result

| Matching tolerance | Observed matches | Mean under the 200 ms conditional clock | Mean donor F1 gain | 95% donor-bootstrap interval for gain | One-sided donor p | Simultaneous p, five tolerances |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ±2 ms | 35 | 31.89 | −0.00469 | [−0.01271, 0.00292] | 0.83975 | 0.99460 |
| ±5 ms | 89 | 75.38 | −0.00063 | [−0.01799, 0.01204] | 0.51955 | 0.90150 |
| ±10 ms | 170 | 138.89 | 0.01330 | [−0.00949, 0.03411] | 0.05090 | 0.18265 |
| ±20 ms | 294 | 242.26 | 0.03442 | [0.00983, 0.06275] | 0.00005 | 0.00050 |
| ±50 ms | 493 | 435.22 | 0.02173 | [−0.00347, 0.04399] | 0.00035 | 0.00485 |

At ±10 ms, pooling all spikes gives a nominal p-value of 0.00065. Equal donor weights answer a different question. Nine donors had positive F1 excess, five negative, and one zero. The pooled excess includes 15.36 matches on long square stimuli, 9.74 on Noise 1 and 6.00 on Noise 2. These stimulus strata are descriptive. The clustered bootstrap interval estimates variability under donor resampling. The conditional test uses a fixed panel, so a small conditional p-value can coexist with a wide across-donor interval.

## More restrictive timing controls

The primary refractory minimum is 2 ms. Zero refractory time (distinct acquisition samples only) and a 5 ms minimum give five-tolerance adjusted p-values of 0.12180 and 0.32995 at ±10 ms. All observed within-trial ISIs exceed 5.26 ms to acquisition precision. Imposing a minimum ISI reproduces short-term exclusion, while detailed ISI sequences and burst shapes can still vary. Exact history-preserving alternatives would test additional hypotheses.

After seeing the primary results, we repeated the same 2 ms refractory test with progressively finer bins, preserving the entire observed spike count in each bin. The ±10 ms effect fails to establish significance at every tested scale. Simultaneous p-values below refer to five tolerances at each fixed bin width. The additional widths were exploratory.

| Conditional bin width | ±10 ms adjusted p | ±20 ms adjusted p | ±50 ms adjusted p |
| ---: | ---: | ---: | ---: |
| 200 ms | 0.18265 | 0.00050 | 0.00485 |
| 100 ms | 0.46815 | 0.01640 | 0.62275 |
| 50 ms | 0.76805 | 0.14770 | 0.99410 |
| 25 ms | 0.47235 | 0.02005 | 0.98015 |

At ±50 ms the excess is absorbed by conditioning on finer counts. The ±20 ms result is sensitive to the partition. A further Bonferroni factor of four on the within-width simultaneous p-values accounts conservatively for all four clock widths. Under that additional convention only the 200 ms clock yields a positive result at the 5% threshold.

A supplementary control held fixed the number of spikes in high- versus low-current portions of every 200 ms window. This increased the expected ±10 ms matches to 153.84, with a donor-equal adjusted p-value of 0.61590. The stimulus-conditioned analysis and its limitations are documented separately. [Current-conditioned results](current_condition/REPORT.md)

## Binding the original seconds and the model

The observations are the Allen curator's acquisition-sample times. The prior extraction reads the NWB HDF5 dataset `analysis/spike_times/Sweep_<number>` after checking the original NWB byte size and SHA-256. This study verifies the prior exact-seconds file's manifest hash and the per-donor raw NWB identities, checks every one of the 110 binned count arrays against the exact timestamps, and checks every timestamp against its native 50 kHz or 200 kHz acquisition grid. The largest discrepancy was less than $10^{-9}$ of one acquisition sample. The retained input panel includes original seconds as well as integer grid positions. This run used the bound NWB-derived timestamps, rather than downloading the raw NWB bytes again. No bin centers were substituted.

We independently recompiled the original continuous upcrossing calculation. It uses the frozen full-model parameters, frozen equity table and the recorded input current held for each 5 ms bin. Integrating with fourth-order Runge–Kutta at 256 substeps per input bin and interpolating sign changes reproduced every stored upcrossing second exactly across the 110 sweeps. No observed spike or post-initialization voltage entered the prediction. The 110 sweeps are disjoint from the old 144-sweep panel, but the external donors overlap the previously studied donors.

The earlier ±10 ms totals, the +100 ms comparison and previous use of this same panel were known before this analysis. The 200 ms bin, ±10 ms primary endpoint, fixed ±2/5/10/20/50 ms family, and 2 ms primary refractory control were selected before computing their jitter distributions. The 5 ms refractory sensitivity was chosen after checking the observed minimum spacing. The 100/50/25 ms conditioning sensitivity was added after inspecting the primary results. There is no independent external confirmation or definition of a unique endogenous neuronal clock.

## Conditional test and reproduction

The sweep is unchanged, including its current stimulus, prediction times, duration and donor. Intervals begin 50 ms after sweep start and include the final partial interval. A replicate independently draws each trial's observed number of spikes in each interval uniformly on its original acquisition grid, conditional on the refractory minimum. For $k$ events, draw an ordered subset of distinct samples in the interval shortened by $(k-1)(d-1)$ samples. Add $i(d-1)$ to event $i$ (zero-based), where $d$ is the minimum discrete separation. This bijection gives uniform within-window admissible configurations. Rejection of the whole trial when a cross-window pair violates separation imposes the same constraint across boundaries. Empty windows remain empty. The models are kept fixed. There are 19,999 surrogate panels per null. A chronological one-to-one matching equals maximum-cardinality matching for this tolerance relation and was checked against independent dynamic programming on all 550 original trial/tolerance combinations.

The primary statistic is the mean of the 15 donor F1 scores. For every surrogate the true and predicted counts for each donor are fixed. For each tolerance the exact Monte Carlo upper-tail rank includes the original dataset among the 20,000 realizations. Multiple-tolerance inference standardizes each tolerance symmetrically on all 20,000 realizations and uses the maximum standardized statistic. The descriptive 95% intervals use 20,000 resamples of whole donors. Stimulus and trial identity are held fixed, but intrawindow stimulus-dependent rate changes are unrestricted in real data and are removed by the conditional null. Excess matches therefore need not indicate intrinsically generated phase alignment.

The reader needs Python with NumPy and a C++17 compiler. The published seeded numerical replay used GCC/libstdc++ (different implementations of the standard-library integer sampler can give small Monte Carlo differences). A fresh directory containing only the two Python sources, the C++ kernel, the event panel, and its digest record reproduced every primary and sensitivity-by-refractory statistic of the original-cache run. All source inputs for the statistical analysis are contained in this directory. The default command needs no network, full raw recording, trained model file or other checkout.

```sh
OPENBLAS_NUM_THREADS=1 python jitter_test.py --output reproduced_200ms.json
OPENBLAS_NUM_THREADS=1 python jitter_test.py --window-ms 100 --gaps 2 --output reproduced_100ms.json
OPENBLAS_NUM_THREADS=1 python jitter_test.py --window-ms 50 --gaps 2 --output reproduced_50ms.json
OPENBLAS_NUM_THREADS=1 python jitter_test.py --window-ms 25 --gaps 2 --output reproduced_25ms.json
```

The stored `source_validation.json` binds the exact panel, source manifests, raw NWB identifiers, model parameters and RK4 replay. Readers with the original research cache can rerun `verify_sources.py /path/to/research` to reconstruct that panel and repeat the full current-to-crossing check. The small derived event panel is provided for research under the Allen Institute terms. No raw waveform or NWB archive is redistributed here. [Data and source notice](SOURCES.md)

The conditional-interval null follows the principle developed by Amarasingham, Harrison, Hatsopoulos and Geman, *Journal of Neurophysiology* 107, 517–531 (2012). The refractory and evaluation details above specify this implementation. [Primary paper](https://doi.org/10.1152/jn.00633.2011)
