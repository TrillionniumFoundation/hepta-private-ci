"""Independently replay all decisions and report crossed lineage/task contrasts."""

from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import sys


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def stable_dict(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def edit_number(policy, target, tape):
    edits = []
    px, py = divmod(policy, 5)
    x, y = divmod(target, 5)
    first = tape[0] in range((1, 3, 5, 7, 9)[px])
    size = 1 if tape[1] in range((1, 3, 5, 7, 9)[py]) else 2
    for label in range(25):
        a, b = divmod(label, 5)
        if (
            first
            and b == y
            and abs(a - x) == size
            or not first
            and a == x
            and abs(b - y) == size
        ):
            edits.append(label)
    return sorted(edits, reverse=bool(tape[2]))[0]


def grouped_mean(rows, field):
    d = defaultdict(list)
    for row in rows:
        d[row[field]].append(row["delta"])
    return {str(k): statistics.fmean(v) for k, v in sorted(d.items())}


def main(directory):
    dev = read(directory / "editor-development.json.gz")
    con = read(directory / "editor-confirmation.json.gz")
    assert dev["passed"] and con["passed"]
    plan = json.loads((directory / "PLAN.json").read_bytes())
    d = dev["measurements"]
    c = con["measurements"]
    dep = d["deployment"]
    assert digest(stable_dict(dep)) == c["deployment_sha256"]
    assert digest((directory / "PLAN.json").read_bytes()) == dep["plan"]
    assert digest((directory / "study.py").read_bytes()) == dep["source"]
    microprice = plan["lambda"]
    seed = 5 * plan["seed_editor"][0] + plan["seed_editor"][1]
    currents = {
        i: {k: seed for k in ("recursive", "frozen", "ordinary")} for i in range(8)
    }
    decisions = Counter()
    for li, g, arms in d["selection_log"]:
        if g == 1:
            assert arms["recursive"] == arms["frozen"]
        for arm, q in arms.items():
            old = currents[li][arm]
            assert q["incumbent"] == q["options"][0] == old
            assert len(q["utilities"]) == len(q["options"]) == 3 and all(
                len(x) == 4 for x in q["utilities"]
            )
            if arm == "ordinary":
                assert len(set(q["options"])) == 3
            else:
                proposer = old if arm == "recursive" else seed
                assert q["options"][1:] == [
                    edit_number(proposer, old, t) for t in q["tapes"]
                ]
            utility = [statistics.fmean(s) for s in q["utilities"]]
            chosen = min(range(3), key=lambda i: (utility[i], i))
            assert chosen == q["selected"]
            nxt = q["options"][chosen]
            assert nxt == dep["histories"][li][arm][g - 1]
            if old != nxt:
                decisions[arm + "_adoptions"] += 1
            if arm == "recursive" and old != seed:
                decisions["recursive_proposer_distinct_from_seed"] += 1
            currents[li][arm] = nxt
    assert len(d["selection_log"]) == 24
    roles = plan["arms_on_confirm"]
    costs = Counter()
    data = {}
    for ci, li, si, tapes, refs, unique in c["blocks"]:
        case = c["cases"][ci]
        table = c["tables"][ci]
        history = dep["histories"][li]
        policies = [
            seed,
            *history["recursive"],
            history["frozen"][-1],
            history["ordinary"][-1],
        ]
        assert len(refs) == 6 and len(set(refs)) == len(set(policies)) == len(unique)
        start = plan["solver_starts"][si]
        no_edit = table["no_edit"][si]
        assert no_edit[0] == 5 * start[0] + start[1]
        key = (ci, li, si)
        assert key not in data
        row = {}
        data[key] = row
        row["no_edit"] = dict(mse=no_edit[2], work=no_edit[1])
        for name, policy, ref in zip(roles, policies, refs):
            codes, reported_best = unique[ref]
            assert codes[0] == no_edit[0]
            best = 0
            fits = 0
            fees = 0
            scores = []
            for i, code in enumerate(codes):
                if i:
                    assert edit_number(policy, codes[best], tapes[i - 1]) == code
                am, fm, score = table["feedback"][str(code)]
                fits += am
                fees += fm
                scores.append(score + microprice * (am + fm))
                if scores[-1] < scores[best]:
                    best = i
            assert best == reported_best and len(codes) == 4
            mse, check_mac, final_digest = table["endpoints"][str(codes[best])]
            assert len(final_digest) == 64
            row[name] = dict(mse=mse, work=fits + fees)
            costs.update(
                episodes=1,
                adapt_fits=4,
                adapt_mac=fits,
                feedback_mac=fees,
                final_evaluation_mac=check_mac,
            )
    assert len(data) == 768 and len(c["cases"]) == 48
    assert all(con["counters"][k] == v for k, v in costs.items())
    assert con["counters"]["no_edit_additional_scores"] == 96
    assert (
        sum(x[3] for t in c["tables"] for x in t["no_edit"])
        == con["counters"]["no_edit_additional_score_mac"]
    )
    summary = []
    for r in ["no_edit", *roles]:
        vals = [x[r] for x in data.values()]
        summary.append(
            dict(
                role=r,
                mean_mse=statistics.fmean(v["mse"] for v in vals),
                mean_work=statistics.fmean(v["work"] for v in vals),
                mean_J=statistics.fmean(
                    v["mse"] + microprice * v["work"] for v in vals
                ),
            )
        )
    contrasts = []
    for generation in ("recursive_g1", "recursive_g2", "recursive_g3"):
        for control in ("seed", "frozen_ancestry_g3", "ordinary_search_g3", "no_edit"):
            for price in (0.0, microprice, microprice * 2):
                obs = []
                for (ci, li, si), row in data.items():
                    part, law, family, residual = c["cases"][ci]
                    assert (
                        part == "confirmation" and law in plan["confirmation_law_seeds"]
                    )
                    a, b = row[generation], row[control]
                    delta = a["mse"] - b["mse"] + price * (a["work"] - b["work"])
                    obs.append(
                        dict(
                            delta=delta,
                            lineage=li,
                            law=law,
                            family=family,
                            start=si,
                            residual=residual,
                        )
                    )
                by_line = grouped_mean(obs, "lineage")
                contrasts.append(
                    dict(
                        descendant=generation,
                        control=control,
                        price=price,
                        mean_delta=statistics.fmean(o["delta"] for o in obs),
                        by_lineage=by_line,
                        by_law=grouped_mean(obs, "law"),
                        by_family=grouped_mean(obs, "family"),
                        by_start=grouped_mean(obs, "start"),
                        by_residual=grouped_mean(obs, "residual"),
                        lineage_better=sum(v < 0 for v in by_line.values()),
                        lineage_equal=sum(v == 0 for v in by_line.values()),
                    )
                )
    return dict(
        session=directory.name,
        source=dep["source"],
        plan=dep["plan"],
        handed_checkpoint=c["deployment_sha256"],
        actual_outer_steps=dict(decisions),
        development=dev["counters"],
        confirmation=con["counters"],
        scientific_timings={
            x["phase"]: {
                k: x[k] for k in ("wall_ns", "cpu_ns", "maxrss_kib", "python", "numpy")
            }
            for x in (dev, con)
        },
        summaries=summary,
        contrasts=contrasts,
        distinct_editor_rule="All 25 probability pairs differ on at least one member of the fixed finite uniform tape alphabet.",
        interpretation="The trial evaluates finite numerical search policies at fixed compute prices and on a finite family of synthetic regressions.",
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    result = main(folder)
    (folder / "INDEPENDENT_RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "steps": result["actual_outer_steps"],
                "summaries": result["summaries"],
                "contrasts": [
                    [
                        d["control"],
                        d["mean_delta"],
                        d["lineage_better"],
                        d["lineage_equal"],
                    ]
                    for d in result["contrasts"]
                    if d["descendant"] == "recursive_g3" and d["price"] == 0.000001
                ],
            }
        )
    )
