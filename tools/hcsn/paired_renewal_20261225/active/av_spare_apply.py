"""Apply exactly fourteen frozen training recipes to unused XX clips, without labels."""

import sys
from pathlib import Path
from hashlib import sha256
import torch
import numpy as np
from av import VIEWS
from av_group import ENCODERS, Fixed, center, transform, load, save
from relation_results import read, check
from soft_record import encode
from vocab_model import timer, digest
from av_spare_media import PINS


def normalize(s, meta):
    assert meta["helpers"] == PINS
    assert meta["commit"] == read("../av_results.json")["inputs"]["commit"]
    with (
        np.load(s / "decoded" / "panel.npz", allow_pickle=False) as a,
        np.load(s / "decoded" / "spare.npz", allow_pickle=False) as b,
    ):
        assert (
            set(b.files) == set(meta["digests"]) == set(VIEWS) | {"position", "length"}
        )
        for k, v in meta["digests"].items():
            assert sha256(b[k].tobytes()).hexdigest() == v
        feat = []
        for k, width in VIEWS.items():
            raw = a[k][a["group"] == 0].astype("float64")
            sd = raw.std((0, 1))
            x = b[k].astype("float64") - raw.mean((0, 1))
            z = np.divide(x, sd, out=np.zeros_like(x), where=sd > 1e-5)
            feat.append(z.clip(-5, 5) * np.sqrt(34 / width))
        return torch.from_numpy(np.concatenate(feat, -1)).float(), b["position"]


@torch.no_grad()
def run(s, out):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    (x, y), (xv, yv), _ = load(s)
    meta = read("av_spare_meta.json")
    data, position = normalize(s, meta)
    assert data.shape == (meta["n"], 8, 136)
    inputs = [
        "AV_DISJOINT_PLAN.md",
        "av_spare_meta.json",
        "av_spare_media.py",
        "av_group.py",
        "av_spare_apply.py",
        "av_group_results.json",
        *[f"av_cohort_{k}.json" for k in ENCODERS],
    ]
    check(read("av_group_results.json")["files"])
    fixed = dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in inputs},
        data=digest(data),
        position=encode(position),
    )
    ab = center()
    methods = {}
    for k in ENCODERS:
        old = read(f"av_cohort_{k}.json")
        check(old["spec"]["source"])
        assert old["spec"]["training"] == digest(x) and old["spec"][
            "validation"
        ] == digest(xv)
        assert list(ab) == old["spec"]["ab"]
        clock = {}
        with timer(clock, "encode"):
            u = transform(k, data, ab)
        tx = transform(k, x, ab)
        tv = transform(k, xv, ab)
        for group in [False, True]:
            label = k + ("_group" if group else "_plain")
            ref = old["results"][label]["fit"]
            model = Fixed(tx)
            info = model.fit(tx, y, tv, yv, group)
            assert info == ref, label
            with timer(clock, "predict"):
                prediction = model.predict(u).argmax(1)
            methods[label] = dict(
                encode=clock["encode"],
                predict=clock["predict"],
                weight=info["weights"],
                output=encode(prediction.numpy().astype("u1")),
            )
        print(k, len(u), flush=True)
    assert len(methods) == 14
    save(out, dict(fixed=fixed, methods=methods))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
