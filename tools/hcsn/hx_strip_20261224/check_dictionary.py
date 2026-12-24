"""Confirm center budgets, measured changes, and reversible kernel edits."""

from check_holdout import verify
from review import read, require, rows, SEEDS


def run():
    original = {r["mode"]: r["fixed"] for r in rows("holdout") if "mode" in r}
    for v in read("dictionary"):
        n, d = v["shape"]
        mode = v["mode"]
        require(n == 1008 and v["baseline"]["pred"] == original[mode]["pred"])
        require([a["count"] for a in v["panel"]] == [48, 96, 192, 384, 768, 1008])
        for a in v["panel"]:
            count = a["count"]
            require(a["bytes_fp64"] == count * (d + 6) * 8)
            verify(a["refit"])
            if count < n:
                require(a["projected"]["max_error"] <= a["max_bound"] + 1e-8)
            else:
                require(a["refit"]["changed"] == 0 and a["refit"]["pred"] == v["baseline"]["pred"])
            for bits in (4, 8, 12, 16):
                b = a["int" + str(bits)]
                verify(b)
                require(b["bytes"] == count * (d * bits // 8 + 28))
                require(b["observed_vs_refit"] <= b["error_bound"] + 1e-9)
                require((b["changed"] == 0) == (b["pred"] == original[mode]["pred"]))
        print(
            mode,
            [
                (k, v["panel"][-1][k]["bytes"], v["panel"][-1][k]["changed"])
                for k in ["int4", "int8", "int12", "int16"]
            ],
        )
    for v in read("kernel_edit"):
        require(v["original"]["pred"] == original[v["mode"]]["pred"])
        verify(v["final"])
        require([p["seed"] for p in v["paths"]] == list(SEEDS))
        for p in v["paths"]:
            require(max(p["rollback"], p["restore_score"], p["order_error"]) < 1e-9)
            require([r["size"] for r in p["path"]] == list(range(1026, 1153, 18)))
            require(all(max(r["score_error"], r["factor_error"]) < 1e-9 for r in p["path"]))
            require(p["path"][-1]["pred"] == v["final"]["pred"])
        print(
            v["mode"],
            v["changed"],
            v["final"]["test"]["correct"],
            v["final"]["transfer"]["correct"],
        )


if __name__ == "__main__":
    run()
