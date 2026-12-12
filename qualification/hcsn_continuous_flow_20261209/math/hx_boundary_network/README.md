# First-order HX boundary network

This directory provides a small, actual CPU float64 PyTorch autograd interface
for the reviewed stationary dual-channel cost-feedback model. Read
`PROTOCOL.md` and the first saved qualification before interpreting its scope.

Four frozen-financial-parameter HX cells form two boundary layers. Eighteen
affine/readout parameters and eight raw-gain parameters are trainable. A
softmax budget constrains both feedback gains. The neural message is the
normalized physical boundary `expm1(c)/span`, and the forward directly solves
the true feedback equation in c.

The custom primitive accepts three differentiable inputs, z/g_E/g_N. Its
backward includes the implicit factor `1/(1-G_K)` and correctly sums scalar
gain derivatives across a batch. Torch differentiates the outer softmax
cross terms, the affine maps and the output readout. All financial parameters,
reset/delay and observed physical/log state remain frozen.

## Reproduce in the math-root layout

Use Python 3.12 and the CPU package pins in `requirements_cpu.txt`:

```bash
python -m pip install -r hx_boundary_network/requirements_cpu.txt
python hx_boundary_network/qualify.py --expected-manifest-sha MANIFEST_SHA256
```

The actual source manifest must match before model import. This environment
used an isolated dependency directory rather than replacing its existing
Python environment; the qualification records the actual Torch build and
package versions. The pinned CPU Torch wheel is 2.15.0+cpu.

All numerical results are create-only. Keep the original full result and
its SHA identity; use a separate directory for a new reproduction. A failed
setup or numerical step must leave a fatal/partial artifact with already
completed finite-difference columns and block traces.

## Deliberate limits

This is first-order reverse-mode only. `once_differentiable` declares and
enforces the lack of double-backward support. CPU/float64 restrictions are
explicit. No CUDA, torch.compile, vmap, forward-mode AD, financial parameter
gradient, moving-boundary population trajectory or dataset training result is
claimed.

The cost-family price primitive is inherited from the frozen finite-maturity
HX implementation. Its model derivatives are numerically qualified on declared
finite domains, not claimed to be literal differentiation of every internal
floating branch. The network qualification checks complete first derivatives
against independent full-network finite differences at three fixed steps and
12 high-precision block references.

Every input sample is a stationary context. Varying rows of a batch are not a
proof of time-varying feedback on one physical population. A working BP
interface does not establish representation quality, a replacement for BP,
or a training-time advantage over other networks.

