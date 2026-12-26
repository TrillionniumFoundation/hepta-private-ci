"""Finite, resettable, read-only simulator on a public benchmark. No agent tools."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from math import comb, factorial
from pathlib import Path
import sys

from prefix import HERE, file_bytes, require
from retail_pointer import DB, READS, context, episodes, reference, tokens

TEACHERS = ("claude","gpt","mini","o4")
POLICIES = ("one","two","three","all","named")
LIMITS = dict(one=1, two=2, three=3, all=5, named=5)
MODES = ("source","reverse","permuted")
STARTS = (277,283,254,259)
FIELDS = ("trial","absent","missing","wrong","hits","full","reads","queries","off_reads",
          "off_queries","seen_targets","goals","needed","obtained","oracle")


@dataclass(frozen=True)
class Start:
    keys: tuple
    words: tuple
    earlier: int


def start(e, owner, users, orders):
    words, prior, pending = [], 0, False
    for m in e["messages"]:
        if m["role"] == "user" and not m.get("tool_calls"):
            words.append(tokens(m.get("content") or ""))
        elif m["role"] == "assistant":
            calls = m.get("tool_calls") or []
            if any(c["name"] not in READS for c in calls):
                break
            prior += sum(c["name"] == "get_order_details" for c in calls)
            pending = any(c["name"] == "get_user_details" for c in calls)
        elif (pending and m["role"] == "tool" and m.get("requestor") == "assistant" and
              not m.get("error") and (m.get("content") or "").lstrip().startswith("{")):
            row = json.loads(m["content"])
            if "orders" not in row:
                continue
            require(row.get("user_id") == owner and row["orders"] == users[owner]["orders"],
                    "simulator mismatch")
            keys = tuple(row["orders"])
            require(len(set(keys)) == len(keys) and 1 <= len(keys) <= 5 and
                    all(orders[k]["user_id"] == owner for k in keys), "roster")
            return Start(keys, tuple(words), prior)
    return None


@dataclass(frozen=True)
class Signal:
    multiple: bool
    named: bool
    title: bool
    option: bool


@dataclass(frozen=True)
class Record:
    # Local scoring metadata, never passed to the controller.
    order: str
    product: str | None
    signal: Signal


def open_slot(orders, catalog, s, index):
    """One order read and, if eligible, one separate simulated category lookup."""
    require(type(index) is int and 0 <= index < len(s.keys), "slot")
    k = s.keys[index]
    c = context(orders[k],s.words)
    if c is None:
        return Record(k,None,Signal(False,False,False,False))
    i = c.rule[0]
    p = c.products[i]
    require(catalog[p]["product_id"] == p and catalog[p]["variants"], "lookup")
    return Record(k,p,Signal(True,sum(map(any, c.named)) == 1,
                             bool(c.x[i,19]),bool(c.x[i,22])))


def control(n, observe, policy):
    """The next unopened anonymous slot is the only action apart from stop."""
    require(1 <= n <= 5 and policy in POLICIES, "policy")
    for i in range(min(n,LIMITS[policy])):
        x = observe(i)
        require(type(x) is Signal, "unexpected observation")
        if policy == "named" and x.named:
            return i+1
    return min(n,LIMITS[policy])


def visibility(n,g,b):
    require(1 <= g <= n and 0 <= b <= n, "budget")
    return F(comb(b,g),comb(n,g))


def outcome(goal, sequence):
    seen = {r.order:r.product for r in sequence}
    require(len(seen) == len(sequence) and goal and all(goal.values()), "scope")
    hits = sum(seen.get(k) in v for k,v in goal.items())
    present = sum(k in goal for k in seen)
    all_visible = present == len(goal)
    success = hits == len(goal)
    return (1,0,int(not all_visible),int(all_visible and not success),int(success),
            int(success and all(len(v) == 1 for v in goal.values())), len(seen),
            sum(p is not None for p in seen.values()), len(seen)-present,
            sum(p is not None and k not in goal for k,p in seen.items()),
            present,len(goal),sum(map(len,goal.values())),hits,int(all_visible))


def absent(goal):
    return (1,1,0,0,0,0,0,0,0,0,0,len(goal),sum(map(len,goal.values())),0,0)


def routes(n, mode):
    if mode == "source":
        return [tuple(range(n))]
    if mode == "reverse":
        return [tuple(reversed(range(n)))]
    require(mode == "permuted", "mode")
    return permutations(range(n))


def evaluate(orders, catalog, s, goal):
    if s is None:
        return {(m,k):absent(goal) for m in MODES for k in POLICIES}
    n = len(s.keys)
    require(set(goal).issubset(s.keys), "incomplete roster")
    # Each full permutation is a complete 'all' policy trace. Shorter policies see
    # only their requested prefix of these immutable, deterministic responses.
    archive = [open_slot(orders,catalog,s,i) for i in range(n)]
    results = {}
    for mode in MODES:
        totals = {k:Counter() for k in POLICIES}
        count = 0
        for path in routes(n,mode):
            row = tuple(archive[i] for i in path)
            part = {k:outcome(goal,row[:k]) for k in range(1,n+1)}
            for name in POLICIES:
                b = control(n, lambda i:row[i].signal, name)
                totals[name].update(dict(zip(FIELDS,part[b],strict=True)))
            count += 1
        require(count == (factorial(n) if mode == "permuted" else 1), "enumeration")
        for k in POLICIES:
            record = tuple(F(totals[k][name],count) for name in FIELDS)
            results[mode,k] = record
            if mode == "permuted" and k != "named":
                prob = visibility(n,len(goal), min(n,LIMITS[k]))
                require(record[-1] == prob and record[4] == prob*results["source","all"][4],
                        "exchangeability")
    return results


def format_row(row):
    vals = dict(zip(FIELDS,row,strict=True))
    require(sum(vals[k] for k in ("absent","missing","wrong","hits")) == 284
            and vals["trial"] == 284 and vals["full"] <= vals["hits"] <= vals["oracle"],
            "panel")
    vals["calls"] = vals["reads"]+vals["queries"]
    vals["net"] = vals["hits"]-F(vals["calls"],20)
    return {k:str(t) for k,t in vals.items()}


def main(tau, retail):
    orders, catalog, owners, goals = reference(retail)
    users = json.loads(file_bytes(retail,DB))["users"]
    output = {}
    for i,t in enumerate(TEACHERS):
        counts = Counter()
        sums = {(m,k):[F(0)]*len(FIELDS) for m in MODES for k in POLICIES}
        for e in episodes(tau,i):
            task = e["task_id"]
            if task not in owners:
                continue
            s = start(e, owners[task], users,orders)
            if s is not None:
                counts["starts"] += 1
                counts["earlier"] += s.earlier > 0
                counts["length_"+str(len(s.keys))] += 1
                counts["permutations"] += factorial(len(s.keys))
                counts["explicit"] += any(k.lstrip("#") in sentence
                                          for k in s.keys for sentence in s.words)
            for tag, record in evaluate(orders,catalog,s,goals[task]).items():
                sums[tag] = [x+y for x,y in zip(sums[tag],record,strict=True)]
        require(counts["starts"] == STARTS[i] and counts["explicit"] == 0, "starts")
        results = {m:{k:format_row(sums[m,k]) for k in POLICIES} for m in MODES}
        require(all(results[m]["all"] == results["source"]["all"] for m in MODES), "all orders")
        output[t] = dict(summary=counts,results=results)
    out = dict(cost="1/20", panels=output, code={f:sha256((HERE/f).read_bytes()).hexdigest()
               for f in ("ROSTER_PLAN.md","roster.py","retail_pointer.py","prefix.py","sources.json")})
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
