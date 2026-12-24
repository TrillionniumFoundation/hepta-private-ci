"""Learnable two-coordinate He-Xiong microcontract with a local clock and a global table."""


# SHARED
@lru_cache(4)
def chart_kernel(device, dtype):
    return ContractKernel(device, dtype)


class Adaptive(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, field, anchor, c):
        if c.shape != (x.shape[-1], 3) or c.device != x.device or c.dtype != x.dtype:
            raise ValueError("invalid coefficients")
        bank = torch.cat((field, c.flatten()))
        ctx.save_for_backward(x, bank)
        ctx.anchor = anchor
        return chart_kernel(x.device, x.dtype)(x, bank, anchor)

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        x, bank = ctx.saved_tensors
        out = chart_kernel(x.device, x.dtype)(x, bank, ctx.anchor, grad)
        dc = out[x.numel() :].view(len(x), x.size(2), 3).sum(0)
        return out[: x.numel()].view_as(x), None, None, dc


class Learnable(FastNet):
    def __init__(self, d=98):
        super().__init__(d, True)
        bank, self.anchor = contract_grid()
        self.register_buffer("curve", bank.clone())
        self.register_buffer("offset", self.transport.offset.clone())
        self.register_buffer("mix", self.transport.mix.clone())
        del self.transport
        self.contract_logit = nn.Parameter(torch.zeros(2, 24, 2))

    def encode(self, x):
        c = coefficients(self.contract_logit)
        for i, block in enumerate(self.blocks):
            b = Adaptive.apply(block(x), self.curve, self.anchor, c[i])
            x = self.mix @ (b - self.offset)
        return x.flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


def check_chart(device, dtype):
    torch.manual_seed(197)
    curve, anchor = contract_grid()
    curve = curve.to(device=device, dtype=dtype)

    def draw(*shape):
        return torch.randn(*shape, device=device, dtype=dtype, requires_grad=True)

    d = draw(3, 8, 4)
    z = draw(4, 2)
    c = coefficients(z)
    u = Adaptive.apply(d, curve, anchor, c)
    v = draw(3, 8, 4).detach()
    gu = torch.autograd.grad((v * u).sum(), (d, c, z), retain_graph=True)
    bank = curve[:-3].reshape(769, 193, 5)
    # Compare against the original spline kernel, collapsing each table
    # before interpolation and using the local reset reference.
    x = []
    for i in range(4):
        h = bank[:, :, 1] + bank[:, :, 2:] @ c[i]
        hh = torch.stack([bank[:, :, 0], h], -1)
        a = anchor - float((curve[-3:] * c[i].detach()).sum())
        x.append(Boundary.apply(d[:, :, i : i + 1], hh, a, True))
    ref = torch.cat(x, 2)
    gd = torch.autograd.grad((v * ref).sum(), d)[0]

    def relative(x, y):
        return float(((x - y).norm() / y.norm().clamp_min(1e-12)).detach())

    if dtype == torch.float64:
        torch.autograd.gradcheck(
            lambda a, b: Adaptive.apply(a, curve, anchor, coefficients(b)),
            (d, z),
            eps=1e-5,
            atol=1e-8,
            rtol=1e-4,
        )
    norms = [float(t.norm()) for t in gu]
    err = [relative(u, ref), relative(gu[0], gd)]
    if not all(a > 0 and np.isfinite(a) for a in norms) or max(err) > (
        1e-8 if dtype == torch.double else 0.002
    ):
        raise ArithmeticError((norms, err))
    return dict(differences=err, norms=norms)
