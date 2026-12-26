"""Verify numerical receipts and cost table without loading PyTorch."""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "5fa53827222255565b2a0dcef29b9ade3ce5256b8f514d8a9d4a87017bf9e9a3"
RESULT = "0f4dbc72d04757f6fd0757e1f991e292eb8d92cb235886d72978857ee6ac23d9"


def run():
    if not __debug__:
        raise RuntimeError("enable assertions")
    assert hashlib.sha256((HERE / "four_choices.py").read_bytes()).hexdigest() == SOURCE
    for kind in ("cpu", "t4"):
        data = (HERE / (kind + "_v1.json")).read_bytes()
        if kind == "t4":
            assert hashlib.sha256(data).hexdigest() == RESULT
        d = json.loads(data)
        assert d["hardware"] == ("CPU" if kind == "cpu" else "Tesla T4")
        assert len(d["results"]) == 10
        for j, r in enumerate(d["results"]):
            assert r["ties"] == bool(j % 2) and r["seed"] == 58104 + j // 2
            assert r["options"] == (4, 8, 16, 16, 32)[j // 2]
            assert r["bits"] == (64 if j < 6 else 32)
            assert len(r["abs"]) == 3 and all(
                0 <= e < (2e-12 if j < 6 else 2e-5) for e in r["abs"]
            )
            dense, ordered = [r["cost"][k] for k in ("dense", "ordered")]
            if kind == "t4":
                assert 0 < ordered["extra_bytes"] < dense["extra_bytes"]
            print(
                kind,
                r["options"],
                r["bits"],
                r["ties"],
                round(dense["ms"] / ordered["ms"], 3),
            )


if __name__ == "__main__":
    run()
