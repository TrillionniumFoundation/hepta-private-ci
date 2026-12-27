"""Paired kinetic checks on raw readouts, state carry, derivatives and bounded inversion."""
from pathlib import Path
import numpy as np
import torch

from av_data import digest, dump
from joint_dates import D, Generator
from resource_opt import require
from roll_bank import BODIES, Reissue, cell, pinned


def verify():
    torch.set_num_threads(1)
    g = torch.Generator().manual_seed(51337)
    def rand(*shape):
        return torch.randn(*shape, generator=g, dtype=D)
    x = .68*rand(23, 8, 16).clamp(-3., 3.)
    rows = {}
    for body in BODIES:
        model = Reissue((body, "forward", 6101), [1.]*4)
        z = torch.zeros_like(x[:, 0]).requires_grad_()
        first = model.frame(z, model.blank(z))[0]
        slope = torch.autograd.grad(first.sum(), z)[0]
        gain = float(abs(slope-.5).max())
        if body == "leak":
            ref = Generator(("leak", "forward", "ridge", 6101), [1.]*4)
            error = float(abs(model.dynamics(x, None)[0]-ref.dynamics(x, None)[0]).max().detach())
        else:
            mode = "roll" if body == "half" else body
            path, final = cell.run(x, mode=mode)
            h, state = model.dynamics(x, None)
            error = float(abs(torch.stack(state[1:])-final).max().detach())
            target = (1.-model.mixture)*x.tanh()+model.mixture*path/model.slope
            h0 = 0.
            for col in target.unbind(1):
                h0 = .5*(h0+col)
            error = max(error, float(abs(h0-h).max().detach()))
        with torch.no_grad():
            model.contract.copy_(.57*rand(16, 2))
        carry = model.blank(x[:, 0])
        states = []
        for obs in x.unbind(1):
            carry = model.frame(obs, carry)
            states.append(carry)
        full = torch.stack([v[0] for v in states], 1)
        recovered, inv = model.recover(full)
        inversion = max(float(abs(x-recovered).max()), float(abs(torch.stack(inv).detach()-
                        torch.stack(carry).detach()).max()))
        partial = model.recover(full[:, 3:], states[2])[0]
        inversion = max(inversion, float(abs(partial-x[:, 3:]).max()))
        middle = model.dynamics(x[:, :3], None)[1]
        saved = torch.stack(middle) if isinstance(middle, tuple) else middle
        # Simulate a full-precision checkpoint roundtrip through a fresh byte buffer.
        fresh = torch.frombuffer(bytearray(saved.detach().numpy().tobytes()), dtype=D).reshape_as(saved)
        restored = fresh if body == "leak" else fresh.unbind()
        split = model.dynamics(x[:, 3:], restored)[0]
        require(torch.equal(split, full[:, -1]), "split restart")
        try:
            model.recover(torch.full_like(full, 10.))
        except ValueError:
            pass
        else:
            raise ValueError("invalid inverse")
        direction, jump, w = rand(*x.shape), rand(16, 2), rand(*x[:, 0].shape)
        x.requires_grad_()
        y = (w*model.dynamics(x, None)[0]).sum()
        grad = torch.autograd.grad(y, (x, model.contract))
        actual = (direction*grad[0]).sum()+(jump*grad[1]).sum()
        original = model.contract.detach().clone()
        x = x.detach()
        with torch.no_grad():
            def at(delta):
                model.contract.copy_(original+delta*jump)
                return (w*model.dynamics(x+delta*direction, None)[0]).sum()
            eps = 1.e-6
            finite = (at(eps)-at(-eps))/(2.*eps)
            model.contract.copy_(original)
        diff = float(abs(finite-actual))
        require(gain < 1.e-11 and error < 1.e-11 and inversion < 1.e-10 and diff < 2.e-6,
                "reissue accuracy")
        rows[body] = dict(slope=model.slope, initial=gain, reference=error, inverse=inversion,
                          gradient=diff, restored=True, rejected=True)
    return dict(checks=rows, pinned=pinned(), sources={k: digest(k) for k in (
        "roll_bank.py", "test_roll_bank.py", "condition.py", "joint_dates.py")})


if __name__ == "__main__":
    result = verify()
    print(result["checks"])
    dump(Path("roll-derivative.json"), result)
