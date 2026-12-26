"""Replay the frozen teachers. Export distinct fitting observations and audit-only states."""

from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import sys, json, torch
from shd_reversible import inputs
from hit_label import SEEDS, lookup, table
from renewal_learn import trial
from renewal_speech import Encoder, axes, motion, sources
from renewal_native import build, Walk, reprice
from renewal_join import nodes, joined
from orbit_write import scale
from vocab_model import timer, digest
from relation_results import read
from hit_scale import quote
from soft_record import decode


def drive(z, co, shared=False):
    r = (joined if shared else table)(0.75 * z, co)
    return Walk.apply(motion(r), True)


def train(seed, shared, data, p, co):
    models = {}

    class Trained(Encoder):
        def __init__(self, *args):
            super().__init__(*args)
            models["enc"] = self

        def forward(self, x):
            return reprice(drive(x @ self.proj + self.bias, self.co, shared)).flatten(1)

    class Head(torch.nn.Linear):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            models["head"] = self

    shim = SimpleNamespace(Linear=Head, init=torch.nn.init, utils=torch.nn.utils)
    with patch("renewal_learn.Encoder", Trained), patch("renewal_learn.nn", shim):
        row = trial("renew", seed, data, p, co, False)
    return row, models["enc"], models["head"]


def save(d, f):
    with f.open("xb") as stream:
        torch.save(d, stream)


def run(path, folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=False)
    torch.set_num_threads(1)
    data = inputs(path)
    common = {}
    with timer(common, "pca"):
        p = axes(*data[0], "pca")
    with timer(common, "table"):
        co = lookup().double()
        alt = nodes()
    with timer(common, "build"):
        build()
    _ = torch.optim.AdamW([torch.zeros(1, requires_grad=True)])
    prior = read("renewal_replay.json")
    assert digest(p) == prior["p"]
    assert len(prior["rows"]) == 3
    x = data[0][0][:64]
    rows = []
    for shared in (False, True):
        for seed, old in zip(SEEDS, prior["rows"], strict=True):
            print(seed, shared, file=sys.stderr, flush=True)
            row, enc, head = train(seed, shared, data, p, alt if shared else co)
            assert row["seed"] == old["seed"] and row["exposures"] == old["exposures"]
            row["shared"] = shared
            row["changed"] = [
                int((decode(row[k]["pred"]) != decode(old[k]["pred"])).sum())
                for k in ("valid", "test")
            ]
            if not shared:
                assert row["weights"] == old["weights"] and not any(row["changed"])
                with torch.no_grad(), timer(row["seconds"], "observation"):
                    values = drive(x @ enc.proj + enc.bias, co)
                    price = quote((values + 54) / 63)
                row["prices"] = digest(price)
                row["inputs"] = digest(x)
                save(dict(x=x.clone(), price=price), folder / f"input{seed}.pt")
                state = dict(
                    p=enc.proj.detach(),
                    b=enc.bias.detach(),
                    W=head.weight.detach(),
                    h=head.bias.detach(),
                )
                save(state, folder / f"audit{seed}.pt")
                if seed == SEEDS[0]:
                    with torch.no_grad():
                        z = torch.cat(
                            [
                                reprice(drive(a @ p, co)).flatten(1)
                                for a in data[0][0].split(128)
                            ]
                        )
                        assert digest(z) == old["train_features"]
                        _, m, s = scale(z)
                    save(dict(p=p, mean=m, sd=s), folder / "common.pt")
            rows.append(row)
    return dict(
        source=sources(
            "renewal_teacher.py",
            "RENEWAL_WRITE_PLAN.md",
            "renewal_replay.json",
            "renewal_learn.py",
            "renewal_join.py",
            "renewal_native.py",
            "renewal_system.c",
            "orbit_write.py",
        ),
        torch=str(torch.__version__),
        common=common,
        p=digest(p),
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(sys.argv[1], sys.argv[2]), allow_nan=False, separators=(",", ":")
        )
    )
