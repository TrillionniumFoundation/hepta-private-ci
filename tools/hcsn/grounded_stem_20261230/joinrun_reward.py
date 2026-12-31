"""Isolated synthetic feedback head for a previously observed JoinRun transaction."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
SQL = "5e17b6c7fabc17361038af42df29f11dabb4bbb4c554e431b902ec2bd654aacc"
TASKS = "f5de383be9e6535c9b265aa597b02d85b8c94e9ac45be12ec68fac724cc057c5"
CONTROL = "509280ba171fe64077adba5997a63a8b992704128648c93e7c6af86798df9702"
N = 1023
ROLES = ("fixed", "address", "global", "region", "repeat", "disclosed_rule")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def key(obj):
    return json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("ascii")


def admit(anchor):
    need(sha((HERE/"joinrun_sql.py").read_bytes()) == SQL, "SQL module")
    sys.path.insert(0, str(HERE))
    import joinrun_sql as sql
    need(Path(sql.__file__).resolve() == HERE/"joinrun_sql.py", "source")
    w = sql.source()
    bundle = w.read_line()
    need(sha(key(bundle)+b"\n") == anchor, "anchor")
    data, _ = sql.material(w, bundle, anchor)
    target = sql.expected(data)
    need(len(target) < 360000 and len(target.splitlines()) == 49, "SQL envelope")
    response = sys.stdin.buffer.read(len(target))
    need(response == target, "SQL receipt")
    raw = (HERE/"joinrun_reward_tasks.json").read_bytes()
    need(sha(raw) == TASKS, "schedule")
    task = json.loads(raw)
    packet = json.loads((HERE/"kroute_packet.json").read_bytes())
    stocks = {r[1]:r[3] for r in data["ledgers"] if r[0] == 1}
    cities = [r[2:] for r in data["cities"] if r[0] == 1]
    cases = []
    for (idx, name), row in zip(packet["queries"], cities, strict=True):
        need(name == row[0], "city")
        cases.append([idx, *row, stocks[row[2]]])
    need(cases == task["cases"] and sorted(stocks) == task["regions"], "schedule/observations")
    need(sorted(task["train"]+task["eval"]) == list(range(26)), "disjoint")
    metadata = dict(schema="joinrun.synthetic.grades.1", sid=bundle["offer"]["sid"], anchor=anchor,
                    terminal=bundle["closing"]["terminal"], reply=sha(response), schedule=TASKS,
                    archive=bundle["acks"][1]["archive"], body=bundle["prepare"]["header"]["body"],
                    weight=bundle["prepare"]["header"]["weight"], model=bundle["prepare"]["header"]["model"])
    return task, metadata


def evaluate(case, rule):
    _, direction, threshold = rule
    return int(case[-1] >= threshold if direction == "min" else case[-1] <= threshold)


def simulated(task, metadata):
    # A closed artificial preference, not an application endorsement or a fact correction.
    records = []
    for i in task["train"]:
        case = task["cases"][i]
        records.append(dict(index=i, address=case[0], region=case[3], stock=case[5], observed=sha(key(case)),
                            reward=2*evaluate(case, task["rules"][0])-1))
    return dict(source=metadata, events=records)


class Candidate:
    def __init__(self, task):
        self.weights = bytearray(8*N)
        self.seen = {}
        self.groups = {}
        self.logs = []
        self.names = list(task["regions"])

    def read(self, index):
        return struct.unpack_from("<II", self.weights, 8*index)

    def apply(self, event):
        j = event["index"]
        if j in self.seen:
            need(key(event) == self.seen[j], "fork")
            return False
        address = event["address"]-1
        region = 1017 + self.names.index(event["region"])
        need(0 <= address < 1017 and 1017 <= region < N, "coordinates")
        field = int(event["reward"] == -1)
        need(field == self.groups.get(region, field), "inconsistent regional grade")
        target = [address] if region in self.groups else [address, region]
        entries = [(8*i+4*field, self.read(i)[field]) for i in target]
        need(all(prev == 0 for _, prev in entries), "repeat counter")
        for slot, prev in entries:
            struct.pack_into("<I", self.weights, slot, prev+1)
        self.logs.append(entries)
        self.groups[region] = field
        self.seen[j] = key(event)
        return True

    def reverse(self):
        shadow = bytearray(self.weights)
        for changes in reversed(self.logs):
            for offset, prior in reversed(changes):
                need(struct.unpack_from("<I", shadow, offset)[0] == prior+1, "counter mismatch")
                struct.pack_into("<I", shadow, offset, prior)
        need(shadow == bytes(8*N), "rollback")
        return sha(shadow)


def score(task, candidate, history):
    def total(view, rule):
        err = 0
        for i in task["eval"]:
            addr, _, _, group, _, _ = task["cases"][i]
            target = evaluate(task["cases"][i], rule)
            if view == "disclosed_rule":
                estimate = 840*target
            else:
                if view == "address":
                    s, f = candidate.read(addr-1)
                elif view == "region":
                    s, f = candidate.read(1017+candidate.names.index(group))
                elif view == "fixed":
                    s, f = 0, 0
                else:
                    picks = [r["reward"] for r in history if view == "global" or r["region"] == group]
                    s, f = picks.count(1), picks.count(-1)
                estimate, rem = divmod(840*(s+1), s+f+2)
                need(not rem, "scale")
            err += (estimate-840*target)**2
        return err
    losses = {v:[total(v, rule) for rule in task["rules"]] for v in ROLES}
    changed = sum(v != 0 for v, in struct.iter_unpack("<I", candidate.weights))
    need(changed == len(history) + len(candidate.groups), "locality")
    return dict(n=len(history), groups=len(candidate.groups), bytes=len(candidate.weights),
                changed=changed, weight=sha(candidate.weights), losses=losses)


def validate(submitted, reference):
    need(type(submitted) is dict and set(submitted) == {"source", "events"}, "format")
    need(key(submitted["source"]) == key(reference["source"]), "scope")
    need(type(submitted["events"]) is list and len(submitted["events"]) == len(reference["events"]), "count")
    for r, expected in zip(submitted["events"], reference["events"], strict=True):
        need(key(r) == key(expected), "feedback")


def negative_controls(reference, candidate):
    results = {}
    def reject(name, target, op):
        try:
            op()
        except ValueError as err:
            need(str(err) == target, "wrong refusal "+name)
            results[name] = target
        else:
            raise RuntimeError("accepted "+name)
    for field in reference["source"]:
        trial = deepcopy(reference)
        trial["source"][field] += "0"
        reject(field, "scope", lambda: validate(trial, reference))
    for field, value in (("index", 1), ("address", 0), ("stock", 0), ("region", "XX"),
                         ("reward", 0), ("observed", "")):
        trial = deepcopy(reference)
        trial["events"][0][field] = value
        reject(field, "feedback", lambda: validate(trial, reference))
    trial = deepcopy(reference)
    trial["events"][1]["reward"] *= -1
    reject("flipped", "feedback", lambda: validate(trial, reference))
    trial = deepcopy(reference)
    trial["events"].pop()
    reject("partial", "count", lambda: validate(trial, reference))
    event = dict(reference["events"][0])
    event["reward"] *= -1
    reject("conflict", "fork", lambda: candidate.apply(event))
    return results


def update(task, submitted, reference):
    validate(submitted, reference)
    records = submitted["events"]
    child = Candidate(task)
    history, claims = [], []
    for n in task["cuts"]:
        for event in records[len(history):n]:
            need(child.apply(event), "duplicate learning event")
            history.append(event)
        claims.append(score(task, child, history))
    need(len(history) == len(records), "coverage")
    final = sha(child.weights)
    need(all(not child.apply(event) for event in reversed(records)), "repeat")
    tests = negative_controls(reference, child)
    need(sha(child.weights) == final, "read-only controls")
    before, after = [claims[i]["losses"]["region"] for i in (0, -1)]
    regressions = [r[0] for j, r in enumerate(task["rules"]) if after[j] > before[j]]
    better = any(a < b for a, b in zip(after, before, strict=True))
    report = dict(positive=sum(r["reward"] == 1 for r in records), negative=sum(r["reward"] == -1 for r in records),
                  denominator=len(task["eval"])*840*840, claims=claims, regression=regressions,
                  promoted=not regressions and better)
    expected = (HERE/"joinrun_reward_reference.json").read_bytes()
    need(sha(expected) == CONTROL and key(json.loads(expected)) == key(report), "independent V8 control")
    need(not report["promoted"], "synthetic regression must block promotion")
    return dict(source=reference["source"], feedback=sha(key(submitted)+b"\n"), arithmetic=report,
                repeated=len(records), rejected=tests, reverse=child.reverse(), journal=sha(key(child.logs)),
                live=claims[0]["weight"], changed_facts=0, persistent_writes=0, external_judgements=0), child


def main(mode, anchor):
    task, metadata = admit(anchor)
    gold = simulated(task, metadata)
    if mode == "--labels":
        need(not sys.stdin.buffer.read(1), "extra")
        sys.stdout.buffer.write(key(gold)+b"\n")
        return
    need(mode in ("--demo", "--review", "--candidate"), "mode")
    if mode == "--demo":
        actual = gold
    else:
        raw = sys.stdin.buffer.readline(8193)
        need(0 < len(raw) <= 8192, "grades")
        actual = json.loads(raw.decode("ascii"))
        need(key(actual)+b"\n" == raw, "canonical")
    need(not sys.stdin.buffer.read(1), "extra")
    report, child = update(task, actual, gold)
    if mode == "--candidate":
        # Unpromoted research specimen only, without the factual field.
        sys.stdout.buffer.write(bytes(child.weights))
    else:
        sys.stdout.buffer.write(key(report)+b"\n")


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 3, "use -IB")
    main(sys.argv[1], sys.argv[2])
