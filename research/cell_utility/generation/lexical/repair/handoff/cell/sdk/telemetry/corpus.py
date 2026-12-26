"""Only public archive projections. No invocation, argument, transcript or per-trial export."""
from collections import Counter
import json

from prefix import task_root
from .......data import require
from .....simulator import REV
from ..observation.fixture import extra
from ..transfer.history import git

METHODS = ("get_customer_by_phone", "get_customer_by_id", "get_customer_by_name", "get_details_by_id",
           "suspend_line", "resume_line", "get_bills_for_customer", "send_payment_request",
           "get_data_usage", "enable_roaming", "disable_roaming", "transfer_to_human_agents", "refuel_data")
CODES = {name: i for i, name in enumerate(METHODS)}
WIDTH = len(METHODS)+1
PRIMARY = ("gpt", "claude", "o4", "mini")
DEFAULT = ("bce33ce98057cb58d22815d328396d41bf9ef1ba", "25242a9374cc025c219fbd7b8eec94d48acd8ac5",
           "17d091253fb096b00dfa62a1e8858cdbdae1e007", "dbf2417f7878315b80fc9c9605a9dbf93fe04fd6")


def catalogue(repo):
    items = git(repo, "ls-tree", "-r", REV, "--", "data/tau2/results/final").decode().splitlines()
    files = [(line.split()[2], line.split()[-1].split("/")[-1]) for line in items
             if "_telecom" in line and line.endswith(".json")]
    ordered = [*DEFAULT, *sorted(oid for oid, _ in files if oid not in DEFAULT)]
    require(len(ordered) == len(set(ordered)) == len(files) == 18, "pinned archives")
    index = {}
    for i, oid in enumerate(ordered):
        name = dict(files)[oid]
        if i < 4:
            key = PRIMARY[i]
        else:
            group = "gpt" if name.startswith("gpt-4.1-2025") else "o4"
            base = "workflow" if "telecom-workflow" in name else "direct"
            mode = name.split("_")[2]
            key = "-".join((group, base, mode))
        require(key not in index, "unique public source")
        index[key] = oid
    return index


def symbol(m):
    require(type(m["error"]) is bool and isinstance(m["content"], str), "public result schema")
    if m["error"]:
        return 0
    length = len(m["content"].encode("utf8"))
    return 1+sum(length >= boundary for boundary in (128, 256, 512, 1024, 2048))


def project(messages, stats):
    pending, group, output = [], [], []
    for m in messages:
        role = m["role"]
        if role == "assistant":
            require(not pending, "no intervening assistant request during a batch")
            pending = [(c["id"], CODES.get(c["name"], WIDTH-1)) for c in m.get("tool_calls") or ()]
            stats.update(requests=len(pending), parallel=int(len(pending) > 1))
        elif role == "tool" and m["requestor"] == "assistant":
            token, method = pending.pop(0)
            require(token == m["id"], "archive response aligns with the request order")
            label = symbol(m)
            stats.update(replies=1, errors=int(label == 0), outside=int(method == WIDTH-1))
            group.append((method, label))
            if not pending:
                output.append(tuple(group))
                group.clear()
    if group:
        stats["partial"] += 1
        output.append(tuple(group))
    stats.update(unfinished=len(pending), trials=1, empty=int(not output))
    return tuple(output)


def load(repo, training):
    split = json.loads(extra(repo, "split_tasks.json"))
    train, test = [set(split[key]) for key in ("train", "test")]
    require(len(train) == 74 and len(test) == 40 and not train & test, "old partition")
    selected = sorted(train if training else test, key=lambda x: task_root("telecom", x))
    groups, audit = {}, {}
    for key, oid in catalogue(repo).items():
        lookup = {task: {} for task in selected}
        stats = Counter()
        archive = json.loads(git(repo, "cat-file", "blob", oid))
        for trial in archive["simulations"]:
            identity = trial["task_id"]
            if identity not in lookup:
                continue
            position = trial["trial"]
            require(position in range(4) and position not in lookup[identity], "unique public episode")
            lookup[identity][position] = project(trial["messages"], stats)
        del archive
        require(stats["replies"]+stats["unfinished"] == stats["requests"], "count all trailing omissions")
        groups[key] = tuple(tuple(lookup[t][i] for i in range(4)) for t in selected)
        audit[key] = stats
    return groups, audit


def remote(target):
    if target in PRIMARY:
        i = PRIMARY.index(target)
        return PRIMARY[(i+1) % 4], PRIMARY[(i+2) % 4]
    return tuple(k for k in PRIMARY if not target.startswith(k+"-"))[:2]


def select(key, source):
    a, b = remote(key)
    names = dict(L=[key]*37, LL=[key]*74, LA=[key]*37+[a]*37,
                 LAB=[key]*37+[a]*18+[b]*19, LBA=[key]*37+[b]*18+[a]*19,
                 A=[a]*74, AB=[a]*37+[b]*37)
    return names[source]


def compact(groups, seen, mode):
    """Retain empty trials in the directory. A dropped repeat contributes no symbols."""
    output, counts = [], Counter()
    for task in groups:
        if mode == "task":
            seen = set()
        kept = []
        for episode in task:
            if mode != "full" and episode in seen:
                counts["removed"] += 1
                kept.append(())
            else:
                counts["retained"] += 1
                seen.add(episode)
                kept.append(episode)
        output.append(tuple(kept))
    return tuple(output), counts
