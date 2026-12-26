"""Cross-check all public aggregate receipts, trajectory summaries and seed sensitivities."""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parent
C = D.parent
W = C.parent
SEEDS = (17, 71, 131)
ARMS = ("HP", "HS", "HD", "HO", "FP", "RP", "HE")


def read(file):
    return json.loads(file.read_text())


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def same(x, y):
    if x != y:
        raise ValueError((x, y))


def near(x, y):
    if not math.isfinite(x) or not math.isfinite(y) or abs(x - y) > 1e-13:
        raise ArithmeticError((x, y))


def verify():
    lock = HERE / "selections_v1.json"
    doc = read(lock)
    sources = doc["sources"]
    same(sources["this"], digest(HERE / "select_portfolio.py"))
    same(sources["distribution"], digest(W / "recourse/assessment.py"))
    same(sources["evaluation"], digest(D / "scoring.py"))
    files = [
        *(
            HERE / f
            for f in (
                "PLAN_ZH.md",
                "allocation.py",
                "content_loss.py",
                "train_portfolio.py",
                "derivatives_v1.json",
                "check_allocation.py",
            )
        ),
        C / "policies_v1.json",
        C / "training_ieo.py",
        C / "memory/rate/allocation_v1.json",
        D / "empirical.py",
        D / "reservation.py",
        *[
            D / "frontier" / name
            for name in ("curve.py", "pricing_check.py", "freeze.py")
        ],
    ]
    same(sources["code"], {p.name: digest(p) for p in files})
    same(sources["material"], read(D / "training_v1.json")["versions"])
    same(doc["updates"], 288)
    same(len(doc["models"]), 21)
    grouped = Counter()
    for seed in SEEDS:
        for arm in ARMS:
            key = str(seed) + arm
            r = doc["models"][key]
            fit = r["fit"]
            if arm != "HE":
                same(len(fit["trajectory"]), 17)
                near(fit["trajectory"][0], fit["before"]["value"])
                near(fit["trajectory"][-1], fit["after"]["value"])
                same(
                    fit["decreases"],
                    sum(
                        j < i - 1e-13
                        for i, j in zip(
                            fit["trajectory"][:-1], fit["trajectory"][1:], strict=True
                        )
                    ),
                )
                if arm[0] == "H":
                    hp = doc["models"][str(seed) + "HP"]["fit"]
                    same(hp["parent"], fit["parent"])
                    same(hp["before"]["primary"], fit["before"]["primary"])
                    near(hp["before"]["value"], fit["before"]["value"])
            for root in r["choice"]["roots"]:
                units = spent = 0
                grouped[len(root["policy"])] += 1
                for (mode, tree), n in root["policy"]:
                    same(mode, "E")

                    def depth(t):
                        return 0 if len(t) == 1 else 1 + max(depth(v) for v in t[3:])

                    units += n
                    spent += (65 + 17 * depth(tree)) * n
                same(units, 2**32)
                if spent > 73 * units or root["gap"] >= 1e-9:
                    raise ArithmeticError("reservation or gap")
    print("supports", grouped)
    sensitivity = {}
    for stage, n in (("ieo", 28), ("rav", 24)):
        data = read(HERE / f"delivered_{stage}_v1.json")
        same(data["draws"], 32768)
        same(data["actors"], n)
        same(data["selection"], digest(lock))
        same(data["source"], digest(HERE / "evaluate_portfolio.py"))
        same(data["prior"], digest(D / f"materials_{stage}_v1.json"))
        for k, target in (("individual", "average"), ("stop", "instant")):
            for arm in ARMS:
                for name, value in data[target][arm].items():
                    actual = sum(data[k][str(s) + arm][name] for s in SEEDS) / 3
                    near(value, actual)
        for tag, report in data["tests"].items():
            x, y = report["difference"]
            same(tag, y)
            same(x, "HP")
            near(report["gain"], data["average"][x]["J"] - data["average"][y]["J"])
            for seed, value in zip(SEEDS, report["seeds"], strict=True):
                near(
                    value,
                    data["individual"][str(seed) + x]["J"]
                    - data["individual"][str(seed) + y]["J"],
                )
            same(report["support"], report["adjusted_lower"] > 0)
            sensitivity[stage + "-" + tag] = [
                (sum(report["seeds"]) - d) / 2 for d in report["seeds"]
            ]
        print(
            stage,
            "positive adjusted",
            [t for t, r in data["tests"].items() if r["support"]],
        )
    return sensitivity


if __name__ == "__main__":
    print("drop one seed for HP minus RP", verify()["rav-RP"])
