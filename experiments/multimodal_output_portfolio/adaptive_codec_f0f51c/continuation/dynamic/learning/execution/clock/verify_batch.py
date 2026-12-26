"""Reconcile installed budgets and moment identities from aggregate receipts."""

import math
from statistics import mean

import collect as c

HERE = c.HERE


def check(panel):
    if not __debug__:
        raise RuntimeError("enable assertions")
    base = HERE.parents[1]
    anchors = c.read(base / f"delivered_{panel}_v1.json")
    r = c.read(HERE / f"risk_{panel}_v1.json")
    for name, digest in r["version"].items():
        folder = (
            base
            if name in {"selections_v1.json", f"delivered_{panel}_v1.json"}
            else HERE.parent
            if name == "pace.py"
            else HERE
        )
        assert c.digest(folder / name) == digest
    assert r["short"] == 44 and 0 <= r["iid"] < 1e-14 and r["stage"] == panel
    groups = c.read(c.REF)["classes"]
    table = {n: v for v in groups for n in v["roots"]}
    rows = r["data"]
    assert set(rows) == {f"{s}{a}" for s in (17, 71, 131) for a in ("HP", "HS", "FP")}
    for name, data in rows.items():
        H = data["roots"]
        assert len(H) == 4 and sum(t["n"] for t in H) == anchors["requests"]
        assert abs(sum(t["mass"] for t in H) - 1) < 1e-13
        for i, t in enumerate(H):
            installed = table[f"{name}-{i}"]
            p, g = installed["first"], installed["second"]
            d = math.gcd(p, g, 2**32)
            assert [x * d for x in t["counts"]] == [2**32 - p, p - g, g]
            u = t["G"]
            assert u < 0.5 and abs(u * (1 - u) - t["ideal"]) < 1e-15
            for a in ("clock", "iid"):
                row = t[a]
                v, w = row["inner_variance"], row["outer_variance"]
                assert (
                    v >= 0
                    and w >= 0
                    and abs((1 - 2 * u + v) * v + w - row["gap"]) < 1e-17
                )
                assert abs(t["ideal"] - row["mean"] - row["gap"]) < 1e-15
        assert abs(data["J"] - anchors["individual"][name]["J"]) < 2e-13
        for a in ("clock", "iid"):
            assert (
                abs(sum(t["mass"] * t[a]["gap"] for t in H) - data["loss"][a]) < 1e-15
            )
            assert (
                abs(
                    sum(t["mass"] * t[a]["mean"] for t in H)
                    + data["loss"][a]
                    - data["J"]
                )
                < 1e-14
            )
    print(
        panel,
        sum(t["loss"]["clock"] < t["loss"]["iid"] for t in rows.values()),
        mean(t["J"] for t in rows.values()),
        [mean(t["loss"][k] for t in rows.values()) for k in ("clock", "iid")],
    )


if __name__ == "__main__":
    c.check(c.read(c.LOCK))
    for panel in ("ieo", "rav"):
        check(panel)
