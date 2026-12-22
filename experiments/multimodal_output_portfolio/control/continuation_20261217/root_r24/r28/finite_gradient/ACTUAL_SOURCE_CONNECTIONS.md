# Actual NeuralMedia and recursive-operator connection

## Exact third argument of head

The original complete module is 281650ab9c84f747bf87d44b771c5837e12ae51b (SHA256 4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8). Its actual definition is:

```python
    def head(self, h, mode, innovation=0):
        codec.need(mode in (0, 1, 2, 3) and innovation in (-1, 0, 1), "head choice")
        delta = h.new_tensor([(2*i - 15) / 240 for i in range(16)])
        private = h if innovation == 0 else torch.tanh(h + innovation * delta)
        raw = self.linear(f"head{mode}", private)
        return raw.reshape(64, 257) if mode == 0 else torch.tanh(raw)
```

The third argument is **innovation**, restricted to -1, 0, or +1. Zero means the private head input is exactly the supplied public pre-flow latent h. It is not a step index, slot, budget or temperature. Nonzero innovation adds the fixed 16-coordinate delta and applies tanh before the head. The new source calls model.head(pre, mode, 0), so this new family has no additional +/- innovation branch; its randomness is the declared fixed-support joint output category. Time and remaining budget are separate inputs to the policy and allocation-controlled flow.

The text head returns 64 by 257 logits; the numerical heads return tanh-bounded coordinate vectors with actual lengths 3,072 / 16,000 / 12,288. This source connection is not evidence that a new native head or encoder run has occurred.

## Actual probability and implicit backward path

The complete existing joint module is 7df2baa1e8daac7fb930845b40462c78b96fcb2e (SHA256 99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b). The exact two definitions are:

```python
class InverseCubic(torch.autograd.Function):
    @staticmethod
    def forward(ctx,rhs):
        need(rhs.dtype==torch.float64 and bool(torch.isfinite(rhs).all()) and
             bool(torch.all((rhs>=-1)&(rhs<=1))),"explicit proposal-only real extension on [-1,1]")
        x=rhs.clone()
        for _ in range(12):
            x=x-(1.125*x+x*x*x/64-rhs)/(1.125+3*x*x/64)
        need(float((1.125*x+x*x*x/64-rhs).abs().max())<=2**-48,"proxy implicit residual")
        ctx.save_for_backward(x)
        return x
    @staticmethod
    def backward(ctx,gradient):
        (x,)=ctx.saved_tensors
        return gradient/(1.125+3*x*x/64)

def proxy_ce(values,weights,arm):
    need(arm in ARMS and values and len(values)==len(weights),"proxy profile inputs")
    v=torch.stack(values).to(torch.float64);w=torch.stack(weights).to(torch.float64)
    p=w/w.sum();mu=(p*v).sum()
    need(bool(torch.all((v.detach()>=-1)&(v.detach()<=1))),"proxy extension values in [-1,1]")
    if arm=="mean":
        return mu
    variance=(p*(v-mu)**2).sum()
    return InverseCubic.apply(mu-variance/4)
```

torch.stack and dtype conversion retain the supplied tensor graphs. The operation p=w/w.sum() differentiates both each raw weight and their common denominator. The mean and variance both use p. The only detach in this local operator is a domain predicate on values; it is not used to replace their values or weights. InverseCubic.backward returns the incoming cotangent divided by the original cubic derivative. Therefore the full probability path remains available whenever the caller supplies differentiable weights.

The new adapter supplies q(action)*r(joint output | action, visible history), retaining both graphs. It supplies actual Q32 terminal utility constants of fixed complete bytes. It does not supply the old Q32+(soft-soft.detach()) anchored values or accepted fine64 masses as constant weights.

The actual inverse forward uses 12 Newton iterations and requires residual <=2^-48. Its custom first backward uses the implicit derivative at the computed root. This is the existing numerical realization of the real first-derivative formula, not a proof of a classical derivative on the literal binary32 grid, a uniform CPU-kernel error bound, or an automatic higher-order derivative theorem. The original local helper permits a proposal extension to [-1,1]; this new adapter separately requires every terminal and recursive value to remain in [0,1].

## Real public flow and parameter scope

The allocation interface is b3bc4f487cf3256f1013ea254d7a89b55850b57c. Its interior control writes all four normalized allocation components into the real 44-coordinate flow input and applies the corresponding per-block gain. The source uses original model.initial, model.policy, both actual flow layers, all four actual heads and codec-derived feedback. Shared theta is retained across complete visible histories.

A retained embedding may connect to a genuine encoder graph provided by the caller. The adapter itself executes zero foundation encoders and zero provider VJPs. A native qualification must record the real three provider modules/leaves before claiming encoder credit.

## Remaining admission

The new family only emits one of its preregistered complete-byte joint candidates. The entire support must be fixed from public inputs by a pinned target-free construction before target access. A native harness must preserve that order and refuse any invalid/cube-failing candidate as a whole-law failure, never remove it based on quality.

Same-budget mean/NDU objectives, fixed uniform allocation, adaptive single-modality and other appropriate strong baselines remain required for scientific comparisons. Neither this source connection nor finite differentiation checks establish improved quality, unrestricted generation or a foundation model result. A compile/functional native carrier is a separate pending deliverable, and no H request or native execution is claimed here.
