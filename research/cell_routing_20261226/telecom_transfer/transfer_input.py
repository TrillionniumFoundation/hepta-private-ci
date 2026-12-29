"""Causal, argument-free projections of the frozen public tasks."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from transfer_collect import check, items, verify

PLAN = "1e699a75a410f0c418e3814cf52e51867f2db3d6"
HERE = Path(__file__).resolve().parent
SOURCES = ("airline", "retail")
TARGET = "telecom"
TEACHERS = ("claude-3-7-sonnet-", "gpt-4.1-2025-", "gpt-4.1-mini-", "o4-mini-")
NAMES = ("claude","gpt","mini","o4")


def ordered(ids):
    return sorted(ids,key=lambda x:sha256(("cell-transfer-1/"+x).encode()).digest())


def blob(domain,teacher):
    match, = [f for f in items() if f["name"].startswith(TEACHERS[teacher])
              and "_"+domain+"_" in f["name"]]
    return match


def bucket(v, thresholds=(1,2,4,8,16)):
    return sum(v>=x for x in thresholds)


def visible(message):
    role = message["role"]
    if role == "user" and not message.get("tool_calls"):
        kind = 0
    elif role == "tool" and message.get("requestor") == "assistant":
        kind = 1
    else:
        return None
    text = (message.get("content") or "").strip()
    length = bucket(len(text),(1,32,128,512,2048,8192))
    shape = int(text.startswith("{")) + 2*int(text.startswith("["))
    return kind, (length,shape,int(bool(kind and message.get("error"))))


def project(messages):
    steps = turns_with_call = dropped = 0
    mode, context = 0, None
    data = []
    for message in messages:
        if message["role"] != "assistant":
            context = visible(message)
            continue
        if context is not None:
            role, final = context
            key = (role, mode, bucket(steps), bucket(turns_with_call), final)
        calls = len(message.get("tool_calls") or [])
        if context is not None:
            data.append((key,int(calls>0)))
        else:
            dropped += 1
        steps += 1
        turns_with_call += int(calls>0)
        mode = 1+min(calls,2)  # reply, one call, parallel
        context = None
    return data, dropped


def stream(root, domain, teacher):
    f = blob(domain,teacher)
    path = root/f["name"]
    verify(path,f)
    obj = json.loads(path.read_bytes())
    ids = {str(t["id"]) for t in obj["tasks"]}
    check(ids and len(ids)==len(obj["tasks"]), "task set")
    groups = {name:{} for name in ids}
    dropped = 0
    for e in obj["simulations"]:
        name, trial = str(e["task_id"]), e["trial"]
        check(name in ids and type(trial) is int and 0<=trial<4 and trial not in groups[name],
              "task coverage")
        records, skipped = project(e["messages"])
        groups[name][trial] = records
        dropped += skipped
    out = {}
    for key in ordered(ids):
        check(len(groups[key])==4, "all trials required")
        out[key] = [r for i in range(4) for r in groups[key][i]]
    return out,dict(tasks=len(out),trials=4*len(out),scored=sum(map(len,out.values())),
                    no_context=dropped,empty=sum(not v for v in out.values()))


class Counts:
    def __init__(self):
        self.total, self.calls = Counter(), Counter()

    def add(self, records):
        for context,y in records:
            check(len(context)==5 and y in (0,1), "projection")
            for depth in range(6):
                parent = context[:depth]
                self.total[parent] += 1
                self.calls[parent] += y

    def join(self, other):
        c = Counts()
        c.total = self.total + other.total
        c.calls = self.calls + other.calls
        return c

    def checkpoint(self):
        rows = [(k,n,self.calls[k]) for k,n in sorted(self.total.items())]
        return sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest()


def train(root):
    cells = {}
    sizes = {}
    for domain in SOURCES:
        cells[domain],sizes[domain] = [],[]
        names = None
        for teacher in range(4):
            tasks, dims = stream(root,domain,teacher)
            check(names is None or names==list(tasks), "matched domain")
            names = list(tasks)
            c = Counts()
            for group in tasks.values():
                c.add(group)
            cells[domain].append(c)
            sizes[domain].append({**dims,"states":len(c.total),"weights":c.checkpoint()})
    return cells,sizes


def donors(cells, avoid):
    sources = []
    for domain in SOURCES:
        c = Counts()
        for ix,part in enumerate(cells[domain]):
            if ix != avoid:
                c = c.join(part)
        sources.append(c)
    return (Counts(),*sources,sources[0].join(sources[1]))
