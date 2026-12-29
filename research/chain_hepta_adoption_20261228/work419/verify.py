"""Verify the stored synthetic database, every published prefix and the process transcript."""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip
import json
import runpy
import sqlite3
import sys
import tempfile

P = Path(__file__).resolve().parent


def ck(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return sha256(data).hexdigest()


def verify_database(data, source):
    # Work only with a copy of the already checkpointed database. No WAL is available.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"copy.db"
        path.write_bytes(data)
        conn = sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)
        try:
            ck(conn.execute("PRAGMA integrity_check").fetchall()==[("ok",)], "SQLite")
            ck(not conn.execute("PRAGMA foreign_key_check").fetchall(), "links")
            index, pins = conn.execute("SELECT directory,pins FROM meta WHERE k=1").fetchone()
            ck(index == b64decode(source["index"]) and pins == b64decode(source["pins"]), "descriptor")
            parts = conn.execute("SELECT seq,role,q,r FROM parts ORDER BY seq,role").fetchall()
            history = conn.execute("SELECT seq,id,prev FROM history ORDER BY seq").fetchall()
            heads = conn.execute("SELECT k,seq,id FROM head").fetchall()
            ck(len(parts)==9 and len(history)==5 and len(heads)==1, "counts")
            ck(heads == [(1,4,history[-1][1])] and history[0] == (0,bytes(32),bytes(32)), "active head")
            ck(conn.execute("SELECT count(*) FROM sqlite_schema WHERE type='trigger'").fetchone()[0]==6,
               "immutable table triggers")
        finally:
            conn.close()
        ck(path.read_bytes()==data and len(list(Path(folder).iterdir()))==1, "single read-only file")
    return index, json.loads(pins), parts, history


def prefixes(data, source):
    index, pins, parts, history = verify_database(data, source)
    ck(sha(index)=="bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785", "HSD2")
    ck(sha((P/"reader408.py").read_bytes())=="26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d",
       "reader")
    Reader = runpy.run_path(str(P/"reader408.py"))["Reader"]
    Receiver = runpy.run_path(str(P/"stripe412.py"))["Receiver"]
    r = Receiver(index,sha(index))
    code = sha256()
    views = {"0":dict(seq=0,id=bytes(32).hex(),transcript=code.hexdigest(),frames=0,transferred=0)}
    k = transferred = 0
    for n, group in enumerate(source["steps"],1):
        for role,(q0,r0) in sorted(group.items()):
            j,who,q,res = parts[k]
            k += 1
            ck((n,role,b64decode(q0),b64decode(r0)) == (j,who,q,res), "P414 messages")
            ck(q[:37] == b"HSQ2"+bytes.fromhex(sha(index))+role.encode(), "role")
            r.accept(res,q)
            code.update(q)
            code.update(res)
            transferred += len(q)+len(res)
        # A cold read for each prefix instead of the incremental reader used by each child.
        v = Reader.from_receiver(r,r.size,pins["expected_sha256"],pins["pin"],pins["frame_sha256"]).load(n)
        ck(history[n] == (n,v.frame[-32:],v.frame[69:101]) and v.frame[69:101]==history[n-1][1], "ancestry")
        f = pins["frames"][n-1]
        ck((sha(v.frame),sha(v.hidden),sha(v.visible)) == (f["checkpoint"],f["hidden"],f["visible"]), "values")
        for blob in (v.frame,v.hidden,v.visible):
            code.update(blob)
        views[str(n)] = dict(seq=n,id=v.frame[-32:].hex(),transcript=code.hexdigest(),frames=n,transferred=transferred)
    ck(k==9 and transferred==3640 and sha(r.full())==pins["expected_sha256"], "complete replay")
    return views


def inspect(result, views):
    ck(result["views"] == views, "only whole visible histories")
    active, staged = 0, 0
    processes, complete, tx = {}, set(), {}
    phase = []
    ticks = Counter()
    peak_r = peak_w = 0
    cold = []
    old_first = 0
    seen = set()
    for event in result["events"]:
        name, kind = event[:2]
        ticks[kind] += 1
        if kind == "start":
            mode, step = event[2:]
            ck(name not in processes and name not in complete, "fresh child")
            processes[name] = (mode, step)
            ticks["child_"+mode] += 1
            live_r = sum(x[0]=="read" for x in processes.values())
            live_w = len(processes)-live_r
            ck(live_r<=2 and live_w<=1, "concurrency")
            peak_r, peak_w = max(peak_r,live_r), max(peak_w,live_w)
            if mode != "read":
                ck(not phase and (step==active+1 or mode=="fold"), "writer order")
            continue
        mode, step = processes[name]
        if kind == "exit":
            ck(event[2]==0, "normal exit")
            if mode!="read":
                ck(phase == {"stage":["staged"],"before_pointer":["closed_before_pointer"],
                        "before_commit":["closed_before_commit"],"publish":["history_uncommitted",
                        "head_uncommitted","published"],"fold":["folded"]}[mode], "transaction order")
                phase.clear()
            tx.pop(name,None)
            del processes[name]
            complete.add(name)
            continue
        obj = event[2]
        if mode == "read":
            if kind in ("renew","open"):
                ck((name in tx)==(kind=="renew"), "snapshot boundary")
                tx[name] = active
            elif kind == "once":
                ck(name not in tx, "cold view")
                if name.startswith("cold_"):
                    ck(name[5:] in complete or name=="cold_final", "fresh after writer exit")
                    cold.append((name,active))
            else:
                ck(kind=="repeat" and name in tx, "retained transaction")
            ck(obj == {"view":tx.get(name,active)}, "reader cannot mix versions")
            if name=="A" and active>1 and kind=="repeat":
                ck(tx[name]==1, "oldest reader")
                old_first += 1
            if name.startswith("B"):
                if kind=="once":
                    ck(phase == ["history_uncommitted"], "history hidden")
                elif kind=="open":
                    ck(phase[-1:] == ["head_uncommitted"], "pointer hidden")
                elif kind=="repeat":
                    ck(active==tx[name]+1 and "publish"+str(active) in complete, "survives commit")
                else:
                    ck(kind=="renew" and tx[name]==active, "fresh sees commit")
                seen.add((int(name[1:]),kind))
            continue
        phase.append(kind)
        if kind=="staged":
            ck(staged==active and obj==dict(old=active,pending=step), "staged separately")
            staged=step
        elif kind in ("closed_before_pointer","closed_before_commit","history_uncommitted"):
            ck(step==staged and obj==dict(old=active), "old until commit")
        elif kind in ("head_uncommitted","published"):
            ck(step==staged and obj==dict(pending=step), "candidate")
            if kind=="published":
                active=step
        else:
            ck(kind=="folded" and active==4 and obj==dict(view=4) and len(processes)==1, "maintenance")
    schedule = [("cold_"+q+str(i),i-(q!="publish")) for i in range(1,5)
                for q in ("stage","before_pointer","before_commit","publish")]+[("cold_final",4)]
    ck(cold==schedule and not processes and len(complete)==40, "all restarts")
    ck(seen == {(n,k) for n in range(1,5) for k in ("once","open","repeat","renew")}, "reader B schedule")
    ck(result["events"][-2]==["detached","once",{"view":4}], "detached reader")
    ck(active==staged==4 and peak_w==1 and peak_r==2, "published chain")
    return dict(children=len(complete),readers=ticks["child_read"],writers_and_maintenance=len(complete)-ticks["child_read"],
                max_readers=peak_r,max_writers=peak_w,post_phase_cold_opens=16,uncommitted_closures=8,
                detached_opens=1,successful_exits=ticks["exit"],observed_reader_views=sum(ticks[k] for k in
                ("once","open","renew","repeat")),first_snapshot_rechecks_after_later_commits=old_first,
                published=ticks["published"],mixed_observed=0)


def main(path, clone):
    result = json.loads(path.read_bytes())
    source = (P/"inputs419.json").read_bytes()
    ck(sha(source)==result["input"]=="1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a","P414")
    ck(result["modules"]=={k:sha((P/k).read_bytes()) for k in ("reader408.py","stripe412.py","worker419.py")}, "code")
    data = gzip.decompress(clone.read_bytes())
    ck(result["detached_before_read"]==dict(bytes=len(data),files=1,sha256=sha(data)), "clone")
    views = prefixes(data,json.loads(source))
    stats = inspect(result, views)
    sizes = result["observed_sizes"]
    ck(sizes[-1]["logical_sizes_B"]["wal"] == 0 and sizes[-1]["logical_sizes_B"]["db"] == len(data), "folded")
    before = sizes[-2]["logical_sizes_B"]
    if path == P/"detach419.json":
        pilot = json.loads((P/"witness419.json").read_bytes())
        worker = (P/"worker419.py").read_bytes()
        early = worker[:worker.index(b'    if mode == "fold":')] + worker[worker.index(b'    conn.execute("BEGIN IMMEDIATE")'):]
        ck(pilot["modules"]["worker419.py"] == sha(early), "early worker before maintenance")
        ck(pilot["events"] == result["events"][:160] and pilot["views"] == views, "early run")
        ck((P/"observed419.json").read_bytes() == path.read_bytes(), "capture equals ordinary run")
    return dict(version=[result["python"],result["sqlite"]],prefix_checkpoint_ids=[views[str(n)]["id"] for n in range(1,5)],
                stats=stats, cumulative_p414_bytes=[views[str(n)]["transferred"] for n in range(1,5)],
                distinct_frames=4, history_rows=4, response_records=9, persisted=len(data),
                last_reader_closed_before_checkpoint=before, sidecar_sizes_at_commit_B=[x["logical_sizes_B"]["wal"] for x in sizes[:4]],
                snapshot=sha(data), receipt=sha(path.read_bytes()), events=len(result["events"]))


if __name__ == "__main__":
    path, clone = map(Path,sys.argv[1:]) if sys.argv[1:] else (P/"detach419.json",P/"detached419.db.gz")
    print(json.dumps(main(path,clone), sort_keys=True, indent=2))
