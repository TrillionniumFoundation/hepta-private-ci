"""Exact conditional centering, residual gain, recovered currents and a joint state gradient."""
from pathlib import Path
import torch
from av_data import digest, dump
from conditional_roll import MODES, Conditional
from joint_dates import D
from resource_opt import require
from roll_bank import pinned


def verify():
    torch.set_num_threads(1)
    g = torch.Generator().manual_seed(61017)
    def rand(*shape):
        return torch.randn(*shape, generator=g, dtype=D)
    seq = .5*rand(13, 8, 16).clamp(-3., 3.)
    checks = {}
    for name in MODES:
        net = Conditional((name, "forward", 6101), [1.]*4)
        with torch.no_grad():
            net.contract.copy_(.52*rand(16, 2))
        carry = net.blank(seq[:, 0])
        states = []
        slopes = []
        for x in seq.unbind(1):
            m = torch.zeros_like(x, requires_grad=True)
            signal = net.signal(m, *carry[1:])[0]
            require(not signal.any(), "zero conditional increment")
            slopes.append(torch.autograd.grad(signal.sum(), m)[0])
            carry = net.frame(x, carry)
            states.append(carry)
        readouts = torch.stack([s[0] for s in states], 1).detach()
        recovery = float(abs(net.recover(readouts)[0]-seq).max())
        gain = torch.stack(slopes)
        error = float(abs(gain-1.).max())
        require(abs(gain[0]-1.).max() < 1.e-12 and gain.min() > 0. and
                (name == "difference" or error < 1.e-12), "normalizer")
        restored = tuple(v.detach().clone() for v in states[4])
        require(torch.equal(net.dynamics(seq[:, 5:], restored)[0], readouts[:, -1]), "chunking")
        w, dx, dp = rand(13, 16), rand(*seq.shape), rand(16, 2)
        x = seq.clone().requires_grad_()
        u, v = torch.autograd.grad((net.dynamics(x, None)[0]*w).sum(), (x, net.contract))
        grad = (dx*u).sum()+(dp*v).sum()
        with torch.no_grad():
            original = net.contract.clone()
            def at(t):
                net.contract.copy_(original+t*dp)
                return (net.dynamics(seq+t*dx, None)[0]*w).sum()
            e = 1.e-6
            diff = float(abs((at(e)-at(-e))/(2.*e)-grad))
            net.contract.copy_(original)
        require(diff < 1.e-6 and recovery < 1.e-10, "differential")
        checks[name] = dict(slope_error=error, inverse=recovery, gradient=diff,
                            lower=float(gain.min()), upper=float(gain.max()))
    return dict(models=checks, pinned=pinned(), sources={k: digest(k) for k in (
        "conditional_roll.py", "roll_bank.py", "test_conditional_roll.py")})


if __name__ == "__main__":
    print(dump(Path("conditional-derivative.json"), verify()))
