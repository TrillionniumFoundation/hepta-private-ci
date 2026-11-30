# When HCSN can skip repeated input ticks

A zero external input does not freeze the original Hepta pricing-feedback neuron. An input-prescribed variant can skip repeated symbols with ordinary derivatives while retaining the distribution of live mass, its refractory state, its cumulative firing and both financial readouts. On 144 separately initialized Allen spike trains this second operator took 14.63 ms for full forward and reverse instead of 79.23 ms for native tick-by-tick evaluation. On 40 much shorter UEA watch sequences it took 2.54 versus 1.47 ms. These are numerical equivalence timings of the same prescribed-regime layer within each pair. They do not measure the task quality of replacing the original feedback architecture.

## The recurrent cell resists simple freezing

We replayed the actual independent sparse ScalarCell in hcsn_reachable_rate_20261130/state/replay.py. Its drift depends on the current equity and put, the evolving mean live margin, the previous hit mass and the change in the endogenous wall. Starting from its normal reset distribution, applying raw input zero twice gives different drifts, −.081636 then −.100641. Reusing the first transition on the second tick predicts a hit mass of .090904 instead of .095595. The L1 error across live and refractory compartments is .020489. At tick 64 the hit masses are .063563 and .073926 and the distribution error is .111864. Every tested constant input, including .45 and −.3, is recorded. This disproves identifying repeated input with a constant transition in the original neuron. [Existing sparse pricing-feedback cell](../../hcsn_reachable_rate_20261130/state/replay.py)

There is an exact nonlinear exception. For a true fixed point x*=F(x*,θ,u) under constant u and θ, all nominal steps leave the state at x*. The derivative of N steps with the initial state held fixed is the top block of

$$
\begin{pmatrix} F_x & F_{(u,\theta)} \\ 0 & I \end{pmatrix}^{N},
$$

evaluated at x*. This follows by differentiating the complete dynamics on each tick. It uses all price, state and wall-feedback terms in Fₓ. Initialization of the stationary state as a differentiable function of θ would add the propagated derivative of that initialization. Here the stored starting state is held fixed as parameters vary.

Three genuine operating points have numerical stationarity residuals at most 1.07e−14. At 16, 64 and 256 ticks, powering the full Jacobian agrees with explicitly re-evaluating the nonlinear Jacobian at every step to 3.70e−13. Independent perturbations through the original sparse neuron agree on the raw-input derivative to 3.51e−7. At zero input and 64 ticks the equity sensitivity is −194.7393. Suppressing only the transport drift's dependence on the evolving state gives −536.2384. Thus even a stationary forward trajectory needs the full derivative. The finite experiments start at specifically solved equilibria; a generic finite silence is not an exact equilibrium. [Operating points, derivatives and single-run times](equilibrium.json)

## A regenerative operator with an exact run update

Adopt a separate contract. For each incoming symbol j the relative drift is μⱼ=offset+gain·uⱼ, uⱼ∈{0,.55,−.55}. The live finite-volume generator, 12 grid nodes, reset geometry and price tables are the upstream ones. At each symbol the equity and put vectors interpolate the original two contract tables with uⱼ. The current population changes the aggregate pricing readouts. The input controls future rates directly, so the change in a population readout does not change the next transition. The finite-volume clock is fixed at Δ=.25 in model units. Recorded 5 ms spikes are supplied as input symbols; model time has not been fitted to physiological time.

Build the absorbing one-tick transition from exp(ΔG(μⱼ)). Replace its absorbing row with [0,r], where r is the interpolated reset distribution. Write Kⱼ for the resulting stochastic matrix. In row convention, p=(refractory, live masses). Then pKⱼ propagates current live mass, records new hits, and releases the previous refractory mass one tick later. For three columns Cⱼ selecting newly fired mass and linear post-step equity and put, use

$$
M_j = \begin{pmatrix} K_j & K_j C_j \\ 0 & I_3 \end{pmatrix}.
$$

Applying Mⱼ to the augmented row state advances one tick and increments the three cumulative readings. A run of length n advances by Mⱼⁿ, including any number of intervening release and re-fire cycles. This construction preserves the original one-tick delay at the same tick width. A single first-passage exponential over nΔ would discard those events. The operator outputs terminal state and sums, not dense per-tick trajectories or individual sampled event times. Intermediate queries can split a run. No rate/price table is reused across changes in the trainable parameters.

For each observed symbol, build only the powers needed by its longest run. Apply them in causal run order and keep one state for each set bit of the run count. Reverse a multiplication y=xP using xᵀ·bar(y) for the matrix cotangent and P·bar(y) for the input cotangent. For a square P² with cotangent H, accumulate HPᵀ+PᵀH into bar(P). Shared powers receive contributions from every run of that symbol before the squaring operations are reversed. Finally contract each base-matrix cotangent with its Fréchet derivative in the drift offset, input gain and physical reset position. The initial state has its own VJP and is held independent of the reset parameter. An off-grid reset avoids a nondifferentiable interpolation knot.

For d augmented coordinates, T ticks, Lⱼ binary levels for symbol j and B the total number of set bits over all runs, dense evaluation takes order T d² work. The dyadic execution takes order B d² + ΣLⱼ d³, plus O(T) time to discover runs if supplied with a dense array. Its reverse tape requires order B d + ΣLⱼ d² storage. Forward alone needs no per-tick tape. Costs depend on state width, the run distribution and requested output times.

Earlier HCSN results already established fixed-generator semigroups, physical delay controls, uniformization, and exogenous drift interpolation. This study adds the original-cell freezing counterexample, the fixed-point Jacobian qualification, cumulative equity/put and firing, a reverse-mode implementation with parameter rebuilds, and clocks on real input streams. [Earlier finite-volume and delay results](../../hcsn_time_consistency_20261129/README.md) · [Earlier spline study](../../hcsn_prospective_walls_20261130/spline_transport/PROTOCOL.md)

## Tests and timing comparison

A 71-tick irregular independent sparse exponential action, separate from the C code, agrees on states and cumulative readings within 1.73e−11. Finite differences through that sparse calculation agree on all three physical VJP coordinates within 8.55e−9. The block-matrix Fréchet identity agrees on the derivative of the transport matrix to 5.28e−16. A directional derivative of the initial state agrees to 1.30e−11.

For both native C implementations, the primary clock includes forward and reverse work, allocation, and contraction with derivatives. Forward-only is measured separately. Both consume identical binary64 input kernels. The jump clock includes discovery of runs in the supplied dense stream and construction of the parameter-dependent powers on every sequence. The rebuild clock additionally forms all three regime exponentials and their Fréchet derivatives for each candidate parameter vector, shared across sweeps in that batch. The timed objective on each sweep reads the terminal masses and length-normalized cumulative values; the stricter equality requirement checks the unscaled cumulative readings as well. The methods alternated order across nine repetitions on one BLAS thread. Compilation of the common C file took .365 s, one initial geometry build .00191 s and loading/decoding both real stream sets .0101 s. All raw clocks and the prepacked-input alternative are in results.json. These measurements use one host, one state width, and omit model-fitting/data-acquisition time.

| Input | Sequences / ticks / runs | Forward ms, tick / jump | Forward+VJP ms, tick / jump | With operator rebuild ms, tick / jump | Raw tolerance |
|---|---:|---:|---:|---:|---|
| Allen external spike bins | 144 / 433,376 / 6,244 | 30.49 / 7.04 | 79.23 / 14.63 | 80.12 / 16.09 | Pass |
| UEA BasicMotions thresholded increments | 40 / 3,960 / 594 | .659 / 1.176 | 1.472 / 2.535 | 2.526 / 3.571 | Pass |
| Synthetic dwell 1 | 1 / 32,768 / 32,768 | 2.141 / 2.171 | 5.545 / 5.490 | 6.645 / 6.729 | Pass |
| Synthetic dwell 16 | 1 / 32,768 / 2,048 | 2.230 / .203 | 5.507 / .487 | 6.248 / 1.390 | Pass |
| Synthetic dwell 64 | 1 / 32,768 / 512 | 2.029 / .149 | 5.570 / .295 | 6.428 / 1.163 | Pass |
| Synthetic dwell 256 | 1 / 32,768 / 128 | 2.155 / .139 | 5.687 / .276 | 6.522 / 1.260 | Pass |

All 15 external Allen donors were included. The 144 input sweeps contain 3,060 nonzero 5 ms bins. Each trace starts from an independent reset. The sweep index, source hashes and compressed lossless input symbols are archived. For the 40 official UEA train records we used sensor-axis increments outside a common training median ±2 standard deviations as events. There are 328 nonzero increments. Those 99-tick records provide too little work to recoup building per-sequence powers. This is a throughput comparison on actual signals under a specified encoding; the event inputs are not ground-truth output targets for the simulated cell. [Allen recordings and provenance](../../hcsn_prospective_walls_20261130/allen_voltage/external-sources.json) · [UEA BasicMotions](https://www.timeseriesclassification.com/description.php?Dataset=BasicMotions)

Four 32,768-tick cases (dwell 4/1024/4096 and irregular average 256) exceeded the original 1e−6 absolute tolerance on a cumulative, unnormalized quotation in binary64. Errors were 1.47e−6–2.18e−6. The raw-state and parameter-gradient differences remained below 6e−13 and 8e−11 respectively. We preserve the original failures; the nominal speedups in those rows do not qualify under their original criterion. At the same fixed, rounded kernels we recompiled **both** paths with the host's 64-significand-bit extended arithmetic. In those four cases the largest cumulative difference fell to 2.54e−10. The median same-precision forward+VJP speed ratios were 4.32, 46.67, 41.79 and 27.72. Extended arithmetic has a different execution cost; these ratios compare the two extended implementations. The original binary64 dense path by itself differed from the extended dense reference by as much as 1.64e−6. [Precision follow-up](accuracy.json)

## Replay

Use Python with NumPy, SciPy and threadpoolctl, and a C11 compiler. The regular checkout supplies the upstream pricing and cell modules. On other platforms the extended-precision experiment requires a long double with more significand bits than double.

```bash
OPENBLAS_NUM_THREADS=1 python study.py > replay.json
OPENBLAS_NUM_THREADS=1 python equilibrium.py > equilibrium-replay.json
OPENBLAS_NUM_THREADS=1 python accuracy.py > precision-replay.json
```

Run from this directory. An optional `--repo /absolute/path/to/checkout` selects the upstream source tree. The measurements use Git blobs f1f2c31fad86077f175619eb0e7515342f9a68e3 (replay.py) and 4b9452a6b927b683c46660b6b4f5a5016f0b0433 (observer.py). Input regeneration is optional: `python acquire.py BasicMotions_TRAIN.ts /path/to/allen_voltage/working/external`.
