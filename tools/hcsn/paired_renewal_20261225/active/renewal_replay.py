"""Repeat seeded full fits with the native adjoint substituted only at the encoder call."""

import sys, json, torch, subprocess
from unittest.mock import patch
from shd_reversible import inputs
from hit_label import lookup, SEEDS
from vocab_model import timer, digest
from renewal_speech import axes, sources, Encoder
from renewal_native import build, native_feature, FLAGS
from renewal_learn import trial


class Fast(Encoder):
    def forward(self, x):
        if self.arm != "renew":
            raise ValueError("expected renewable")
        return native_feature(x @ self.proj + self.bias, self.co, True).flatten(1)


def run(path):
    torch.set_num_threads(1)
    data = inputs(path)
    common = {}
    with timer(common, "pca"):
        p = axes(*data[0], "pca")
    with timer(common, "table"):
        co = lookup().double()
    with timer(common, "build"):
        build()
    _ = torch.optim.AdamW([torch.zeros(1, requires_grad=True)])
    rows = []
    with patch("renewal_learn.Encoder", Fast):
        for seed in SEEDS:
            row = trial("renew", seed, data, p, co, False)
            rows.append(row)
            print(
                seed,
                row["test"]["held"],
                row["seconds"]["learn"],
                file=sys.stderr,
                flush=True,
            )
    return dict(
        source=sources(
            "renewal_native.py",
            "renewal_system.c",
            "renewal_learn.py",
            "orbit_write.py",
            "renewal_replay.py",
            "RENEWAL_FAST_PLAN.md",
        ),
        version=str(torch.__version__),
        cc=subprocess.check_output(["cc", "--version"], text=True).splitlines()[0],
        flags=FLAGS,
        common=common,
        p=digest(p),
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")))
