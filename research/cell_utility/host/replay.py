"""Local comparison to pinned historical simulations. No new enrollment or effects."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from host import Controller, LEARN, SHADOW
from prefix import ACTIONS, DOMAINS, PINS, project, read, root, split, task_root
import stream_owner as stream
from stream_owner import require


PANEL = "06c71ef75ca75dd7593a7263d5c3db45caa6656e292266ab6dffaed77cbe8128"
HERE = Path(__file__).resolve().parent


def play(session, episode, counts, phase):
    last = None
    labels = []
    for event in stream.simulation_events(episode):
        if event["kind"] == "end":
            result = session.finish(success=event["success"])
            counts[result] += 1
            return result, labels
        if event["kind"] == "assistant" and last is not None:
            labels.append(last.label)
        last = session.push(event)
        counts[phase + "_callbacks"] += 1
        if last is not None:
            require(event["kind"] in ("user", "tool") and last.after_seq == event["seq"],
                    "suggestion without an eligible prefix")
            counts["shadow_suggestions"] += 1
    raise ValueError("no terminal event")


def check_domain(path, archive, domain, weights, panel):
    # The benchmark uses an explicit, fixed synthetic clock and opaque simulated sources.
    def local(create=False):
        return Controller(path, domain, create=create, clock=lambda: 10)

    host = local(True)
    counts, rows, seen_tasks = Counter(), [], None
    sources = {name: root(["simulation-source", domain, name]) for name in ("gpt", "claude", "o4")}
    try:
        for teacher in ("gpt", "claude"):
            source = sources[teacher]
            learn = host.grant(source, LEARN, until=100, approved=True)
            tasks, episodes = read(archive, domain, teacher)
            require(seen_tasks is None or seen_tasks == tasks, "simulation tasks")
            seen_tasks = tasks
            train = set(split(tasks)[0])
            for episode in episodes:
                task = task_root(domain, episode["task_id"])
                if task not in train:
                    continue
                session = host.start(source, root([teacher, task]), episode["trial"], learn=learn)
                outcome, labels = play(session, episode, counts, "training")
                require(not labels, "fit-only path emitted a label")
                if outcome == "learned":
                    rows.extend(project(domain, teacher, episode))
                if (counts["learned"] + counts["failed"]) % 32 == 0:
                    host.close()
                    host = local()
                    require(np.array_equal(host._store._read()[2], stream.recompute(domain, rows)),
                            "cold aggregate mismatch")
                    counts["reopens"] += 1
            heads = stream.heads(host._store._read()[2])
            if teacher == "gpt":
                require(heads["reference"] == weights["parent"], "parent mismatch")
                parent = rows.copy()
                counts["heads_matched"] += 1
            else:
                require(all(value == weights[name] for name, value in heads.items()), "head mismatch")
                counts["heads_matched"] += len(heads)
        counts["training_steps"] = len(rows)
        require(np.array_equal(host._store._read()[2], stream.recompute(domain, rows)), "final stats")
        tasks, episodes = read(archive, domain, "o4")
        require(seen_tasks == tasks, "o4 task mismatch")
        held = set(split(tasks)[1])
        require(not held.intersection(train), "training overlap")
        source = sources["o4"]
        shadow = host.grant(source, SHADOW, until=100, approved=True)
        version = host.version(source, shadow)
        predicted = defaultdict(list)
        for episode in episodes:
            task = task_root(domain, episode["task_id"])
            if task not in held:
                continue
            session = host.start(source, root(["o4", task]), episode["trial"],
                                 shadow=shadow, expected=version)
            outcome, labels = play(session, episode, counts, "shadow")
            require(outcome == "observed", "unexpected shadow write")
            for label, row in zip(labels, project(domain, "o4", episode), strict=True):
                weights_q24 = weights["after_tool" if row.x[0] else "after_user"]
                scores = np.array(weights_q24) @ np.array((*row.x, 1))
                require(np.count_nonzero(scores == scores.max()) == 1, "ambiguous historical action")
                expected = int(np.argmax(scores))
                actual = ACTIONS[domain].index(label)
                require(expected == actual, "shadow label differs from projected frozen head")
                predicted[task].append(actual)
        require(set(predicted) == held and all(labels == panel[task] for task, labels in predicted.items()),
                "historical native labels differ")
        counts["historical_decisions_matched"] = sum(map(len, predicted.values()))
        counts["historical_groups"] = len(held)
        require(host.version(source, shadow) == version and
                host._store.db.execute("SELECT count(*) FROM seen").fetchone()[0]
                == counts["learned"] + counts["failed"], "shadow changed training history")
        require(host.withdraw(sources["claude"]) == 1, "withdrawal count")
        with closing(local()) as recovered:
            require(recovered.version(source, shadow) != version
                    and np.array_equal(recovered._store._read()[2], stream.recompute(domain, parent))
                    and stream.heads(recovered._store._read()[2])["reference"] == weights["parent"],
                    "withdrawal differs from parent")
            counts["withdrawn_steps"] = len(rows) - len(parent)
            require(recovered.withdraw(sources["gpt"]) == 1 and not recovered._store._read()[2].any(),
                    "aggregate not empty after withdrawal")
        return dict(counts=counts, no_shadow_learning=True, restored_parent=True, final_zero=True)
    finally:
        host.close()


def replay(archive, trial):
    frozen = json.loads((HERE.parent / "freeze.json").read_bytes())
    weights = json.loads((trial / "weights.json").read_bytes())
    panel = json.loads((trial / "panel.json").read_bytes())
    require(root(frozen) == stream.FROZEN and root(PINS) == stream.INPUTS
            and root(weights) == frozen["weights"] and root(panel) == PANEL, "unrecognized fixture")
    predictions = {g["source"]: g["candidate"] for g in panel["groups"]}
    with tempfile.TemporaryDirectory() as tmp:
        results = {d: check_domain(Path(tmp) / d, archive, d, weights[d], predictions) for d in DOMAINS}
    return dict(schema="local-host-replay-v1", historical_panel=PANEL, frozen=stream.FROZEN,
                inputs=stream.INPUTS, domains=results,
                sources={name: sha256((HERE / name).read_bytes()).hexdigest()
                         for name in ("controller.py", "replay.py")},
                new_user_groups=0, tools_executed=0, production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("trial", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.archive, args.trial), sort_keys=True, indent=2))
