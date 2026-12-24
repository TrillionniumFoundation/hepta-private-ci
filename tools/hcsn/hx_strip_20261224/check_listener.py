"""Verify the three portable classifiers, the head-only edit, and precision diagnostics."""

from hashlib import sha256
import json
import tempfile
from pathlib import Path

import numpy as np
import torch
from listener import Listener, HERE, load_front
from progress_clock import convert

HASHES = {
    "export_listener.py": "bd9b27fa77b07796e9916582ade1e41f852e99f61cc2dc5eeece3c0076096961",
    "listener.py": "eae0435ed2062b7e7f45036679b82a4ebe6ee368e825e14d8add41020f4d5bad",
    "listener_precision.py": "aab9b96da3c474afd1ad37af0e5239b833f65c6da1486f1f52a47c74d2b23aa1",
    "play_listener.py": "6b04155b66ad9b9e38e055757d175b569f005508b6e8af2bc94cac2b765db825",
    "listen_bp.json": "caa89a3497116a58073e4e744ba4757ce6460ca38a2c7dc97486f4d710cf9ffc",
    "listen_front.json": "e19729af44fedf4f0626ca4ca465930dd3f3ff07532cc3ea3fdd43cc621dcb81",
    "listen_lda.json": "767585c501a90dd5826cab5c9503c44ecf401c82bedee572f6befa536b023c9d",
    "listen_live.json": "372f034444f48499f14b031fc440063b03fbfa2b116fc7a4bf0d6db92f0a15d8",
    "listen_order.json": "9b29b5a9cd7e3ad3c49df09822d88c98632c3f972a2fdbe2ed36d2e86b1a32fe",
    "listen_ridge.json": "ab61303fbcfe15949be7a3e749b7f0a635db442d0023d86c8f0c6a4ec9eaf13a",
    "listen_wide.json": "20a0630efae67e538df87390c021997e8a64f268c74275eb97558635a3b3e847",
}


def data(file):
    return json.loads((HERE / (file + ".json")).read_bytes())


def validate():
    torch.set_num_threads(1)
    for name, key in HASHES.items():
        assert sha256((HERE / name).read_bytes()).hexdigest() == key
    W, center, scale = load_front()
    assert sha256(W.tobytes()).hexdigest() == data("progress_clock")["bands"]["hash"]
    raw = data("listen_front")
    raw["arrays"]["clock"]["bytes"] = "AAAA"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "listen_front.json").write_text(json.dumps(raw))
        try:
            load_front(Path(d))
        except ValueError:
            pass
        else:
            raise AssertionError("accepted an inconsistent clock")
    old = data("vtest_a")[0]
    a, b = data("listen_live"), data("listen_wide")
    compare = data("listen_order")
    synthetic = np.random.default_rng(94).poisson(0.4, (3, 140, 70)).astype("u2")
    synthetic[1] = 0
    frames = convert(synthetic, W)[0]
    inp = (torch.from_numpy(frames).double().log1p() - center) / scale
    for tag, src in (("ridge", old["original"]), ("lda", old["selected"]), ("bp", old["bp"][-1])):
        listener = Listener(tag)
        assert sum(p.numel() for p in listener.net.parameters()) == 6260
        assert listener.net.head.weight.dtype == torch.double
        if tag == "ridge":
            saved = dict(listener.net.named_parameters())
        if tag == "lda":
            for n, t in listener.net.named_parameters():
                assert torch.equal(t, saved[n]) != n.startswith("head.")
        sessions = [listener.start() for _ in synthetic]
        for j in range(140):
            values = [session.push(x[j]) for session, x in zip(sessions, synthetic, strict=True)]
            if j < 139:
                assert all(v is None for v in values)
        streamed = torch.cat(values)
        torch.testing.assert_close(listener.net(inp), streamed, atol=1e-8, rtol=1e-9)
        torch.testing.assert_close(listener(synthetic[0]), streamed[0], atol=1e-8, rtol=1e-9)
        for u in (a, b):
            r = u["results"][tag]
            assert r["n"] == 2264 and r["original"] == src["pred"] and r["changed"] == 0
            assert r["batch"] == r["pred"] and min(r["margin"], r["cpu"]) > 0
        v = b["results"][tag]
        assert v["pred"] == src["pred"] and v["correct"] == src["correct"] and v["error"] < 1e-8
        for k, r in compare[tag].items():
            assert r["changed"] == len(r["changed_margins"]) <= r["unseparated"]
            if k == "portable":
                assert r["pred"] == a["results"][tag]["pred"] and r["changed"] == int(tag == "lda")
            else:
                assert r["pred"] == src["pred"] and not r["changed"]
        print(tag, v["correct"], v["margin"], v["error"])
    for run in (a, b):
        for pair, r in run["transitions"].items():
            x, y = pair.split("_to_")
            assert r["fixed"] + r["lost"] <= r["revised"]
            assert (
                run["results"][y]["correct"] - run["results"][x]["correct"]
                == r["fixed"] - r["lost"]
            )


if __name__ == "__main__":
    validate()
