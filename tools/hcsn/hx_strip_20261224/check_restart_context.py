"""Reconstruct validation choices, aligned context metrics and paired losses over the same blocks."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from restart_context_package import build as context
from restart_decouple_package import build as tempo
import restart_decouple as edit
from restart_grid import GRID
import restart_online as m

KINDS = "lifshift tshift ztshift zshift rope gru".split()


def stats(row, t):
    a = np.asarray(row["blocks"])
    assert len(a) == 108 and a.min() > 0 and abs(a.mean() - row["bits"]) < 1e-11
    assert len(bytes.fromhex(row["pred"])) == 32 and 0 < row["right"] < row["n"] == 108 * 1024
    if "first" in row:
        if t > 64:
            assert abs((64 * row["first"] + (t - 64) * row["tail"]) / t - row["bits"]) < 1.0e-10
        else:
            assert row["tail"] is None and abs(row["first"] - row["bits"]) < 1e-10


def weights(row):
    assert len(row["curve"]) == len(GRID)
    assert row["choice"] == GRID[int(np.argmin(row["curve"]))]
    assert min(row["curve"]) > 0


def fullcase(row):
    weights(row)
    assert max(row["seconds"]) >= min(row["seconds"]) > 0
    assert row["normal"] < 1.0e-11
    for k in ("base", "online"):
        stats(row[k], row["t"])


def load():
    assert (
        sha256(context().encode()).hexdigest()
        == "08d72322fd5acf24fb0f1733b64d22dde84df447905a836366352f3e42fe4559"
    )
    assert (
        sha256(tempo().encode()).hexdigest()
        == "f773c7c94e1fa66b31cad769e02c094e47e21a8bd6543bd4fbd3c161c7189eb1"
    )
    raw = Path("tempo_t4.json").read_bytes()
    assert (
        len(raw) == 381981
        and raw[-1:] == b"\n"
        and sha256(raw[:-1]).hexdigest()
        == "2ad7a2375b8aafae7affd172b4ada861d2bed8dde59756cadc800d6c1e80e778"
    )
    gpu = json.loads(raw)
    cpu = json.loads(Path("context_cpu_409.json").read_text())
    assert gpu["device"] == "Tesla T4" and cpu["device"] == "cpu"
    assert gpu["warm"] > 0 and gpu["compile"] > 0
    for r, seeds in ((cpu, [409]), (gpu, [409, 557, 683])):
        assert r["lengths"] == [3485, 432, 432] and r["source"] == m.HOME["tiny"][1]
        assert max(r["check"].values()) < 0.0004 and r["lif"] < 1.0e-4
        assert sorted((a["kind"], a["seed"]) for a in r["results"]) == sorted(
            (k, b) for k in KINDS for b in seeds
        )
        for z in r["results"]:
            assert z["parameters"] == {"gru": 29521, "rope": 29697}.get(z["kind"], 29537)
            assert len(z["checks"]) == 5 and max(z["checks"]) < 1.0e-4
            assert len(z["history"]) == 4
            assert z["pick"] == int(np.argmin([h["valid"] for h in z["history"]]))
            assert z["seconds"] >= z["history"][-1]["time"] > 0
            assert [a["t"] for a in z["scores"]] == [64, 256, 1024]
            for a in z["scores"]:
                fullcase(a)
            assert abs(z["history"][z["pick"]]["valid"] - z["scores"][1]["curve"][-1]) < 1.0e-7
            if r is cpu:
                continue
            extra = z["extra"]
            assert [a["t"] for a in extra] == (
                [64, 256, 1024] if z["kind"] == "rope" else [64, 256]
            )
            for i, a in enumerate(extra[:2]):
                weights(a)
                stats(a["online"], 1024)
                assert abs(a["base"] - z["scores"][i]["base"]["bits"]) < 1.0e-7
                assert abs(a["curve"][-1] - z["scores"][i]["curve"][-1]) < 1.0e-7
            if len(extra) > 2:
                fullcase(extra[2])
                assert max(extra[2]["prefix"], extra[2]["isolation"]) < 1e-4
    ref = json.loads(Path("decouple.json").read_text())
    a = ref["setup"]
    assert a["scale"] == m.table.SCALES[np.argmin(a["curve"])] and a["size"] == 4 * 29521
    assert a["train"] == 3485 * 256
    for r in ref["results"]:
        weights(r)
        for k in ("base", "online"):
            stats(r[k], 1024)
    assert ref["count_sha"] == gpu["counts"][-1]["digest"][-1]
    for a, b in zip(gpu["counts"], cpu["counts"], strict=True):
        for k in ("t", "total_bytes", "digest", "sums"):
            assert a[k] == b[k]
        assert a["total_bytes"] == 108 * 1024 * 8 * 65 * 2
    return gpu, ref


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    args = parser.parse_args()
    gpu, table = load()

    def panel(k):
        return sorted([r for r in gpu["results"] if r["kind"] == k], key=lambda a: a["seed"])

    primary = np.array([r["extra"][1]["online"]["blocks"] for r in panel("zshift")])
    for k in KINDS:
        rows = panel(k)
        a = np.array([r["extra"][1]["online"]["blocks"] for r in rows])
        d = primary - a
        block = d.mean(0)
        print(
            k,
            "mean",
            round(a.mean(), 6),
            "paired",
            d.mean(1).round(6),
            "blocks",
            int((block < 0).sum()),
            "block_se",
            float(block.std(ddof=1) / np.sqrt(108)),
        )
    if args.root:
        _, parts = m.load(args.root, "tiny")
        for rec in gpu["counts"]:
            for subset, h, n in zip(parts[1:], rec["digest"], rec["sums"], strict=True):
                x, y = edit.split(subset, rec["t"])
                c, _ = m.counts(x, 65)
                assert int(c.sum()) == n and m.digest(c.astype("<i2").tobytes()) == h
        new = edit.run(args.root)
        assert new["setup"]["sha"] == table["setup"]["sha"]
        for a, b in zip(new["results"], table["results"], strict=True):
            assert a["choice"] == b["choice"] and a["online"]["pred"] == b["online"]["pred"]
            assert np.max(abs(np.asarray(a["curve"]) - b["curve"])) < 1e-9
            for k in ("base", "online"):
                assert np.max(abs(np.asarray(a[k]["blocks"]) - b[k]["blocks"])) < 1e-9


if __name__ == "__main__":
    main()
