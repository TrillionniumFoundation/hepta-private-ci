"""Translate the pinned simulation events into the restricted local profile."""
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

from host import Controller, LEARN, SHADOW
from host.replay import HERE, PANEL
from prefix import ACTIONS, CUES, DOMAINS, PINS, Prefix, project, read, root, split, task_root
import stream_owner as stream
from stream_owner import require
from .demo import fixture
from .projection import Exporter
from .receiver import Endpoint


def mask(message):
    p = Prefix()
    p.observe_user(message.get("content"))
    return sum(1 << CUES.index(c) for c in p.cues)


def project_turn(agent, message):
    calls = message.get("tool_calls") or []
    if not calls:
        return [fixture(agent, "message_output_created")]
    require(all(c["requestor"] == "assistant" for c in calls), "private invocation")
    return [fixture(agent, "tool_called", c["id"], "sim_"+c["name"]) for c in calls]


def play(channel, ep, counts):
    # Build only SDK-shaped items. This is an archive projection, not SDK traffic.
    agent = object()
    export = Exporter(channel, agent)
    expected = iter(stream.simulation_events(ep))
    prior, labels = None, []
    try:
        for m in ep["messages"]:
            kind = m["role"]
            if kind == "user":
                require(not m.get("tool_calls"), "private event")
                value = export.user(lambda: mask(m), accepted=True)
            elif kind == "assistant":
                if prior is not None:
                    labels.append(prior.label)
                value = export.turn(lambda: project_turn(agent, m), accepted=True)
                counts["parallel"] += int(len(m.get("tool_calls") or []) > 1)
            else:
                require(kind == "tool" and m["requestor"] == "assistant", "hidden output")
                value = export.result(lambda: fixture(agent, "tool_output", m["id"]), accepted=True)
            require(next(expected) == channel._session._events[-1], "projection mismatch")
            counts["frames"] += 1
            counts["bytes"] += len(channel._last)
            counts["max_bytes"] = max(counts["max_bytes"], len(channel._last))
            counts["suggestions"] += int(value is not None)
            prior = value
        end = next(expected)
        require(end["kind"] == "end" and end["seq"] == channel.seq, "missing outcome")
        outcome = export.finish(success=end["success"])
        counts[outcome] += 1
        return outcome, labels
    finally:
        export.abort()


def domain_run(path, archive, domain, weights, panel, original):
    aliases = {"sim_"+name:name for name in ACTIONS[domain][1:]}
    def open_host(create=False):
        h = Controller(path, domain, create=create, clock=lambda: 10)
        return h, Endpoint(h, aliases, allow_cues=True)
    counts = Counter()
    rows, sources = [], {t: root(["adapter", domain, t]) for t in ("gpt", "claude", "o4")}
    h, endpoint = open_host(True)
    try:
        roster = None
        for teacher in ("gpt", "claude", "o4"):
            train = teacher != "o4"
            source = sources[teacher]
            token = endpoint.grant(source, LEARN if train else SHADOW, until=100,
                                   approved=True, approve_cues=True)
            tasks, episodes = read(archive, domain, teacher)
            if roster is None:
                roster = tasks
            require(tasks == roster, "task identity")
            selected = set(split(tasks)[0 if train else 1])
            predictions = defaultdict(list)
            before = h._store._read()[-1]
            for ep in episodes:
                k = task_root(domain, ep["task_id"])
                if k not in selected:
                    continue
                kwargs = dict(learn=token) if train else dict(shadow=token, expected=before)
                channel = endpoint.start(source, root([teacher, k]), ep["trial"], **kwargs)
                outcome, labels = play(channel, ep, counts)
                if train:
                    require(not labels and outcome in ("learned", "failed"), "learn output")
                    if outcome == "learned":
                        rows.extend(project(domain, teacher, ep))
                    if (counts["learned"] + counts["failed"]) % 32 == 0:
                        h.close()
                        h, endpoint = open_host()
                        counts["reopens"] += 1
                        require(np.array_equal(h._store._read()[2], stream.recompute(domain, rows)),
                                "reopen mismatch")
                else:
                    require(outcome == "observed", "shadow write")
                    for label, row in zip(labels, project(domain, teacher, ep), strict=True):
                        w = weights["after_tool" if row.x[0] else "after_user"]
                        v = ACTIONS[domain].index(label)
                        scores = np.asarray(w) @ np.asarray((*row.x, 1))
                        require(np.count_nonzero(scores == scores.max()) == 1
                                and v == int(np.argmax(scores)), "projected decision")
                        predictions[k].append(v)
            if train:
                require(np.array_equal(h._store._read()[2], stream.recompute(domain, rows)),
                        "training statistics")
                heads = stream.heads(h._store._read()[2])
                if teacher == "gpt":
                    parent = rows.copy()
                    require(heads["reference"] == weights["parent"], "wrong parent")
                else:
                    require(all(weights[k] == v for k, v in heads.items()), "wrong readouts")
            else:
                require(h._store._read()[-1] == before and set(predictions) == selected and
                        all(v == panel[k] for k, v in predictions.items()), "native shadow panel")
                counts["matched"] = sum(len(v) for v in predictions.values())
        counts["training_steps"] = len(rows)
        counts["episodes"] = counts["learned"] + counts["failed"] + counts["observed"]
        require(counts["frames"] == original["training_callbacks"] + original["shadow_callbacks"] and
                counts["matched"] == original["historical_decisions_matched"] and
                counts["suggestions"] == original["shadow_suggestions"] and
                all(counts[k] == original[k] for k in ("failed", "learned", "training_steps")),
                "coverage mismatch")
        require(len(endpoint.ledger()) == 3 and all(r[-1] for r in endpoint.ledger()), "active ledger")
        require(h.withdraw(sources["claude"]) == 1, "missing grant")
        with closing(Controller(path, domain, clock=lambda: 10)) as fresh:
            require(np.array_equal(fresh._store._read()[2], stream.recompute(domain, parent)),
                    "withdrawal mismatch")
            require(fresh.withdraw(sources["gpt"]) == 1 and not fresh._store._read()[2].any(),
                    "nonzero remainder")
            require(fresh.withdraw(sources["o4"]) == 1, "leftover reader")
        require(not any(r[-1] for r in endpoint.ledger()), "open grants")
        return dict(counts=counts, all_events_matched=True, parent_restored=True, final_zero=True,
                    receipt_count=len(endpoint.ledger()), excluded=0)
    finally:
        h.close()


def run(archive, trial):
    frozen = json.loads((HERE.parent / "freeze.json").read_bytes())
    weights = json.loads((trial / "weights.json").read_bytes())
    panel = json.loads((trial / "panel.json").read_bytes())
    require(root(frozen) == stream.FROZEN and root(PINS) == stream.INPUTS and
            root(weights) == frozen["weights"] and root(panel) == PANEL, "unrecognized sources")
    legacy = json.loads((HERE/"replay_results.json").read_bytes())["domains"]
    labels = {g["source"]: g["candidate"] for g in panel["groups"]}
    with tempfile.TemporaryDirectory() as tmp:
        results = {d:domain_run(Path(tmp)/d, archive, d, weights[d], labels, legacy[d]["counts"])
                   for d in DOMAINS}
    return dict(inputs=stream.INPUTS, panel=PANEL, model=stream.FROZEN, domains=results,
                sdk_runtime_invoked=False, external_requests=0, tools_executed=0, new_real_users=0)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
