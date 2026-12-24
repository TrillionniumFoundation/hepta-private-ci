"""Review HIA source reproduction and step-by-step training digests without a compiler."""

from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from float_source import source
from fast_source import program


def verify():
    assert Path("mul_f32.hepta").read_text() == source()
    assert Path("mul_normal.hepta").read_text() == program()
    shared = None
    for name, digest in [
        ("hia_gradient", "e9347fc7d7968c45350d87659ef6712ae075cd8ef823ff79f8ba5777bf38e7ba"),
        ("normal_gradient", "dac666b4532dd4d8796a760851e484d11618d736dac76d389ff57c528de9693f"),
    ]:
        raw = Path(name + ".json").read_bytes()
        assert sha256(raw).hexdigest() == digest
        out = json.loads(raw)
        assert sum(v["n"] for v in out["cases"]) == 1299525
        assert out["vjp"] == dict(inputs=37 * 53 * 8, products=37 * 53 * 244)
        assert out["test"] == 450 and out["training"] == 1347
        rows = out["rows"]
        assert [r["seed"] for r in rows] == [11, 37, 83, 127, 211]
        summary = []
        for r in rows:
            assert r["steps"] == 108
            a, b = [r["models"][m] for m in ("native", "base")]
            assert a["products"] == 1347 * 18 * 24 * 2 * 244 and b["products"] == 0
            assert a["cpu"] > 0 and b["cpu"] > 0
            keys = ["trace", "scores", "correct"]
            assert [a[k] for k in keys] == [b[k] for k in keys]
            summary.append([a[k] for k in keys])
        pair = (summary, out["cases"], out["source"])
        if shared is None:
            shared = pair
        assert pair == shared
        cpu = [median(r["models"][m]["cpu"] for r in rows) for m in ("base", "native")]
        print(
            name,
            "calls, test %, CPU, ratio",
            sum(r["models"]["native"]["products"] for r in rows),
            sum(v[2] for v in summary) / 22.5,
            cpu,
            cpu[1] / cpu[0],
        )


if __name__ == "__main__":
    verify()
