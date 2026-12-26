"""Independent count reconstruction and cost totals. No SDK run or native approval is reused."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from prefix import DOMAINS, Q
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.codec import encode
from .panel import TEACHERS, load, schedule


def observations(windows):
    for trial in windows:
        for i, y in enumerate((*trial, 0)):
            cell = trial[i-1]+2*int(i > 1) if i else 0
            yield cell, y


def history(old):
    count = Counter((state, int(y != 0)) for state, y in observations(old))
    return [round_half(count[s, 0], count[s, 1]) for s in range(5)]


def round_half(n, m):
    return int(Fraction((1+m)*Q, n+m+2)+Fraction(1, 2))


def direct(data, teachers, name):
    if name == "packed":
        return None
    priors = [w for _, w in teachers.get("equal" if name == "blend" else name, ())]
    if name in ("four", "blend"):
        data = data[-4:]
    elif name != "all":
        data = []
    return history(priors+[w for case in data for w in case])


def check(report, students, held):
    panels = defaultdict(Counter)
    details = defaultdict(Counter)
    assignments = defaultdict(Counter)
    arms = report["arms"]
    for rotation in range(3):
        past = []
        for task, teacher, phase in schedule(len(held["gpt"]), rotation):
            actual = held[teacher][task]
            if not actual:
                continue
            actions = tuple(observations(actual))
            details[teacher].update(trials=1, steps=len(actions), windows=len(actual),
                                    parallel=sum(y == 2 for _, y in actions))
            for s, y in actions:
                assignments[phase].update({str(s)+"."+str(y): 1})
            for name in arms:
                prior = direct(past, students, name)
                summary = Counter(payload=len(encode(actual, prior)), windows=len(actual), trials=1)
                if prior is not None:
                    summary.update(decisions=len(actions),
                                   wrong=sum((prior[s] > Q//2) != bool(y) for s, y in actions),
                                   brier_numerator=sum((prior[s]-Q*int(y > 0))**2 for s, y in actions))
                for key in ("all", phase, "rotation"+str(rotation)):
                    panels[name, key].update(summary)
                details[teacher][name+"_payload"] += summary["payload"]
                if prior is not None:
                    details[teacher][name+"_wrong"] += summary["wrong"]
            past.append(actual)
    require(assignments == report["phases"], "wrong phase actions")
    for (name, k), expected in panels.items():
        group = arms[name]["groups"][k]
        require(all(group[field] == x for field, x in expected.items()), "unexpected service total")
    return details


def prices(results):
    aggregate = defaultdict(Counter)
    overhead = Counter()
    for domain in DOMAINS:
        report = results["domains"][domain]
        overhead.update(report["sdk"])
        overhead.update(close_B=report["closing"]["sent"]+report["closing"]["received"])
        for key, row in report["arms"].items():
            point = aggregate[key]
            point.update(row["groups"]["all"])
            point.update({"fit_"+k: v for k, v in row["training"].items()})
            for name, info in row["ipc"].items():
                point[name+"_B"] += info["sent"]+info["received"]
                point[name+"_ns"] += info["ns"]
            for side in ("sender", "receiver"):
                for tag, value in row[side].items():
                    point["rust_"+tag] += value
            for name in ("application_B", "with_native_B", "full_B"):
                point[name] += row[name]
    return dict(common=overhead, measures=aggregate)


def main(archive):
    results = json.loads(Path(__file__).with_name("results.json").read_text())
    extra = {}
    for domain in DOMAINS:
        summary, students, held = load(archive, domain)
        report = results["domains"][domain]
        require(summary == report["source"], "changed projection")
        extra[domain] = check(report, students, held)
    return dict(details=extra, **prices(results))


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), separators=(",", ":"), sort_keys=True))
