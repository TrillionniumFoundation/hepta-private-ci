"""Reconcile the public traces and, optionally, the original per-step files and SQL rows."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
FIELDS = ("dense_macs","neural_calls","events","output_bytes")
LANES = ("plain","alternate")


def check(ok):
    if not ok:
        raise ValueError("shared record mismatch")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(value):
    return sha(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode())


def read(p):
    return json.loads(p.read_bytes())


def cost(n,extra):
    # Two four-projection blocks and the byte prediction per token.
    unit = sum(8*w*w+256*w for w in ([32,16] if extra else [32]))
    return dict(zip(FIELDS,(unit*n,1+int(extra),1,1),strict=True))


def stored(db,run):
    def rows(table,sort,keys):
        items = []
        for record in db.execute(f"SELECT * FROM {table} WHERE run_id=? ORDER BY {sort}",(run,)):
            entry = dict(record)
            for k in keys:
                entry[k] = json.loads(entry[k])
            items.append(entry)
        return items
    single, = rows("runs","run_id",("initial","remaining"))
    return dict(run=single,processes=rows("processes","process_id",("actions","binding")),
                operations=rows("operations","operation_id",("ticket",)),
                events=rows("events","sequence",("payload",)))


def reconcile(db,base,name,entry,expected):
    state = stored(db,name)
    check(pin(state)==entry["ledger"])
    check(state["run"]["initial"]==entry["initial"] and state["run"]["remaining"]==entry["remaining"])
    check([e["payload"]["operation_id"] for e in state["events"] if e["kind"]=="admit"]==entry["order"])
    paid = {x["operation_id"]:x for x in state["operations"]}
    check(set(paid)==set(expected))
    all_rows = {}
    for mode in LANES:
        values = []
        lane = entry["lanes"][mode]
        for phase,key in (("first","before"),("second","after")):
            part = read(base/f"{name}.{mode}.{phase}.json")
            check(len(part)==8 and pin(part)==lane[key])
            values.extend(part)
        for i,r in enumerate(values):
            key = f"{mode}.{i:02}"
            row = paid[key]
            check(row["result_digest"]==r["state"] and row["process_id"]==mode)
            check(row["outcome"]==("succeeded" if i!=15 else "stopped"))
            check(r["remaining"]==lane["left"][i] and r["measured"]==row["ticket"]["cost"]==expected[key])
            check(row["ticket"]["frontier"]["epoch"]==i//8)
            check(row["ticket"]["frontier"]["revision"]==i+1)
            if i:
                check(row["ticket"]["frontier"]["state_digest"]==values[i-1]["state"])
        check(values[-1]["state"]==lane["final"] and pin([r["byte"] for r in values])==lane["bytes"])
        all_rows[mode] = values
    a,b = (all_rows[k] for k in LANES)
    return [i for i,(u,v) in enumerate(zip(a,b,strict=True)) if u["byte"]!=v["byte"]]


def inspect(raw,directory=None):
    blob = raw.read_bytes()
    result = json.loads(blob)
    check(result["plan"]=="4745bcaf6082d46709c40a8c57174bf6a7f020dc" and
          result["main"]=="a8119162d689c9b5ee950ff85bad29226a501c78")
    for name in ("shared_tokens.py","shared_trial.py","carry_host.py"):
        check(sha((HERE/name).read_bytes())==result["scripts"][name])
    check(all(result[k] is False for k in ("training","semantic_scoring","real_consumption","settlement")))
    db = None
    if directory is not None:
        db = sqlite3.connect((directory/"budget.db").resolve().as_uri()+"?mode=ro",uri=True)
        check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
        db.row_factory = sqlite3.Row
    tally = Counter()
    interleave, different = {}, {}
    for seed in (2963,2965,2967):
        for idx,p in enumerate((3,7)):
            key = f"s{seed}p{idx}"
            r = result["runs"][key]
            check(r["prompt_count"]==p and r["events"]==69 and r["seed"]==seed)
            order = r["order"]
            expected = {}
            for mode in LANES:
                lane = r["lanes"][mode]
                check([n for n in order if n.startswith(mode+".")]==[f"{mode}.{i:02}" for i in range(16)])
                reverse = [0]
                for j in range(15,-1,-1):
                    extra = mode=="alternate" and j%2==0
                    n = 1 if j else p
                    expected[f"{mode}.{j:02}"] = cost(n,extra)
                    reverse.append(reverse[-1]+n*(6 if extra else 4)+3*int(extra and not j))
                check(lane["left"] == list(reversed(reverse[:-1])))
            check(len(order)==32 and set(order)==set(expected))
            check(all(int(n.split(".")[1])//8==j//16 for j,n in enumerate(order)))
            interleave[key] = sum(a.split(".")[0]!=b.split(".")[0] for a,b in zip(order,order[1:]))
            check(set(r["initial"])==set(r["remaining"])==set(FIELDS))
            for axis in FIELDS:
                balance = r["initial"][axis]
                for operation in order:
                    balance -= expected[operation][axis]
                    check(balance>=0)
                check(balance==r["remaining"][axis]==0)
                tally[axis] += r["initial"][axis]
            same = r["lanes"]["plain"]["bytes"]==r["lanes"]["alternate"]["bytes"]
            if db:
                steps = reconcile(db,directory,key,r,expected)
                check(bool(steps) != same)
                if steps:
                    different[key] = steps
            elif not same:
                different[key] = None
    crash = result["crash"]
    check(crash["reserved"]==crash["observed"]["actual"]==cost(3,False))
    check((crash["exit"],crash["pending"],crash["committed"],crash["rejected_after_exit"])==(86,1,0,4))
    check(crash["short_output_refused"] is True and len(result["runs"])==6)
    if db:
        c = stored(db,"interrupted")
        check(len(c["operations"])==1 and c["operations"][0]["outcome"]=="pending")
        check(c["operations"][0]["result_digest"] is None)
        check(c["operations"][0]["ticket"]["cost"]==crash["reserved"])
        for name,n in crash["reserved"].items():
            check(c["run"]["initial"][name]-c["run"]["remaining"][name]==n)
        check(stored(db,"small")["operations"]==[])
        db.close()
    return dict(source=sha(blob),total=dict(tally),different=different,actor_changes=interleave,
                checked_database=directory is not None,successful_steps=192,restores=12,
                control_steps=192,post_forward_pending=1)


if __name__=="__main__":
    print(json.dumps(inspect(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
