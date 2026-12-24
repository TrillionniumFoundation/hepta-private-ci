"""Four-state replay and explicit copy control. Old and new values share one address."""

import argparse
from hashlib import sha256
from time import process_time as cpu
import numpy as np
import torch
from av_bipolar import AVBipolarMemory
from roll_mass import issue, hold, read
import roll_channel as ch
from roll_decision import save
import roll_switch as sw


def interval(pop):
    # Containment at a checkpoint, in addition to the induction proof for the protocol.
    b, u, v, _ = pop.state.reshape(4, *pop.mass.shape)
    keep = (b[..., 1::2] >= 0.25) & (u[..., 1::2] >= 0.12) & (v[..., 1::2] >= 0.12)
    low = (b[..., ::2] <= -0.22) & (u[..., ::2] <= 0.004) & (v[..., ::2] <= 0.004)
    assert keep.all() and low.all()
    return [float(b[..., 1::2].min()), float(b[..., ::2].max())]


@torch.no_grad()
def replay(dtype, power):
    raw, g, _, t = ch.material()
    src = [torch.tensor(z[168:][g > 1]) for z in raw]
    t = t[:, g > 1]
    old, new = sw.payload(t.shape[1])
    goal = torch.from_numpy(t @ new) > 0
    net = AVBipolarMemory().to(dtype)
    p = torch.cat([net.route(*src, direction=d, power=power) for d in sw.DIRECTIONS])
    a, b = [torch.from_numpy(z).to(p).flatten(0, 1) for z in (old, new)]
    noise = np.random.default_rng(3648).uniform(-0.2, 0.2, (4104, *new.shape))
    obs = torch.from_numpy(noise).movedim(0, 2).flatten(0, 1).to(p)
    begin = cpu()
    copy = p @ ((b + 1) / 2)
    copy_s = cpu() - begin
    start = cpu()
    pop = issue(p, b, obs[:, :8], old=a)
    err = float((pop.mass.sum(-1) - 1).abs().max())
    report = {}
    at = 0
    for delay in (0, 64, 512, 4096):
        while at < delay:
            n = min(64, delay - at)
            pop = hold(pop, obs[:, 8 + at : 8 + at + n])
            at += n
        now = cpu() - start
        y = read(pop)
        lim = interval(pop)
        diff = float(abs(copy - y).max())
        assert diff < (1e-12 if dtype == torch.float64 else 2e-6)
        hit = (y > 0.5).reshape_as(goal)
        raw_sign = (copy > 0.5).reshape_as(goal)
        near = int(((copy - 0.5).abs() <= 2e-6).sum())
        changed = int((hit != raw_sign).sum())
        assert changed <= near
        digest = sha256(hit.numpy().tobytes()).hexdigest()
        row = dict(
            digest=digest,
            seconds=now,
            error=diff,
            lim=lim,
            near=near,
            changed=changed,
            hits=(hit == goal).all(-1).sum(-1).tolist(),
            bits=(hit == goal).sum((-1, -2)).tolist(),
            copied=(raw_sign == goal).all(-1).sum(-1).tolist(),
        )
        report[str(delay)] = row
        print(
            dtype,
            power,
            delay,
            sum(sum(v) for v in row["hits"]),
            near,
            changed,
            diff,
            lim,
            now,
            flush=True,
        )
    return dict(
        rows=report, copy_seconds=copy_s, mass_error=err, words=pop.mass.numel() + pop.state.numel()
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("bits", type=int, choices=(32, 64))
    p.add_argument("power", type=int, choices=(1, 64))
    a = p.parse_args()
    torch.set_num_threads(1)
    save(f"mass_av_{a.bits}_{a.power}", replay(getattr(torch, "float" + str(a.bits)), a.power))
