# First-order Torch interface in initial-gap coordinates

torch_initial_gap.py bridges the reviewed NumPy kernel into CPU float64 Torch
graphs. It pins initial_gap_kernel.py to Git blob
607ec103d97a4abb6fa4805a658b5abbfb5fc996, reads its bytes once, verifies the Git
blob identity, then compiles that same byte string. A modified reference is
rejected instead of silently imported.

## Public functions

    initial_gap_log_density(count, gap, initial_gap, drift, sigma, barrier, time)

This returns log p(N,U). The custom first-order backward uses the kernel's
five score coordinates in the order (initial_gap, drift, sigma, barrier, time).
Multiplying by the incoming cotangent and sum_to_size for each physical input
implements the broadcast VJP. Count and the observed terminal gap are fixed
sample coordinates, so their VJPs are None.

    sample_initial_gap_from_base(normal, exponential,
                                 initial_gap, drift, sigma, barrier, time)

This calls the pinned deterministic supplied-base sampler and returns only
a dictionary with count and gap. Both are copied into detached CPU tensors.
No RNG is called. Actual independent sampling requires the caller to supply
independent standard-normal and Exp(1) bases; this bridge does not verify their
distribution or independence.

All floating inputs must be finite, strided CPU float64 tensors. Count must
be a strided CPU int32/int64 tensor. The kernel additionally checks positivity,
count caps, the positive-count derivative kink and representable intermediates.
The observed gap and both base-noise inputs must have requires_grad=False.
Physical parameter tensors may require gradients; sampling does not provide
a pathwise gradient through the random count or terminal gap.

## Shared-barrier trajectory convention

The initial gap can carry the graph from an encoder, for example through a
scaled softplus. Later stages should store the preceding detached terminal
gap directly as their next initial gap. Do not recreate this state by
subtracting a rounded physical voltage from the barrier.

For payoff or decoder work that uses voltage, explicitly form barrier - gap
in Torch. This retains the direct barrier derivative. The sampler deliberately
does not return a detached voltage that could accidentally erase that path.
Law effects are represented by the log-density term at each executed step.
A shared-barrier history therefore uses fixed-gap derivatives at the later
steps; it does not add the old voltage-coordinate singular score twice.

This bridge supplies neither a CE nor a polynomial utility estimator. The
existing degree-one polynomial law-value interface can consume a separately
constructed partition utility and the appropriate trajectory log-density.
That composition still needs its own full-graph validation. A score-estimator
VJP must not be confused with the derivative of a fixed finite-sample value.

## First-order boundary and validation status

create_graph=True is explicitly rejected in backward; once_differentiable
also marks the returned VJP as unsuitable for higher derivatives. The bridge
does not promise Hessians, torch.func transforms, GPU execution, differentiable
base noise, or differentiation through count decisions. Nonfinite backward
values raise ArithmeticError.

This delivery has passed an actual Python AST parse and manual source review.
No Torch import, bridge forward/backward, new stochastic cohort, training run,
or cloud job was executed by its author. The NumPy kernel's separate 40/40
engineering gate does not establish this Torch bridge's runtime behavior.
The planned full-graph gate must establish the VJP, broadcast sums, detach
contract, shared-barrier payoff path and higher-order rejection in the fixed
Torch environment before runtime validation is claimed.
