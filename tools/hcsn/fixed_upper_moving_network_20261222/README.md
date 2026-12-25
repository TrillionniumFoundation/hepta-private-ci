# Shared-clock moving-boundary network

This reference connects three-state cells (x,v,b) with continuous **margin/Risk** messages. All controls read the lower layer's state at the start of a macro interval, then every cell advances. The explicit timing makes both causal information flow and the full temporal reverse unambiguous.

The target boundary is b_lo+(b_hi-b_lo)*sigmoid(V message+offset). The drive is U message+bias. Target-compatible cost remains analytic metadata. Direct steps and saved pullbacks call no cost inverse; constructing the fixed box has a separately recorded setup cost.

## What is implemented

- [direct_target.py](direct_target.py): exact boundary relaxation, actual-boundary Call/Risk forces, RK4 x/v evolution and its complete pullback.
- [network.py](network.py): arbitrary finite layer widths, shared clock, old-state messages, immutable traces, input/initial-state/parameter VJPs and conditional cascade bounds.
- [THEORY.md](THEORY.md): parameterization, causality, differentiation, global boundedness under the linear-step condition, and local fixed-point stability.
- [QUALIFICATION.json](QUALIFICATION.json), [QUALIFICATION.npz](QUALIFICATION.npz): full coordinate checks, same-target cost oracle, streaming equivalence and actual operation counts.
- [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md): separate source and mathematical review.

For widths (3,3) and input width 5, there are 18 internal state coordinates and 78 body parameters. A six-feature, ten-class affine head adds 70 parameters. The executed deterministic qualification uses the smaller (2,2), input-width-2 configuration and tests all 32 body, 8 input and 12 initial-state coordinates.

## Executed qualification

The maximum scaled network finite-difference discrepancies at two widths are 2.78e-10 and 5.18e-10. Equal-target cost/direct cell trajectories agree bitwise in the three oracle fixtures. Streaming forward is bitwise equal and chunk-composed reverse differs by at most 1.96e-17 in the recorded scale.

The first top output has exactly zero dependence on current external input and bottom parameters when the initial state is fixed. Later outputs have nonzero dependence through the stored old-state history. The old lower-state gradient is already nonzero at the first output.

Boundary sigmoid and cost sigmoid define different parameterizations. Only the boundary flow is analytically integrated; the x/v flow is numerical. The global bound controls substep and macro endpoints under fixed finite weights and a suitable RK4 step; it does not assert gradient contraction.

The separate [contact study](../fixed_upper_moving_contacts_20261222/THEORY.md) explains why C1 contacts require different continuous-gradient convergence reasoning from smooth interior trajectories. This package itself has performed no real-data fitting.

## Pipeline latency

The [causal-cone derivation](PIPELINE_LATENCY.md) makes the L-1 interval pipeline delay explicit. For eight observations and two layers, a ninth zero-input flush interval gives the final top representation access to the eighth input. Count that interval as HCSN work; a history readout uses top endpoints 2 through 9.
