# Actual FV qualification of eventual reset smoothing

## What is checked

The proof in [LOCAL_NONLINEAR_STABILITY.md](LOCAL_NONLINEAR_STABILITY.md) uses a specific distinction: the strong full-state map need not be jointly differentiable before one refractory delay, whereas the release-density smoothing after the delay makes a later full-state map C1. This qualification checks that mechanism in the actual centered finite-volume transition, cubic B-spline reset deposition, and complete refractory FIFO.

The wall is prescribed constant. The differentiated quantity is the reset gap `g=a-b`; a derivative in `b` has the opposite sign and the same norm. The physical coefficients are `mu=-.5`, `D=.03125`, `tau=.1`, and `g=.3`. The finite upper wall retains permanent escape as a separate state component; no probability is renormalized.

The six grids use `h=.05/2^level`, `dt=.0125/4^level`, `40*2^level` active cells and `8*4^level` age bins, for levels zero through five. The initial law is unit mass in one refractory bin, with zero active mass. Thus the initial age packet concentrates as the mesh is refined. This is an operator-mechanism test, **not a convergence experiment for one fixed smooth initial density**.

## Results

| Terminal time | Initial release | Strong tangent L1, coarsest | Strong tangent L1, finest | Finest total released mass |
|---|---|---:|---:|---:|
| `.05 < tau` | Last tick before the terminal state | 30.0000000 | 960.0000000 | 1.0000000 |
| `.15 > tau` | At `tau` | 12.5626564 | 14.2720349 | 1.0000000 |
| `.35 > tau` | At `tau`, with later renewal retained | 5.5408644 | 5.5138813 | 1.0165985 |

Before the delay, all initial mass is deposited on the final tick and does not diffuse further. At this grid-aligned reset position, the B-spline derivative has L1 norm **exactly `1.5/h`**; its divergence is the expected strong-operator obstruction, not an autograd failure.

After the delay, the initial age packet has already diffused for a positive amount of time. The corresponding tangent norms settle under refinement. At `.35`, the law also includes new refractory releases; the most recent release's direct reset-location term decreases from `.1634315` to `.00648821`. The full tangent still includes the derivative of the amount released, every previous hit, and every previous release. No historical birth derivative is frozen.

The exponentially weighted active-plus-age tangent norms show the same distinction: the finest values are about `10582.7`, `156.360`, and `58.9777` at the three terminal times. The finite upper escape coordinate is also included, with unit weight.

![Strong reset tangents and the latest renewal contribution](EVENTUAL_SMOOTHING.png)

The right panel's reference line is a visual `O(h)` scale through the coarsest latest-release term; it is not a fitted convergence theorem. The left panel uses every grid, not only the endpoints in the table.

## Complete-state finite differences and conservation

At level two, the script compares the analytic forward tangent with central differences in `g`, using perturbation `1e-7`. It checks **every active cell, every refractory FIFO entry, and the escape coordinate**. Maximum component errors are:

| Terminal time | Maximum component discrepancy |
|---|---:|
| `.05` | `1.338e-9` |
| `.15` | `1.731e-10` |
| `.35` | `9.777e-11` |

Across all eighteen grid cases, checked mass error is below `8.9e-16`, the derivative of total mass is below `3.6e-14`, and the minimum probability is zero. The result JSON retains the precise values. The complete qualification, including the three additional finite-difference checks, took about `1.85` seconds on the local CPU.

## Reproduction and raw evidence

Run [qualify_eventual_smoothing.py](qualify_eventual_smoothing.py) from the delivered directory tree. It imports the already delivered actual scheme definitions from `../fv_adjoint/` and writes:

- [EVENTUAL_SMOOTHING_RESULTS.json](EVENTUAL_SMOOTHING_RESULTS.json): all eighteen grid records, the three finite-difference errors, source hashes, and the raw-array SHA256.
- [EVENTUAL_SMOOTHING_STATES.npz](EVENTUAL_SMOOTHING_STATES.npz): every final state and derivative, plus the positive and negative finite-difference endpoint states. It contains only numeric arrays and is readable with `numpy.load(..., allow_pickle=False)`.

Array keys use `t05`, `t15`, or `t35` and the grid level. Each state consists of active cell masses, the raw circular FIFO, and one permanent-escape coordinate. `final_fifo_next_slot` in the JSON identifies the next release slot, so no chronological age ordering is silently assumed. The tangent uses exactly the same layout.

[plot_eventual_smoothing.py](plot_eventual_smoothing.py) regenerates the [PNG](EVENTUAL_SMOOTHING.png) and [PDF](EVENTUAL_SMOOTHING.pdf) from the complete JSON grid records.

## Limits of the experiment

These are prescribed-wall runs. They test reset smoothing, full-renewal differentiation and the actual numerical scheme. They are consistent with the analytical eventual-C1 mechanism but do not, by themselves, prove nonlinear attraction of a feedback system. The nonlinear conclusion relies on the complete proof, the separately certified full-law linear decay, and their stated scalar half-line assumptions. No basin size, global network result or training advantage is inferred from this experiment.
