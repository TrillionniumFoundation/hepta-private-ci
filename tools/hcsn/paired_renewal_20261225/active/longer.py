"""Hold the recurrent transport fixed while checking age and price interactions at 3x steps."""

import json
import torch
from torch import nn
from torch.nn import functional as F
from pathlib import Path
from paired import RHO, speed
import maturity as base

DIGEST = "a911e7ac159a572bfe3146569d479d766461bfbb16ae90100efa5344927160cc"
TRIALS = [811, 929, 1051, 1181]
ARMS = [
    "hybrid",
    "cross",
    "sigcross",
    "sighybrid",
    "young",
    "gru",
    "attention",
    "recency",
    "local",
]
MAPPING = {
    "local": "pair",
    "recency": "attention",
    "sighybrid": "hybrid",
    "young": "hybrid",
}


class Variant(base.Cohorts):
    def __init__(self, arm):
        if arm == "local":
            nn.Module.__init__(self)
            self.input = nn.Embedding(128, 28)
            self.body = nn.Sequential(nn.Linear(112, 90), nn.GELU(), nn.LayerNorm(90))
            self.head = nn.Linear(90, 128)
        else:
            super().__init__(MAPPING.get(arm, arm))
            if arm == "recency":
                t = torch.arange(64)
                bias = torch.tensor([0.0, 0.125, 0.5, 2.0])[:, None, None] * (
                    t[None, :] - t[:, None]
                )
                self.register_buffer(
                    "lag_bias", bias.masked_fill(self.mask, float("-inf"))
                )
        self.arm = arm

    def features(self, x):
        if self.arm == "local":
            s = F.pad(self.input(x), (0, 0, 3, 0))
            return self.body(
                torch.cat([s[:, 3 - j : 3 - j + x.size(1)] for j in range(4)], -1)
            )
        if self.arm == "recency":
            h = self.input(x) + self.pos
            m = self.model
            a = m.self_attn
            qkv = F.linear(h, a.in_proj_weight, a.in_proj_bias)
            q, k, v = qkv.view(len(x), 64, 3, 4, 8).permute(2, 0, 3, 1, 4).unbind(0)
            context = F.scaled_dot_product_attention(
                q, k, v, attn_mask=self.lag_bias[None]
            )
            p = m.norm1(h + a.out_proj(context.transpose(1, 2).reshape(h.shape)))
            return m.norm2(p + m.linear2(m.activation(m.linear1(p))))
        return super().features(x)

    def wires(self, x):
        if self.arm == "young":
            v = speed(x, self.table)
            d = 2 * v - 1
            a = (RHO / torch.pi) * torch.sin(2 * torch.pi * v)
            return base.receiver(self.filter @ torch.cat((d + a, d - a), -1), "hybrid")
        if self.arm == "sighybrid":
            v = speed(x, self.table, "sigmoid")
            return base.receiver(base.packet(v, "hybrid", self.filter), "hybrid")
        return super().wires(x)


def run_long(prefix, passage, device, steps=900, seeds=TRIALS, interval=100):
    cls, old = base.Cohorts, base.HELD
    base.Cohorts, base.HELD = Variant, DIGEST
    try:
        out = base.study(prefix, passage, device, steps, interval, seeds, ARMS)
        Path("longer_" + device + ".json").write_text(
            json.dumps(out, allow_nan=False, separators=(",", ":")) + "\n"
        )
        return out
    finally:
        base.Cohorts, base.HELD = cls, old


def checks():
    torch.set_num_threads(1)
    torch.manual_seed(612)
    sample = torch.randint(128, (8, 64))
    report = {}
    for arm in ARMS:
        model = Variant(arm)
        n = sum(q.numel() for q in model.parameters())
        a = model(sample)
        b = model(sample.roll(1, 1))
        if not 25000 <= n <= 25600 or not torch.isfinite(a).all() or torch.equal(a, b):
            raise ArithmeticError(arm)
        err, effect = base.original.causal(model, (sample, sample))
        with torch.no_grad():
            drift = (a - model(sample)).abs().max().item()
        if drift > 1e-5:
            raise ArithmeticError((arm, drift))
        if arm == "recency":
            obj = Variant("attention")
            missing, unexp = obj.load_state_dict(model.state_dict(), strict=False)
            assert not missing and unexp == ["lag_bias"]
            model.lag_bias = model.lag_bias.masked_fill(~model.mask, 0.0)
            align = (model(sample) - obj(sample)).abs().max().item()
            assert align < 1.0e-5
            report["zero_bias_error"] = align
        F.cross_entropy(a.flatten(0, 1), sample.flatten()).backward()
        assert all(
            q.grad is not None and torch.isfinite(q.grad).all()
            for q in model.parameters()
        )
        report[arm] = [n, err, effect, drift]
    return report


if __name__ == "__main__":
    print(json.dumps(checks(), allow_nan=False, indent=1))
