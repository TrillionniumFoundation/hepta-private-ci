# First-passage transport and its training gradient at fixed physical time

The twelve-atom population cell's one-step law can be accurate while repeated binning destroys the first-passage signal under time refinement. This study isolates that effect, proves its fixed-grid limit and tests a time-consistent finite-volume alternative at the same physical horizon. The scripts are independent NumPy/SciPy FP64 implementations. The primary comparison fixes σ = 0.23, T = 1 and reset margin 0.30, using the exact two-atom initial mixture of the reference cell.

[Reference cell at #7284](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/896a2432ce7170cdd6ee2c39be4b830d3f83ae61/qualification/hcsn-reference/hepta_spiking/network.py) · [Two-step projection defect in #6080](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6080) · [Finite-volume rates from #5885](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/23b96089518a3f0ceca5678d86e4944559b07b32/proposals/hcsn_semigroup_v1/semigroup_candidate.py).

## Which dynamics were measured

The margin starts at x>0, evolves as x+μt+σW(t), and fires on first contact with zero. A piecewise linear log boundary contributes its negative slope to the relative drift μ. When studying the first firing time, subsequent refractory storage and reinjection cannot change the observable. The full network also modulates the financial principal, updates physical forces, feeds firing into future boundaries and trains a readout. These varying, coupled quantities require separate end-to-end tests.

For a time interval t and width s=σ√t, the half-line reflection solution gives

$$
H_t(x,\mu)=\Phi((-x-\mu t)/s)+e^{-2\mu x/\sigma^2}\Phi((-x+\mu t)/s),\qquad
\partial_\mu H_t=-\frac{2x}{\sigma^2}e^{-2\mu x/\sigma^2}\Phi((-x+\mu t)/s).
$$

The Gaussian density terms cancel in the derivative. The closed-form derivative is nonzero at every fixed finite x,t with σ>0. The reference grid runs from 0.015 to 1.30; the absorbing boundary is at zero. For a single interval the projected operator integrates the exact killed density over each destination bin. Each surviving bin then uses a representative point as the next interval's initial location. The upper bin extends to infinity.

## Fixed-grid limit

Let d>0 be the minimum of the leftmost point's distance to zero and the distance of any representative to its nearest *finite interior* bin edge. Let |μ|≤M. Over a substep of length u small enough that Mu<d/2, a trajectory starting at a grid representative can hit the boundary or leave its representative's bin only when its Gaussian displacement reaches at least d/2 in absolute value at some time. The reflection bound gives

$$
\varepsilon_u \leq 4\,\overline\Phi\!\left(\frac{d}{2\sigma\sqrt u}\right).
$$

Augment the kernel K with a permanent hit state. Every row obeys ‖K−I‖₁≤2εᵤ where the row norm sums absolute entry differences. At T=Nu, telescoping implies that any starting row of Kᴺ differs from its starting point by at most 2Nεᵤ. Thus the projected hit probability tends to zero even though the exact horizon T is unchanged.

The derivative also collapses. Under drift μ the score for a length-u Brownian path is W(u)/σ. For the exceptional event above, Cauchy–Schwarz bounds the absolute score integral by √(u εᵤ)/σ. Summing absolute off-diagonal derivatives costs at most this amount because the off-diagonal events are disjoint. The diagonal derivative has magnitude at most their absolute sum. The derivative of Kᴺ consists of N products of stochastic matrices with one derivative insertion, giving the row-sum bound

$$
\|\partial_\mu K^N\|_\infty\leq 2N\sqrt{u\varepsilon_u}/\sigma\longrightarrow 0.
$$

This is a real-arithmetic result. Floating-point underflow occurs even later in the recorded sequence. The proof assumes bounded relative drift. A finite boundary jump divided by u has unbounded relative speed as u vanishes and falls outside this proof.

At zero drift and twelve atoms the fixed-horizon results are below.

| Substeps | Cumulative first-hit probability | Derivative with respect to physical drift |
| ---: | ---: | ---: |
| One exact interval | 0.2059889137 | −1.0769932502 |
| 4 | 0.2207490764 | −1.0788004026 |
| 16 | 0.2661263623 | −1.0587346471 |
| 64 | 0.1546083278 | −0.4537891173 |
| 256 | 1.03611 × 10⁻⁵ | −2.42318 × 10⁻⁵ |
| 1,024 | 1.35898 × 10⁻²⁶ | −3.06557 × 10⁻²⁶ |

The 72 constant-law cases cover three drifts, three grid sizes, and eight time partitions. Independent positive-density and score-density quadrature versus the kernel entries and their derivatives differed by at most 5.49×10⁻¹⁶. An independent fourth-order finite difference of composed hits differed from the matrix product derivative by at most 2.81×10⁻¹².

## How grid spacing and sampling time interact

On an infinite uniform interior grid of spacing h, write c=h/(σ√u). At zero drift the increment is h round(Z/c), with Z standard Gaussian. If c is held fixed as u→0, differentiation of the rounded-bin probabilities gives the following effective drift sensitivity and variance per unit time, normalized by the unrounded coefficients:

$$
b(c)=c\sum_{k\in\mathbb Z}\phi((k+1/2)c),\qquad
a(c)=c^2\sum_{k\in\mathbb Z} k^2\{\Phi((k+1/2)c)-\Phi((k-1/2)c)\}.
$$

For bounded μ the mean increment is b(c)μu+o(u), by symmetry and a Taylor expansion in μ√u/σ. At c=2, b=0.98562 and a=1.30165. At c=8, b=0.00214 and a=0.00405. These are local interior coefficients. They do not bound absorption or upper-tail error. Sending c→0 recovers both local coefficients.

A stronger, conservative condition controls the first-hit observable and its drift gradient on the entire fixed horizon. Take a sequence of grids with highest representative L and worst rounding displacement e over [0,L], including the gap to zero. Couple the exact and projected trajectories with the same Brownian increments. Up to overflow or absorption their paths differ by at most E=Ne. For deterministic initial distance x>E, let H(x) denote H_T(x,μ). If the exact trajectory stays below L−E, a visit by the true path to −E ensures detection and any projected detection requires a true visit to +E. The probability that the two first-hit indicators disagree is bounded by

$$
B=H(x-E)-H(x+E)+\mathbb P\left(\sup_{t\leq T}(x+\mu t+\sigma W_t)\ge L-E\right).
$$

The absolute probability error is at most min(1,B). Applying the full path drift score W(T)/σ to the indicator difference bounds the first-derivative error by √(T min(1,B))/σ. Initial mixtures obey the same bound after averaging disagreement probabilities. Therefore Ne→0 and L→∞ suffice for convergence of both observables. This condition is deliberately stronger than a necessary mesh rule; the fixed reference grid also keeps its first representative at 0.015. No global convergence follows from refining only inner spacing or frame count.

## Finite-volume control and moving boundary

The second script reuses the positive, exponentially fitted birth–death rates and absorbing-left/reflecting-right midpoint geometry from #5885. It adds a permanent hit state, derivatives of all rates, and the matrix-exponential Fréchet derivative applied to the physical drift. In floating-point calculations the row sum over live and hit states is measured directly. In exact arithmetic exp(uG)ᴺ=exp(TG) for every integer N, for fixed segment generator G. Differentiating this identity gives the same invariance for the derivative. In a piecewise constant relative drift, separate stationary semigroups compose in causal order and the product rule yields a derivative for each slope. The mirrored upper boundary, spatial discretization and interpolation of the identical original point mixture onto finite-volume nodes contribute remaining spatial errors.

Four profiles compare three constant drifts (−0.1, 0, 0.1) and a reversal, with +0.2 for 0.4 units followed by −0.28 for 0.6 units. The reversal uses an independent half-line oracle. Conditional on surviving the first interval at y, the second hit has CDF H₂(y). Its total probability is H₁(x)+∫p₁(x,y)H₂(y)dy. The first drift derivative uses ∂μp₁=p₁(y−x−μt₁)/σ². The second differentiates only H₂. This integral retains the surviving position distribution at reversal.

| Reversal method | P(hit by T) | ∂P/∂μ₁ | ∂P/∂μ₂ |
| --- | ---: | ---: | ---: |
| Continuum integral | 0.26024231 | −0.59717795 | −0.71858662 |
| Reference projection, 12 atoms, 1 step per segment | 0.26300726 | −0.59470234 | −0.71204369 |
| Reference projection, 12 atoms, 64 steps per segment | 0.03426685 | −0.00831161 | −0.07431755 |
| Finite volume, 12 atoms | 0.25899353 | −0.52688765 | −0.67826005 |
| Finite volume, 24 atoms | 0.25965316 | −0.57922332 | −0.70936469 |
| Finite volume, 48 atoms | 0.26006777 | −0.59220441 | −0.71557286 |
| Finite volume, 96 atoms | 0.26022700 | −0.59599402 | −0.71791327 |

Across the full 60 projected/finite-volume cases, changing the finite-volume partition from 1 to 64 to 1,024 steps per segment alters the probability by at most 7.10×10⁻¹⁴ and either component of the gradient by at most 2.06×10⁻¹³. The largest mass residual is 2.94×10⁻¹³. A two-parameter independent finite difference of direct matrix exponentials and the Fréchet calculation agree within 1.27×10⁻¹¹. The 96-atom zero-drift finite-volume probability has absolute error 1.94×10⁻⁵ and derivative error 8.48×10⁻⁴. These endpoint errors are tied to the specified model domain and profiles.

The control resolves the particle-reprojection failure for the finite-dimensional generator. Coupling trainable feedback, holding the refractory period fixed in physical time across refinements, and comparing the resulting complete #7284 network with the current model on a held task remain separate. The original cell implements one full integration step of refractory delay. Changing that step changes its physical delay. This study tests scientific observables; it has no model-quality or training-speed endpoint.

## Reproduce

Run from this directory with Python, NumPy, SciPy and threadpoolctl. Each script uses one numerical-library thread and exclusively creates its chosen output path.

```sh
python grid_clock.py --output first_hit_replay.json
python generator_control.py --output fv_replay.json
cmp results.json first_hit_replay.json
cmp generator_results.json fv_replay.json
```

The output stores every measured case and the source hashes. Floating-point, BLAS, and environment metadata may vary between machines.

## Positive physical refractory period

The separate renewal control fixes the absolute dead time at 0.25, the reset distance at 0.30 and T=1. For a constant relative drift, the j-th firing by T has the closed probability H(T−(j−1)τ, x+(j−1)r). This follows by the strong Markov property and the spatial convolution of Brownian hitting times; it is a defective law for outward drift. The earlier research implemented the [shifted renewal identity](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/5363) and [finite marked releases](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7032). Here the exact identity serves as the independent oracle for a finite-volume repair. The trial computes each j-th firing from a sparse block generator connecting consecutive copies of the first-hit states at an interpolated reset location. It applies exactly (j−1)τ units of deterministic holding time in the calendar clock. Summed event probabilities give the expected count. The difference of the event CDF at T and T−τ summed over generations gives refractory probability at T.

The observable Jacobian includes physical drift, reset distance, and physical refractory duration. Off-grid reset coordinates use linear interpolation, whose derivative is evaluated away from grid knots. Zero time after a release has zero hit probability and derivative for positive reset distance. At zero drift, the exact mean count and refractory probability are 0.20965090 and 0.06120808. The 96-atom control gives 0.20966577 and 0.06120318. The exact derivatives of the mean count are (−1.11578396, −0.05719209, −0.02143884); the 96-atom derivatives are (−1.11523580, −0.05902891, −0.02149722). The exact refractory vector derivatives are (−0.35096617, −0.04740283, +0.23984389); the 96-atom result is (−0.35085661, −0.04864347, +0.23981840). Numerical differentiation at zero drift agrees with the independent analytic continuum derivative within 4.20×10⁻¹² and with the 24-atom matrix derivative within 8.38×10⁻¹². The 12 recorded profiles retain all spatial errors, including nonmonotonic reset-sensitivity convergence. The regenerative experiment uses stationary coefficients throughout. A coupled moving-wall network requires time-of-release distributions during time-varying drift.

```sh
python renewal_control.py --output renewal_replay.json
python - <<'PYCOMPARE'
import json
import numpy as np
a, b = (json.load(open(p)) for p in ("renewal_results.json", "renewal_replay.json"))
for x, y in zip(a["rows"], b["rows"], strict=True):
    assert (x["drift"], x["atoms"]) == (y["drift"], y["atoms"])
    np.testing.assert_allclose(x["finite_volume"], y["finite_volume"], rtol=1e-11, atol=1e-12)
PYCOMPARE
```

Two independent processes returned byte-identical first-hit and slope-reversal JSON. In the sparse renewal run, three 96-cell rows varied in their last digits, with a maximum absolute difference of 5.58×10⁻¹⁴ across every recorded value and derivative. The remaining nine rows, the continuum values, and both finite-difference checks matched exactly. The numerical replay check above accounts for that variation.

## Two-layer research implementation

`FiniteVolumeHeptaNetwork` and `FiniteVolumeCell` inherit the original recurrent step, layer-to-layer boundary wire, streaming entry point, and financial pricing model from the pinned #7284 reference. The checkpoint schema matches the original. The implementation changes the transport kernel. The original first node 0.015 is retained; cell widths run between adjacent midpoints, the absorbing boundary at zero, and a reflecting right face one half spacing above the last node. This extends the midpoint control to the original non-midpoint first volume and preserves its reset interpolation and quotation buffers. Each step evaluates an FP64 batched matrix exponential; it casts the result to the activation dtype. The one-step refractory semantics of the original network are preserved. The separate stationary physical-delay analysis above has an explicit duration.

The research tests compare the independent SciPy generator with PyTorch's matrix exponential/gradient, run the actual inherited two-layer forward and timestamped state carry, cut the boundary wire, compare first-frame derivatives, and perform 24 actual Adam steps on each of the paired synthetic sequence classifiers. Run with the immutable original reference on PYTHONPATH and PyTorch, NumPy, and SciPy installed.

```sh
PYTHONPATH=/path/to/original/qualification/hcsn-reference:. \
  HCSN_FV_RESULT=/tmp/torch_fv_result.json \
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s . -p test_torch_fv.py -v
```

The original reference uses principal-dependent financial values as signed drift gains. Updating those gains and changing recurrent inputs at artificial substeps defines a different dynamics. Partition invariance here is a property of transport at held controls; the full network retains its native input and update cadence. The synthetic supervised exercise checks gradient flow and executable updates. Measuring equal-quality time, comparison to competitive multimodal systems, and training at model scale require a different experiment.

## Banded first-order action and timing

The dense PyTorch prototype evaluates a matrix exponential. The separate CPU experiment exploits the tridiagonal generator to apply its transition and a physical-drift derivative to a given starting mass. Earlier HCSN work developed [a uniformization primitive](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6317) and [batched uniformization training](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7067). This test uses the non-midpoint grid of the PyTorch prototype, a conservative tail rule, explicit sensitivity bounds, and both dense and sparse SciPy controls.

Choose ω larger than the largest exit rate, let P=I+G/ω, and take N Poisson with mean λ=ωt. Then exp(tG)=E[Pᴺ]. The implementation evaluates the expectation of P raised to min(N,K), accumulating the tail on the last retained power; mathematically this is a convex combination of Markov matrices. Each update needs adjacent nodes only. The bound for the state error in the induced row norm is 2 Pr(N>K). For a fixed ω and K, the derivative error has the bound

$$
\frac{\|\partial_\mu G\|_\infty}{\omega}
\big[\lambda\Pr(N\ge K)+K\Pr(N>K)\big].
$$

This follows by bounding the n product-rule terms in the derivative of Pⁿ and the K terms from the replacement Pᴷ. The code computes the cutoff at the evaluation point and differentiates at fixed numerical ω and K. The exact semigroup has the same derivative for any locally admissible, fixed ω. The bounds concern the mathematical truncation; recorded discrepancies include FP64 rounding. For stiff fine grids the degree rises with ωt. The use of log Poisson weights avoids forming the tiny probability of zero jumps as the prefix of every subsequent weight.

One run compiled and loaded the C loop in 0.169 s. Each reported median covers five single-thread post-warmup invocations in seeded, interleaved order. All three arms rebuild rates and compute the full output row and its physical drift derivative. The sparse comparison uses SciPy expm_multiply on the augmented state. The dense comparison uses SciPy expm_frechet to build both full matrices and applies them to the row. This last comparator intentionally performs extra work that can be reused across multiple initial states at identical drift. The table reflects one starting state/one drift/one derivative.

| Atoms | Interval | Poisson terms | Banded C action | Dense Fréchet | Sparse augmented action |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 1/64 | 12 | 0.510 ms | 0.506 ms | 2.969 ms |
| 48 | 1/4 | 69 | 0.569 ms | 0.968 ms | 4.325 ms |
| 96 | 1/4 | 144 | 0.618 ms | 3.388 ms | 14.060 ms |
| 192 | 1/4 | 427 | 1.100 ms | 25.772 ms | 36.475 ms |
| 384 | 1/4 | 1,436 | 5.096 ms | 484.159 ms | 140.643 ms |

Ten configurations, including the shorter interval at all five sizes, are in the raw JSON. Against the dense reference the maximum FP64 row L1 discrepancy was 5.78×10⁻¹³ in the state and 1.03×10⁻¹² in its drift derivative. Absolute run times depend on the host and compiler. This experiment measured an individual CPU action and one sensitivity; it did not time end-to-end training or backward propagation through every network parameter.

A further test applies the transposed tridiagonal powers to a signed downstream cotangent. It computes derivatives with respect to initial masses and two drift parameters through a two-segment recurrence, with the second drift feeding back on first-segment absorbed mass. Four grid sizes (12, 48, 96 and 192) yielded a maximum transpose-duality residual of 2.35×10⁻¹⁷ and maximum mixed state/parameter derivative error of 9.89×10⁻¹¹ against independent directional finite differences.

```sh
python uniformization_control.py --output uniform_replay.json
python uniform_adjoint.py --output adjoint_replay.json
```

## Sparse state for a fixed physical delay under switching drift

The moving-drift test keeps a fixed positive refractory duration τ and a fixed relative reset distribution r. The drift is an external control. Earlier work implemented the [full delayed finite-state flow](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6741), [independent changing-schedule validation](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6760), and a [method-of-steps research solver](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6129). The earlier full marked construction retained 134,256 logical bytes in its richer scalar 64-delay-window example, where its packet generator grew to order 128. The following exact-arithmetic reduction applies to probability and count, with fixed delay/reset and finite, supplied control regimes.

Let u(t) be the live row vector, Q(t) the transient subgenerator, a(t) its lower exit-rate column and C(t) the cumulative expected firing count. The absorbing upper loss is zero for the present reflecting geometry. Before t=0 the firing flux is zero. The equations are

$$
u'(t)=u(t)Q(t)+[u(t-\tau)a(t-\tau)]r,\qquad C'(t)=u(t)a(t).
$$

Store Lⱼ(t)=(u(t−jτ),C(t−jτ)) for integer j from zero through floor(t/τ). On an interval between external switch times shifted by jτ, these blocks obey a constant linear system coupling each block only to its own state and its older neighbor. At t=jτ, a new last block enters with its known initial live distribution and zero count. The refractory mass is C(t)−C(t−τ). The variational equations for a fixed number of regime parameters have the same sparse connections. This representation requires (floor(t/τ)+1)(K+1) scalars for the primary live/count state, plus the past regime schedule, physical coefficients and any requested sensitivity blocks. The archived implementation constructs only the nonzero neighboring-block entries for the augmented exponential action. It continues from the saved state and schedule by adding future controls as they arrive.

Five horizons reproduce the independent exponential-rate/finite Gamma sum for the one-state rate 1.7 process with τ=0.2. Across live mass, firing count, refractory mass and the derivatives of all three with respect to rate, the maximum absolute error was 2.49×10⁻¹⁴. At 64 delay windows the primary state occupies 1,040 bytes for 65 two-scalar blocks. Adding its rate derivative brings the numeric payload to 2,080 bytes, excluding schedule metadata, operator workspace, allocator and Python objects. The older 134,256-byte packet test also carried signed information and other semantics. These numbers characterize two distinct representations and scopes.

The independent moving-wall case sets τ=0.25 and uses relative drift +0.2, −0.28, +0.2 with nonaligned switches at 0.37 and 0.82. At 24 spatial cells and t=1 the mean count is 0.2306557342, live probability 0.9173596086 and refractory probability 0.0826403914. Two independent DOP853 dense-history integrations with finite differences at multiple perturbations validate 12- and 24-cell results. Across both sizes the maximum primal discrepancy was 3.66×10⁻¹⁴ and the largest discrepancy in the two physical drift derivatives was 8.14×10⁻¹². Probability and derivative balance were within 4.72×10⁻¹⁶. A fresh process resumed each serialized state at 0.43; only the previous controls were included, and the later switch arrived as a separate input. The entire resumed state and sensitivity array matched uninterrupted execution within 5.56×10⁻¹⁶. This supports a resumable fixed-delay subsystem. Expanding the representation to changing event-time delays, signed content, task-driven hidden-state feedback and the entire network still requires separate work.

```sh
python delay_ladder.py --output ladder_replay.json
```

## Learning physical event times on a smooth schedule

With fixed positive reset distance and a supplied sequence of relative drift regimes, the durations τ and switch times sᵢ can themselves receive gradients. The smooth domain requires a locally constant ordering of all relevant physical knots sᵢ+jτ and the terminal readout. On one such interval, the lifted linear operator A is constant. If the interval length is Δ and z₊=exp(ΔA)z₋, then a clock derivative w propagates as

$$
w_+=\exp(\Delta A)w_- + (\partial\Delta)A z_+.
$$

The speed of a knot with respect to τ is j; the speed with respect to its generating switch is one. New history blocks enter at their own birth time with the fixed initial distribution and zero total derivative there. At the fixed physical readout, the resulting derivative includes every moving-duration term. A two-regime schedule with τ=0.23, switches at 0.37 and 0.82, and horizon 1 gives a noncolliding test. The 24-cell expected count is 0.23120424 and its three clock derivatives are −0.02905815, −0.68199635 and +0.39975314 in the order (τ,s₁,s₂). Its refractory probability is 0.07264960, with derivatives +0.50491478, −0.11278367 and +0.39975314. Across scalar, 12-cell and 24-cell models, 27 Jacobian coordinates agree with independent fourth-order differences of the DOP853 history solver within 2.36×10⁻¹⁰. The largest derivative mass-balance residual is 2.14×10⁻¹⁵. Two explicit knot-collision inputs are rejected by this smooth-domain implementation. Assessing one-sided or generalized derivatives at collisions requires an additional argument.

```sh
python event_time_gradient.py --output time_gradient_replay.json
```
