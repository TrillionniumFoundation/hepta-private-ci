"""Public telecom agent projection. No account actions or simulator tools are run."""
from collections import defaultdict
from hashlib import sha1, sha256
import json
import re

import numpy as np

from grow import Panel
from teachers import HERE, NAMES, Study, moments, prefix, require
from track import Replay

CUES = tuple(("phone line service data roaming mobile airplane network signal settings restart bill "
              "payment due internet messages mms wifi abroad plan issue yes no help").split())
ACTIONS = ("reply", "disable_roaming", "enable_roaming", "get_bills_for_customer", "get_customer_by_id",
           "get_customer_by_name", "get_customer_by_phone", "get_data_usage", "get_details_by_id",
           "refuel_data", "resume_line", "send_payment_request", "suspend_line", "transfer_to_human_agents")
TOPICS = ("mms_issue", "mobile_data_issue", "service_issue")


def combo(task):
    name, sep, persona = task.partition("[PERSONA:")
    topic, bracket, flags = name[1:].partition("]")
    require(name.startswith("[") and bracket and flags and sep and persona.endswith("]")
            and topic in TOPICS, "issue identity")
    key = topic+"/"+("|".join(sorted(flags.split("|"))))
    return topic, sha256(("public-telecom-v1/"+key).encode()).hexdigest()


def key(task):
    return prefix.task_root("telecom", task)


def project(episode, source):
    history = prefix.Prefix()
    words = set()
    task = key(episode["task_id"])
    success = episode["reward_info"]["reward"] == 1
    previous = None
    for j, message in enumerate(episode["messages"]):
        role = message["role"]
        if role == "user":
            if message.get("tool_calls"):
                previous = None
                continue
            words = set(re.findall(r"[a-z]+", (message.get("content") or "").lower()))
            previous = "user"
        elif role == "tool":
            require(message["requestor"] in ("user", "assistant"), "requestor")
            previous = "tool" if message["requestor"] == "assistant" else None
        elif role == "assistant":
            x = None if not previous else history.before(previous)[:40]+tuple(int(w in words) for w in CUES)
            calls = message.get("tool_calls") or []
            label = calls[0]["name"] if calls else "reply"
            action = ACTIONS.index(label) if label in ACTIONS else len(ACTIONS)
            if x is not None:
                require(len(x) == 64, "features")
                sample = prefix.root([task, source, episode["trial"], j])
                yield prefix.Step(task, sample, source, success and action < len(ACTIONS), x, action, len(calls) > 1)
            history.observe_action(action, len(calls) > 1)
            previous = None
        else:
            raise ValueError("unknown role")


def archive(folder):
    info = json.loads((HERE/"tele_sources.json").read_bytes())
    require(len(info["objects"]) == len(NAMES), "sources")
    ids, samples = None, set()
    stories, data, totals = {}, {}, {}
    for name, entry in zip(NAMES, info["objects"], strict=True):
        raw = (folder/entry["name"]).read_bytes()
        require(len(raw) == entry["bytes"] and sha1(b"blob %d\0" % len(raw)+raw).hexdigest()
                == entry["git_blob"], "archive binding")
        root = json.loads(raw)
        del raw
        ids_here = sorted(s["id"] for s in root["tasks"])
        ids = ids if ids is not None else ids_here
        require(ids == ids_here and len(set(ids)) == len(ids) == 114, "cohort")
        required = {(k, i) for k in ids for i in range(4)}
        data[name] = defaultdict(list)
        stories[name] = {}
        for ep in root["simulations"]:
            pair = ep["task_id"], ep["trial"]
            require(pair in required, "episode")
            required.remove(pair)
            episode = list(project(ep, name))
            require(episode, "empty episode")
            unit = key(pair[0])
            for row in episode:
                require(row.sample not in samples, "duplicate row")
                samples.add(row.sample)
            data[name][unit].extend(episode)
            stories[name][unit, pair[1]] = episode
        require(not required, "incomplete run")
        totals[name] = dict(episodes=len(stories[name]), rows=sum(map(len, data[name].values())),
                            outside=sum(s.y == len(ACTIONS) for rows in data[name].values() for s in rows))
        del root
    return {key(t): combo(t) for t in ids}, data, stories, totals


class TeleStudy(Study):
    @property
    def actions(self):
        return len(ACTIONS)


def partition(corpus, held):
    mapping, data, _, totals = corpus
    require(held in TOPICS, "held incident")
    groups = sorted(set(mapping.values()))
    cluster = {task: groups.index(v) for task, v in mapping.items()}
    block = [[], [], []]
    for topic in TOPICS:
        gs = [g for g in groups if g[0] == topic]
        require(len(gs) >= 4, "topic")
        by_key = {g: 2 if topic == held else int(j < len(gs)//4) for j, g in enumerate(gs)}
        for task, group in sorted(mapping.items()):
            if group[0] == topic:
                block[by_key[group]].append(task)
    require(sorted(k for batch in block for k in batch) == sorted(mapping)
            and all({cluster[k] for k in a}.isdisjoint(cluster[k] for k in b)
                    for i, a in enumerate(block) for b in block[i+1:]), "split")
    return TeleStudy("telecom", tuple(block), cluster, data, totals)


def observed(study):
    class Observer(TeleStudy):
        @property
        def actions(self):
            return len(ACTIONS)+1
    return Observer(study.domain, study.blocks, study.cluster, study.data, study.counts)


def pad(head):
    require(head.shape == (65, len(ACTIONS)) and np.max(abs(head)) <= 8*prefix.Q, "action bound")
    return np.column_stack((head, np.full(65, -8*prefix.Q, dtype=np.int64)))


class TelePanel(Panel):
    def __init__(self, study, source):
        super().__init__(observed(study), source, 1)
        self.study = study


class TeleReplay(Replay):
    def __init__(self, study, stories, target):
        rows, bounds = [], []
        for t in study.blocks[2]:
            trials = [num for task, num in stories[target] if task == t]
            require(sorted(trials) == list(range(4)), "complete trials")
            for trial in trials:
                start = len(rows)
                rows.extend(stories[target][t, trial])
                bounds.append(slice(start, len(rows)))
        require(rows == study.collect(target, 2), "episode assembly")
        self.study, self.rows, self.bounds = study, rows, bounds
        self.x, y = moments.matrix(rows, len(ACTIONS)+1)
        self.y = y.argmax(1)

    def group(self, heads, sizes):
        return self.measure([pad(w) for w in heads], sizes)
