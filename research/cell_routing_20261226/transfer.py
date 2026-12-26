"""Out-of-workflow transfer with controlled tool proposals, never tool dispatch."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np

from prefix import HERE, TEACHERS, WORDS, History, Panel, encode, file_bytes, require
from routes import code_hashes, train_fold

TELE = ("reply", *sorted("""disable_roaming enable_roaming get_bills_for_customer get_customer_by_id
    get_customer_by_name get_customer_by_phone get_data_usage get_details_by_id refuel_data
    resume_line send_payment_request suspend_line transfer_to_human_agents""".split()))
VOCAB = """phone line service data roaming mobile airplane network signal settings restart bill
payment due internet messages mms wifi abroad plan issue yes no help speed connection update
work slow check account sim text send receive international turn off on device cellular
problem please thanks correct working enabled disabled still cannot error mode""".split()
TOPICS = ("mms_issue", "mobile_data_issue", "service_issue")
TARGETS = (1, 3)


def protected(parent, student):
    require(parent.shape == student.shape, "different samples")
    veto = np.where(parent == 0, 0, student)
    swap = np.where((parent > 0) & (student > 0), student, parent)
    return veto, swap


def incident(task):
    prefix, marker, persona = task.partition("[PERSONA:")
    topic, stop, body = prefix[1:].partition("]")
    require(marker and persona.endswith("]") and prefix.startswith("[") and stop and
            topic in TOPICS and body, "incident")
    return topic, "|".join(sorted(body.split("|")))


def split_tasks(ids):
    groups = sorted(set(map(incident, ids)))
    parts = {}
    for topic in TOPICS:
        cases = [g for g in groups if g[0] == topic]
        cases.sort(key=lambda g: sha256(("/".join(("route-v2", *g))).encode()).digest())
        n = len(cases)
        for i, g in enumerate(cases):
            phase = "train" if i < 3*n//5 else "dev" if i < 4*n//5 else "score"
            parts[g] = groups.index(g), phase
        require({parts[g][1] for g in cases} == {"train","dev","score"}, "empty partition")
    return {k: parts[incident(k)] for k in ids}, [g[0] for g in groups]


def project(ep):
    h = History()
    require(len(VOCAB) <= len(WORDS), "word space")
    for m in ep["messages"]:
        if m["role"] != "assistant":
            h.context(m)
            if h.role == 0:
                words = set(re.findall("[a-z]+", (m.get("content") or "").lower()))
                h.words = tuple(i for i, w in enumerate(VOCAB) if w in words)
            continue
        prefix = h.before()
        calls = m.get("tool_calls") or []
        name = calls[0]["name"] if calls else "reply"
        y = TELE.index(name) if name in TELE else len(TELE)
        if prefix is not None:
            yield encode(prefix), y
        h.observe(y, len(calls) > 1)


def panels(root, workflow=False, score=False):
    require(not workflow or score, "no workflow fitting")
    files = json.loads((HERE / ("flow_sources.json" if workflow else "tele_sources.json")).read_text())
    sources = TARGETS if workflow else range(4)
    rows, ids = [], None
    for s,f in zip(sources, files["objects"], strict=True):
        obj = json.loads(file_bytes(root, f))
        these = {x["id"] for x in obj["tasks"]}
        if ids is None:
            ids = these
            split, topics = split_tasks(ids)
        require(len(these) == len(obj["tasks"]) == 114 and ids == these, "task set")
        todo = {(k,j) for k in ids for j in range(4)}
        for ep in obj["simulations"]:
            k, t = ep["task_id"], ep["trial"]
            require((k,t) in todo, "attempt")
            todo.remove((k,t))
            g, phase = split[k]
            if (phase == "score") != score:
                continue
            steps = list(project(ep))
            require(steps, "empty attempt")
            for x,y in steps:
                ok = ep["reward_info"]["reward"] == 1 and y < len(TELE)
                rows.append((x, y, g, s, t, phase, ok))
        require(not todo, "missing trial")
        del obj
    x, *meta = zip(*rows, strict=True)
    task_digest = sha256(json.dumps(sorted(ids)).encode()).hexdigest()
    return Panel(np.stack(x), *(np.array(v) for v in meta), len(TELE)), topics, task_digest


def identity():
    return {**code_hashes(), **{n: sha256((HERE/n).read_bytes()).hexdigest() for n in
            ("transfer.py", "ROUND2_PLAN.md", "tele_sources.json", "flow_sources.json")}}


def train(folder, dest, out):
    train, topics, digest = panels(folder)
    state = {"code": identity(), "folds": {}, "tasks": digest,
             "fit_outside": int(sum((train.y >= len(TELE)) & (train.phase == "train"))),
             "calibration_outside": int(sum((train.y >= len(TELE)) & (train.phase == "dev")))}
    Path(dest).mkdir(exist_ok=False)
    for s in TARGETS:
        desc, models = train_fold(train,s)
        np.savez(Path(dest) / (TEACHERS[s]+".npz"), **models)
        state["folds"][TEACHERS[s]] = desc
        print(TEACHERS[s], desc["train_rows"], desc["dev_rows"], desc["order"])
    with open(out,"x") as f:
        json.dump(state, f, sort_keys=True, separators=(",",":"))
        f.write("\n")


if __name__ == "__main__":
    train(*sys.argv[1:])
