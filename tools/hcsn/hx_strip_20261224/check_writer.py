"""Check candidate isolation, end-to-end training compatibility, and the stored views."""

import json
from pathlib import Path
from statistics import mean, median
import torch
from torch.nn.functional import cross_entropy

from program_flow import propose
from hepta_flow import HeptaContinuousSpiking


def test():
    torch.set_num_threads(1)
    torch.manual_seed(145)
    for n, d, k, w in [(35, 6, 4, 9), (19, 16, 3, 6)]:
        x = torch.randn(n, 8, d, dtype=torch.double)
        y = torch.arange(n) % k
        m = HeptaContinuousSpiking(d, k, w, dtype=torch.double)
        with torch.no_grad():
            m.contract_logit.normal_(std=0.4)
        initial = {name: p.clone() for name, p in m.state_dict().items()}
        after, f = propose(m, x, y, seed=7, chunk=11)
        assert f.write_error < 1e-11 and f.residual < 1e-10 and len(f.projections) == 2
        assert f.projections[0].rank == min(d, w)
        assert max(v.whiten_error for v in f.projections) < 1e-10
        again, _ = propose(m, x, y, seed=7, chunk=11)
        torch.testing.assert_close(after(x), again(x), rtol=0, atol=0)
        frozen, _ = propose(m, x, y, readout_only=True)
        assert all(
            torch.equal(u, v)
            for u, v in zip(frozen.blocks.parameters(), m.blocks.parameters(), strict=True)
        )
        assert torch.equal(m.contract_logit, after.contract_logit)
        for a, b in zip(m.parameters(), after.parameters(), strict=True):
            assert a.data_ptr() != b.data_ptr()
        opt = torch.optim.AdamW(after.parameters(), lr=0.001)
        before = after(x).detach()
        after.train()
        cross_entropy(after(x), y).backward()
        assert all(a.grad is not None and a.grad.isfinite().all() for a in after.parameters())
        opt.step()
        assert not torch.equal(before, after(x))
        for fail in [
            lambda: propose(m, x, y, ridge=0),
            lambda: propose(m, x, y + k),
            lambda: propose(m, x[:, :5], y),
            lambda: propose(m, x, torch.zeros_like(y)),
            lambda: propose(m, x * float("nan"), y),
        ]:
            try:
                fail()
            except ValueError:
                continue
            raise AssertionError("bad request accepted")
        assert m.training and all(torch.equal(initial[t], p) for t, p in m.state_dict().items())
    print("Two candidates, both aspect ratios, rollback, invalid inputs and later BP passed.")


def review():
    data = json.loads(Path("flow_write.json").read_text())
    assert set(data) == {"digits", "motion", "av"}
    for key, r in data.items():
        assert (
            r["samples"]
            == {
                "digits": dict(test=450),
                "motion": dict(test=2947),
                "av": dict(actor=684, script=226),
            }[key]
        )
        rows = r["experiments"]
        assert [(row["seed"], row["readout_only"]) for row in rows] == [
            (s, b) for s in [11, 37, 83, 127, 211] for b in [True, False]
        ]
        for row in rows:
            assert row["fit"]["residual"] < 1e-8 and row["fit"]["write_error"] < 1e-3
            assert len(row["fit"]["projections"]) == (0 if row["readout_only"] else 2)
            assert set(row["readouts"]) == {"message", "boundary", "call", "put", "first_passage"}
            assert set(row["masked"]) == ({"A", "I", "V", "T", "AV"} if key == "av" else set())
            for rec in [r["baseline"], *row["readouts"].values(), *row["masked"].values()]:
                assert len(bytes.fromhex(rec["pred"])) == 32
                assert rec["count"].keys() == r["samples"].keys()
                assert all(0 <= a <= r["samples"][k] for k, a in rec["count"].items())
        for group, n in r["samples"].items():
            print(key, group, "raw", 100 * r["baseline"]["count"][group] / n)
            for flag in (True, False):
                c = [t for t in rows if t["readout_only"] == flag]
                print(
                    "head only",
                    flag,
                    "cpu",
                    median(t["cpu"] for t in c),
                    {
                        v: round(mean(t[z][v]["count"][group] / n for t in c) * 100, 3)
                        for z in ("readouts", "masked")
                        for v in c[0][z]
                    },
                )


if __name__ == "__main__":
    test()
    review()
