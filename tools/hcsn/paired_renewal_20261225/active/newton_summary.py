"""Count VJP agreement and report paired CPU and elapsed costs in each rotation."""

import json
from statistics import median
from relation_results import check, read


def run():
    d = read("quote_newton_check.json")
    check(d["fixed"]["sources"])
    assert d["dense"]["cases"] == 2130048 and max(d["dense"]["rate"]) < 1e-10
    groups = {}
    for n in [1, 4, 16, 64]:
        grid = d["dense"]["grid"][str(n)]
        assert max(grid["maximum"]) < 1e-9
        rows = [r["arms"] for r in d["trials"] if r["depth"] == n]
        assert len(rows) == 4 and len({next(iter(r)) for r in rows}) == 4
        groups[n] = {}
        for method in ["standard", "bisect", "implicit", "explicit"]:

            def cost(index, arm, stat="cpu", which="back"):
                return rows[index][arm]["times"][which][stat]

            e = max(max(t[method]["error"]) for t in rows)
            assert e < 1e-9
            groups[n][method] = dict(
                peak_error=e,
                bytes=max(t[method]["storage"]["bytes"] for t in rows),
                forward=median(cost(j, method, which="forward") for j in range(4)),
                cpu=median(cost(j, method) for j in range(4)),
                wall=median(cost(j, method, "wall") for j in range(4)),
                speed_vs_standard=median(
                    cost(j, "standard") / cost(j, method) for j in range(4)
                ),
                speed_vs_bisection=median(
                    cost(j, "bisect") / cost(j, method) for j in range(4)
                ),
            )
    return groups


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
