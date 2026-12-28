"""One-shot paired blind evaluation ledger. Standard library, no model or network calls."""
from collections import Counter
from functools import lru_cache
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path
import argparse
import json
import re
import sqlite3
import time

from sign_gate import alpha, cutoff

EXPOSED = "d8acf5400b739f02de7d0723c6771e24d84d7e203ad5c9b8cea771ed71cb2293"
REQUIRED = {"parent", "best_expert", "simple_merge", "low_cost"}
COST = ("training", "inference", "transfer", "evaluation")
PLAN_KEYS = "schema study horizon generation hepta chain metric_sha environment_sha evaluator_sha policy slots clusters"
POLICY_KEYS = "cost_price cluster_budget total_budget retention_floor_bps margin minimum_mean max_drop"
ROW_KEYS = "cluster task_sha slot loaded_sha started_at finished_at ack_at receipt_sha status quality costs retention_bps"
MAX_TIME = 4_102_444_800

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)

def digest(x):
    return sha256(canonical(x).encode()).hexdigest()

def load(path):
    def as_map(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj
    return json.loads(Path(path).read_text(), object_pairs_hook=as_map)

def fields(x, required):
    require(type(x) is dict and set(x) == set(required.split()), "expected fields " + required)

def integer(x, low=0, high=10**12):
    require(type(x) is int and low <= x <= high, "integer out of range")

def hex_id(x, size=64):
    require(type(x) is str and len(x) == size and re.fullmatch("[0-9a-f]+",x), "digest or blind ID")

def validate(p, now):
    fields(p, PLAN_KEYS)
    require(p["schema"]=="paired-v1", "schema")
    hex_id(p["study"], 16)
    for k in ("hepta","chain"):
        hex_id(p[k],40)
    for k in ("metric_sha","environment_sha","evaluator_sha"):
        hex_id(p[k])
    integer(p["horizon"], 1, 10000)
    integer(p["generation"], 1, p["horizon"])
    rules = p["policy"]
    fields(rules, POLICY_KEYS)
    for k,v in rules.items():
        integer(v)
    integer(rules["retention_floor_bps"],0,10000)
    integer(rules["cost_price"],1)
    slots = p["slots"]
    require(type(slots) is dict and 5<=len(slots)<=37, "version roster")
    controls, artifacts = set(), set()
    for token, model in slots.items():
        hex_id(token, 16)
        fields(model, "role artifact_sha")
        hex_id(model["artifact_sha"])
        require(model["artifact_sha"] not in artifacts, "duplicate artifact")
        artifacts.add(model["artifact_sha"])
        role = model["role"]
        require(type(role) is str and role in REQUIRED | {"candidate","persistence"}, "role")
        if role != "candidate":
            require(role not in controls, "duplicate baseline")
            controls.add(role)
    require(controls>=REQUIRED and len(slots)>len(controls), "required baselines or candidate missing")
    clusters = p["clusters"]
    require(type(clusters) is list and 1<=len(clusters)<=512, "cluster count")
    names, sources, packs = set(), set(), set()
    for c in clusters:
        fields(c, "id source_sha task_sha opens due")
        hex_id(c["id"], 16)
        for k in ("source_sha","task_sha"):
            hex_id(c[k])
            require(c[k]!=EXPOSED, "previously exposed dataset")
        integer(c["opens"],now+1,MAX_TIME)
        integer(c["due"],c["opens"]+1,MAX_TIME)
        names.add(c["id"])
        sources.add(c["source_sha"])
        packs.add(c["task_sha"])
    require(len(names)==len(sources)==len(packs)==len(clusters) and sources.isdisjoint(packs),
            "repeated cluster, source or task")
    return max(c["due"] for c in clusters)

def blind(p,pin):
    # The trusted custodian keeps the version key and loaded hashes private.
    return dict(pin=pin, slots=sorted(p["slots"]),
                clusters=[{k:c[k] for k in ("id","task_sha","opens","due")} for c in p["clusters"]],
                **{k:p[k] for k in ("metric_sha","environment_sha","evaluator_sha")})

def receipt_map(p,book,pin,now):
    fields(book,"pin metric_sha environment_sha evaluator_sha rows")
    require(book["pin"]==pin, "different registration")
    for k in ("metric_sha","environment_sha","evaluator_sha"):
        require(book[k]==p[k],"unfrozen "+k)
    require(type(book["rows"]) is list, "receipt list")
    clusters={c["id"]:c for c in p["clusters"]}
    out, used = {}, set()
    for row in book["rows"]:
        fields(row, ROW_KEYS)
        key=(row["cluster"],row["slot"])
        require(key not in out and key[0] in clusters and key[1] in p["slots"],"duplicate or undeclared pair")
        c=clusters[key[0]]
        require(row["task_sha"]==c["task_sha"] and row["loaded_sha"]==p["slots"][key[1]]["artifact_sha"],
                "task or version mismatch")
        hex_id(row["receipt_sha"])
        require(row["receipt_sha"] not in used, "repeated receipt")
        used.add(row["receipt_sha"])
        integer(row["started_at"], c["opens"], now)
        integer(row["finished_at"], row["started_at"], now)
        if row["ack_at"] is not None:
            integer(row["ack_at"], row["finished_at"], now)
        require(row["status"] in ("ok","failed"), "status")
        fields(row["costs"], " ".join(COST))
        for cost in row["costs"].values():
            integer(cost)
        if row["status"]=="ok":
            integer(row["quality"],-10**9,10**9)
            integer(row["retention_bps"],0,10000)
        else:
            require(row["quality"] is row["retention_bps"] is None, "failed scores must be null")
        out[key] = row
    return out

@lru_cache(maxsize=2048)
def evidence(n, wins, budget):
    """Exact fair-coin tail, and conservative grid inversion under constant iid success p."""
    weights=[comb(n,k) for k in range(wins,n+1)]
    tail=Fraction(sum(weights),1<<n)
    lo, hi=0,10000
    if wins:
        rhs=budget.numerator*10000**n
        while hi-lo>1:
            mid=(lo+hi)//2
            num=sum(c*mid**k*(10000-mid)**(n-k) for k,c in enumerate(weights,wins))
            if num*budget.denominator <= rhs:
                lo=mid
            else:
                hi=mid
    return str(tail),lo

def _score(p, rows):
    policy=p["policy"]
    candidates=sorted(k for k,m in p["slots"].items() if m["role"]=="candidate")
    controls=sorted(set(p["slots"])-set(candidates))
    g,k,n=p["generation"],len(candidates),len(p["clusters"])
    budget, threshold=alpha(g,k),cutoff(n,g,k)
    report=dict(generation=g, candidates=k, clusters=n, alpha_per_candidate=str(budget),
                required_wins=threshold, by_candidate={}, automatic_upgrade=False)
    cost=lambda r:sum(r["costs"].values())
    net=lambda r:r["quality"]-policy["cost_price"]*cost(r)
    totals={s:sum(cost(r) for (_,slot),r in rows.items() if slot==s) for s in p["slots"]}
    report["observed_cost_by_slot"]=totals
    for slot in candidates:
        wins=returned=timely=0
        gains,details=[],[]
        involved=controls+[slot]
        for c in p["clusters"]:
            names=[(c["id"],s) for s in involved]
            present=[rows[key] for key in names if key in rows]
            reasons=[]
            if len(present)!=len(names):
                reasons.append("missing")
            else:
                returned+=1
                if any(r["status"]!="ok" for r in present):
                    reasons.append("failed")
                if any(r["ack_at"] is None for r in present):
                    reasons.append("unacknowledged")
                if any(r["ack_at"] is not None and r["ack_at"]>c["due"] for r in present):
                    reasons.append("late")
            gain=None
            if not reasons:
                timely+=1
                model=present[-1]
                gain=net(model)-max(net(r) for r in present[:-1])
                gains.append(gain)
                if gain<=policy["margin"]:
                    reasons.append("below_or_equal_margin")
                if gain < -policy["max_drop"]:
                    reasons.append("severe_regression")
                if model["retention_bps"]<policy["retention_floor_bps"]:
                    reasons.append("retention")
                if any(cost(r)>policy["cluster_budget"] for r in present):
                    reasons.append("cost")
                wins+=int(not reasons)
            details.append(dict(cluster=c["id"],net_gain=gain,win=not reasons,reasons=reasons))
        tail,lower=evidence(n,wins,budget)
        count_ok=threshold is not None and wins>=threshold
        reason_counts=Counter(r for d in details for r in d["reasons"])
        blocked=[]
        if not count_ok: blocked.append("sign_test")
        if timely!=n: blocked.append("incomplete")
        if any(totals[s]>policy["total_budget"] for s in involved): blocked.append("total_cost")
        for flag in ("severe_regression","cost","retention"):
            if reason_counts[flag]: blocked.append(flag)
        if timely==n and sum(gains)<=n*policy["minimum_mean"]: blocked.append("mean_gain")
        report["by_candidate"][slot]=dict(
            returned=returned, timely=timely, missing=n-returned, late_or_invalid=returned-timely,
            wins=wins, nonwins=n-wins, null_tail=tail, iid_lower_bps=lower,
            count_threshold_met=count_ok, reason_counts=dict(reason_counts),
            mean_net_gain=str(Fraction(sum(gains),n)) if timely==n else None,
            min_net_gain=min(gains) if timely==n else None,
            blocked=blocked, screen_pass=not blocked, pairs=details)
    return report

class Ledger:
    """Single-custodian, single-study journal. Distinct from an externally notarized registry."""
    def __init__(self, path, clock=time.time):
        self.clock=clock
        self.db=sqlite3.connect(str(path))
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS trials (
            g INTEGER PRIMARY KEY, pin TEXT UNIQUE NOT NULL, frozen TEXT NOT NULL,
            deadline INTEGER NOT NULL, closed INTEGER, book TEXT, report TEXT
        );
        CREATE TABLE IF NOT EXISTS reserved (
            category TEXT NOT NULL, key TEXT NOT NULL, g INTEGER NOT NULL,
            PRIMARY KEY(category,key)
        );
        """)

    def _reserve(self, category, key, g):
        try:
            self.db.execute("INSERT INTO reserved VALUES (?,?,?)",(category,key,g))
        except sqlite3.IntegrityError:
            raise ValueError("already reserved "+category) from None

    def register(self, plan):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now=int(self.clock())
            due=validate(plan,now)
            g=plan["generation"]
            prior=self.db.execute("SELECT g,pin,frozen,closed,report FROM trials ORDER BY g DESC LIMIT 1").fetchone()
            previous=None
            if prior is None:
                require(g==1,"first generation must be one")
            else:
                old=json.loads(prior[2])["plan"]
                require(g==prior[0]+1 and prior[3] is not None and now>=prior[3],"generation order or open predecessor")
                for key in ("study","horizon","schema"):
                    require(old[key]==plan[key],"changed "+key)
                previous=digest(dict(pin=prior[1],report=json.loads(prior[4])))
            frozen=dict(plan=plan,registered_at=now,previous=previous)
            pin=digest(frozen)
            for slot in plan["slots"]:
                self._reserve("slot",slot,g)
            for cluster in plan["clusters"]:
                for key in ("id","source_sha","task_sha"):
                    self._reserve("id" if key=="id" else "holdout",cluster[key],g)
            self.db.execute("INSERT INTO trials(g,pin,frozen,deadline) VALUES(?,?,?,?)",
                            (g,pin,canonical(frozen),due))
        return blind(plan,pin)

    def _read(self,pin):
        row=self.db.execute("SELECT g,frozen,deadline,closed,book,report FROM trials WHERE pin=?",(pin,)).fetchone()
        require(row is not None,"unregistered")
        g,raw,due,closed,book,report=row
        frozen=json.loads(raw)
        require(digest(frozen)==pin and frozen["plan"]["generation"]==g,"registration mismatch")
        require(validate(frozen["plan"],frozen["registered_at"])==due,"deadline mismatch")
        return frozen["plan"],due,closed,book,report

    def close(self,pin,book):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now=int(self.clock())
            plan,due,closed,_,_=self._read(pin)
            require(closed is None,"already closed")
            require(now>due,"window still open")
            rows=receipt_map(plan,book,pin,now)
            for row in rows.values():
                self._reserve("receipt",row["receipt_sha"],plan["generation"])
            result=_score(plan,rows)
            result.update(pin=pin,closed_at=now,book_sha=digest(book))
            self.db.execute("UPDATE trials SET closed=?,book=?,report=? WHERE pin=?",
                            (now,canonical(book),canonical(result),pin))
        return result

    def replay(self,pin):
        plan,due,closed,raw,record=self._read(pin)
        require(closed is not None and closed>due,"not closed")
        book=json.loads(raw)
        result=_score(plan,receipt_map(plan,book,pin,closed))
        result.update(pin=pin,closed_at=closed,book_sha=digest(book))
        require(canonical(result)==record,"replay mismatch")
        return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger")
    subs=parser.add_subparsers(dest="command",required=True)
    subs.add_parser("register").add_argument("plan")
    close=subs.add_parser("close")
    close.add_argument("pin")
    close.add_argument("book")
    subs.add_parser("replay").add_argument("pin")
    args=parser.parse_args()
    db=Ledger(args.ledger)
    try:
        if args.command=="register":
            result=db.register(load(args.plan))
        elif args.command=="close":
            result=db.close(args.pin,load(args.book))
        else:
            result=db.replay(args.pin)
        print(json.dumps(result,sort_keys=True,indent=2))
    except (ValueError, TypeError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    finally:
        db.db.close()

if __name__=="__main__":
    main()
