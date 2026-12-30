# Prepended to this module by pack.py: torch, CUDA compiler and Kernels.
_KERNELS = {}


class LIF(torch.autograd.Function):
    @staticmethod
    def forward(ctx, pre, w):
        n, t, h = pre.shape
        if (not pre.is_cuda or n < 1 or t < 1 or h != 128
                or pre.numel() >= 2**31 or w.shape != (h, h)
                or pre.dtype not in (torch.float32, torch.float64)
                or w.device != pre.device or w.dtype != pre.dtype):
            raise ValueError("invalid LIF dimensions, device or precision")
        with torch.cuda.device(pre.device):
            pre, w = pre.contiguous(), w.contiguous()
            key = h, pre.dtype, pre.device
            if key not in _KERNELS:
                _KERNELS[key] = Kernels(*key)
            ctx.kernel = _KERNELS[key]
            z = torch.empty_like(pre)
            tape = torch.empty_like(pre)
            ctx.kernel.launch(ctx.kernel.fwd, [pre, w, z, tape], t)
            ctx.save_for_backward(z, tape, w)
            return z

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        z, tape, w = ctx.saved_tensors
        n, t, h = z.shape
        with torch.cuda.device(z.device):
            du = torch.empty_like(z)
            ctx.kernel.launch(ctx.kernel.bwd, [grad.contiguous(), w.T.contiguous(), tape, du], t)
            prev = z[:, :-1].reshape(n * (t - 1), h)
            post = du[:, 1:].reshape(n * (t - 1), h)
            dw = prev.T @ post
        return du, dw


def oracle(pre, w):
    """Eager CPU graph, hard values with derivatives of an integrated triangle."""
    u = z = torch.zeros_like(pre[:, 0])
    out = []
    for x in pre.unbind(1):
        v = .75*u + x + z @ w
        f = .5*(v.relu().square() - 2*(v-1).relu().square() + (v-2).relu().square())
        z = (v >= 1).to(v.dtype) + (f - f.detach())
        u = v - z
        out.append(z)
    return torch.stack(out, 1)


def verify():
    """Dyadic witness includes ties and free-running membrane and recurrent paths."""
    torch.set_num_threads(1)
    rng = torch.Generator().manual_seed(976)
    shape = (3, 128, 128)
    take = lambda lo, hi, dims: torch.randint(lo, hi, dims, generator=rng).double()
    target = take(-8, 41, shape)/16
    w = take(-3, 4, (128, 128))/128
    dz = take(-8, 9, shape)/64
    z = (target >= 1).double()
    pre = target.clone()
    pre[:, 1:] -= .75*(target-z)[:, :-1] + z[:, :-1] @ w
    arg = (pre.requires_grad_(), w.requires_grad_())
    out = oracle(*arg)
    if not torch.equal(out, z):
        raise ValueError("hard witness differs")
    reference = [out.detach(), *torch.autograd.grad(out, arg, dz)]
    checks = dict(shape=list(shape), ties=int((target == 1).sum()), active=int(z.sum()))
    for label, dtype, limit in (("fp64", torch.float64, 1e-10), ("fp32", torch.float32, 2e-5)):
        pair = tuple(x.detach().to("cuda", dtype).requires_grad_() for x in arg)
        got = LIF.apply(*pair)
        values = [got.detach(), *torch.autograd.grad(got, pair, dz.to("cuda", dtype))]
        errors = [float((x.double().cpu()-y).abs().max()) for x, y in zip(values, reference)]
        if errors[0] != 0 or not all(e <= limit for e in errors):
            raise ValueError((label, errors))
        checks[label] = errors
    return checks
