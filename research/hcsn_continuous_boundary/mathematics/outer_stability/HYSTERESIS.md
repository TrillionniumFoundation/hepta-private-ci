# Nonlinear hysteresis of the actual FV/B3/FIFO neuron

## Result and scope

The actual finite-volume model exhibits a repeatable, mesh-refining, rate-dependent hysteresis loop under an increasing and then decreasing drive. This experiment retains the complete active probability array, cubic B-spline reset deposition, exact refractory FIFO, and permanent upper-escape state. It uses the two analytic QVI observations to control one neuron's continuous boundary, with no explicit self-link. The output is evidence of nonlinear finite-time switching in this model; it is not a proof of nonlinear stability of the complete law.

This is separate from the [whole-right-half-plane small-gain result](WHOLE_RHP_SMALL_GAIN.md), which concerns the boundary linearization about two specified half-line stationary equilibria. It is also separate from the half-line stationary fold locations. The finite corridor used here loses a small amount of probability permanently at its upper wall, so it does not have the same nontrivial infinite-time stationary law as the half-line regenerative model.

The complete source is [fv_hysteresis.py](fv_hysteresis.py). Numerical results, raw-source hashes and every trace-file hash are in [FV_HYSTERESIS_RESULTS.json](FV_HYSTERESIS_RESULTS.json). The six compressed trace files retain time, input, boundary, Call, Risk, both age observations, escaped mass, cumulative event count, cumulative released mass and protocol phase.

![Finite-rate FV/FIFO loops and retained mesh differences](HYSTERESIS.png)

The [PDF figure](HYSTERESIS.pdf) and [plot source](plot_hysteresis.py) are included for export.

## Protocol and model

The active physical diffusion has drift −.5 and volatility .25, reset position .2, refractory delay .1, and relative corridor length 2. The boundary is confined to [−.45,−.05]. With relaxation 1.5, its controller is

\[
 \dot b=1.5\left[-.45+.4\,\operatorname{sigmoid}
 \{d(t)-.7C(t)+14.5R(t)\}-b\right].
\]

The initial boundary is −.4. The initial active law is the actual B3 deposition at the physical reset, and the refractory FIFO and upper-escape mass start at zero. Age observations are computed directly from the full FIFO each tick. No stochastic simulation, threshold rounding, reset renormalization or implicit branch selection is used.

The physical input clock is fixed at .0125 across all refinements. Its drive is held at −4.65 for 30 units, increases linearly in zero-order-held steps to −3.75 over either 60 or 120 units, remains high for 20 units, decreases over the same ramp duration, and remains low for another 20 units. The total horizons are 190 and 310. The refined solver repeats each identical physical input for four or sixteen substeps; it does not change the input knots while refining the PDE.

The three spatial spacings are .05, .025 and .0125. Their time steps are .0125, .003125 and .00078125, and age-bin counts are 8, 32 and 128. The finest long protocol advances 396,800 ticks. Recording every .1 time units gives shared physical sample times for mesh comparisons.

## Observed dynamic crossings

For a reproducible switching statistic, a crossing is defined as the first crossing of \(b=-.2\) within the upward or downward ramp, linearly interpolated between recorded samples. This finite-rate definition is **not** a stationary fold definition.

| Ramp duration | Grid spacing | Upward crossing drive | Downward crossing drive | Crossing-drive gap |
|---:|---:|---:|---:|---:|
| 60 | .05 | −3.8678453213 | −4.5282896888 | .6604443675 |
| 60 | .025 | −3.8633578804 | −4.5229752251 | .6596173447 |
| 60 | .0125 | −3.8622211116 | −4.5216291702 | .6594080586 |
| 120 | .05 | −3.9118324034 | −4.4789298219 | .5670974185 |
| 120 | .025 | −3.9073862929 | −4.4736154953 | .5662292025 |
| 120 | .0125 | −3.9062606270 | −4.4722653404 | .5660047134 |

At the finest mesh, slowing the drive reduces the observed crossing-drive gap from .65941 to .56600. The sampled oriented loop integral \(\int b\,\mathrm d d\) changes from −.17855 to −.15076. These rate-dependent changes are compatible with delayed switching; they do not identify a zero-rate limiting hysteresis loop from only two finite speeds.

The half-line stationary fold drives are approximately −4.3773707179 and −3.9920377774. Upward dynamic crossing occurs beyond the upper stationary fold, and downward dynamic crossing beyond the lower stationary fold. The finite-rate crossing values should not replace the analytically computed fold values in a phase diagram.

## Refinement evidence and its limits

| Ramp duration | Compared grid | Reference grid | Maximum sampled boundary difference | Up-crossing drive difference | Down-crossing drive difference |
|---:|---:|---:|---:|---:|---:|
| 60 | .05 | .0125 | .0339186501 | .0056242097 | .0066605186 |
| 60 | .025 | .0125 | .0069012790 | .0011367688 | .0013460549 |
| 120 | .05 | .0125 | .0604657558 | .0055717764 | .0066644816 |
| 120 | .025 | .0125 | .0125038702 | .0011256659 | .0013501550 |

The larger instantaneous boundary differences occur near displaced switching times and are retained explicitly. The crossing-drive differences decrease under refinement. These are comparisons to the finest computed mesh, not certified errors against the continuum solution. The finite-horizon convergence and adjoint statements are established separately in [FULL_FEEDBACK_ADJOINT.md](../fv_adjoint/FULL_FEEDBACK_ADJOINT.md); they do not give a numerical error constant for this experiment.

Across all six runs the maximum mass defect was \(3.87\times10^{-14}\) and the smallest probability was zero. At the finest mesh, cumulative events were about 210.19 and 350.52 for the two protocols, so the loops include repeated resetting and release. Final escaped masses were \(1.11\times10^{-8}\) and \(1.66\times10^{-8}\), respectively. Escape remains in the accounting and is not conditioned away.

An independent implementation that stores and shifts the complete age array was checked over 240 ticks, with a varying input and a different initial boundary. Its maximum state/observation discrepancy from the ring implementation was \(2.00\times10^{-14}\). The reference source and hash are recorded in the result file. This checks the actual update and ring ordering; it does not use the stationary formula as a substitute for the nonlinear forward law.

## Failed arithmetic control and existing protection

The first newly written NumPy experiment used an unrebased recursive exponential age observation. Its artificial error mode grows as \(e^{rt}\). It first overflowed at physical time 85.3875, with cached weighted age mass −297.31 although the actual FIFO value was .06869. The failing source and full state are retained in [FIFO_CACHE_FAILURE.json](FIFO_CACHE_FAILURE.json), [FAILED_HYSTERESIS_CACHE_SOURCE.py](../long_cache/FAILED_HYSTERESIS_CACHE_SOURCE.py) and [REPRODUCED_FAILURE.json](../long_cache/REPRODUCED_FAILURE.json).

The successful results above recompute the complete FIFO observations directly every tick. The existing Torch fast model already rebases **both** cached observations once per FIFO rotation and did not have this omitted safeguard. [PERIODIC_REBASE.md](../long_cache/PERIODIC_REBASE.md) proves its blockwise floating-point accumulation bound, includes rounded coefficient defects, and reports the separate million-tick and Torch qualification. This distinction matters: the failed control demonstrates a real numerical hazard, while the source audit shows the deployed fast implementation already addresses that hazard.

## What this adds to the network claim

Analytic Call/Risk fields plus full-law renewal feedback can produce smooth boundary dynamics with sharp, history-dependent transitions in an actual positive conservative numerical scheme. The transition is carried by a continuous boundary and a refractory probability law. It supplies a concrete nonlinear mechanism beyond a static sigmoid graph.

This experiment does not establish superiority over a transformer or SNN, a universal discrete-spike replacement, a reduced exact two-moment law, BP-free trainability, or nonlinear stability for every coupled network. Those questions require the separate identification, controllability, task and scaling evidence. The present result closes a narrower question: the implemented full FV/FIFO dynamics genuinely support a finite-time hysteresis loop under a precisely specified input, with repeated renewal, transparent numerical failures, and a mesh-refinement check.
