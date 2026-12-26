"""Rebuild both sides from the raw archive after completion, with no cross-host private logs."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from struct import pack
import sys

from deferred_check import HERE,replay,tag,wire
from scale_audit import check,choose,source
from settle_payer_check import entries

IMAGE = "618c0ffc39447b28c7289e543b091fe80297ae6f6a9ff0b6152ef192f63ded0d"


def digest(data):
    return sha256(data).hexdigest()


def layout(z,mode):
    periods,_ = source(z,"washington")
    if mode=="value":
        xs = sorted(t[1] for group in periods[0] for t in group)
        cuts = [xs[len(xs)*j//8-1] for j in range(1,8)]
        def regroup(period):
            groups = [[] for i in range(8)]
            for t in sorted(t for row in period for t in row):
                groups[sum(t[1]>k for k in cuts)].append(t)
            return groups
        periods = list(map(regroup,periods))
    else:
        check(mode=="clock")
    return [choose(a,3)+choose(b,5)+[c[0]] for a,b,c in zip(*periods,strict=True)]


def messages(z,mode):
    report = replay(z,mode)
    check(wire(report)==(HERE/f"deferred_{mode}.json").read_bytes())
    rows = layout(z,mode)
    ids = [[tag(t) for t in group] for group in rows]
    check(digest(wire(ids))==report["assignment"])
    channel,fences = sha256(),sha256()
    tables = {p:[] for p in "ABC"}
    logs = []
    for slot,item in enumerate(report["slots"]):
        sequence = []
        actions = []
        votes = []
        for j,(flag,hit) in enumerate(item["events"]):
            role = (["train"]*6+["candidate","parent"]*5+["use"])[j]
            word = ["abstain","read"][flag]
            _,x,y = rows[slot][j//2]
            prefix = f"S {slot} {j//2} {ids[slot][j//2]} {role} "
            phase = "A" if j<6 else "C" if j==16 else "B"
            check(hit==int(flag==(abs(x-y)>20)))
            tables[phase].append((prefix,word,hit,x,y))
            sequence.append([word,hit,"","new"])
            if phase=="B":
                actions.append(prefix+word)
                votes.append(hit)
        logs.append(dict(steps=sequence,receipts=item["receipts"]))
        first = sequence[6][0]
        check([s[0] for s in sequence[6:16]]==[first,"abstain"]*5)
        evidence = digest(wire([mode,slot,actions,votes]))
        for msg in (["book",mode,slot,actions[0]],["paid",mode,slot,evidence,votes],
                    ["observed",mode,slot,evidence],["accepted",mode,slot,evidence]):
            channel.update(wire(msg))
        for p,status in [("P","booked"),("V","verified")]:
            frame = f"{p} {slot} {ids[slot][3]} {ids[slot][7]} {first} abstain"
            fences.update((frame+"\n").encode("ascii")+wire([frame,status]))
    return report,ids,tables,logs,channel.hexdigest(),fences.hexdigest()


def phase_audit(folder,mode,pin,table):
    local = []
    charges = []
    data = []
    responses = bytearray()
    physical = bytearray()
    for i,(prefix,word,hit,x,y) in enumerate(table):
        action = prefix+word
        read = int(word=="read")
        data.append([prefix,abs(x-y),x,digest(pack(">I",y))])
        responses.extend(pack(">I",y))
        local.append((i,action,hit,read,20 if read else abs(x-y)))
        if read:
            charges.append((i,action,y,20,1))
            physical.extend(pack(">II",i,y))
    expected = wire([mode,folder.name,data])
    check(digest(expected)==pin and (folder/"questions").read_bytes()==expected)
    check((folder/"current").read_bytes()==responses and (folder/"physical").read_bytes()==physical)
    with closing(sqlite3.connect((folder/"ledger").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
        check(db.execute("SELECT pin FROM identity").fetchall()==[(pin,)])
        check(db.execute("SELECT * FROM settlement ORDER BY position").fetchall()==local)
    check(entries(folder,pin)==charges)
    return [len(local),sum(r[2] for r in local),len(charges),sum(r[4] for r in local)]


def run(archive,root):
    raw = (root/"observed").read_bytes()
    obs = json.loads(raw)
    info = json.loads((root/"assignment").read_bytes())
    mode = obs["mode"]
    role = obs["role"]
    check(role in ("AC","B") and wire(obs)==raw and not (root/"failure").exists())
    check(info["mode"]==mode and set(info["pins"])==set(role))
    report,ids,tables,logs,channel,fences = messages(archive,mode)
    public = wire([mode,[r[3:8] for r in ids]])
    check(public==(root/"public").read_bytes() and obs["channel"]==channel)
    check(info["ids"]==[[v if (3<=i<8)==(role=="B") else None for i,v in enumerate(row)] for row in ids])
    check(all((root/p).exists()==(p in role) for p in "ABC"))
    result = dict(source=digest(raw),mode=mode,role=role,channel=channel,manifest=digest(public),
                  counts={p:phase_audit(root/p,mode,info["pins"][p],tables[p]) for p in role})
    if role=="AC":
        check(obs["binary"]==IMAGE and obs["logs"]==logs and obs["fences"]==fences)
        check(all(report[k]==obs[k] for k in ["assignment","transcript"]))
        fields = {"exchange_ns":16,"elapsed_ns":8,"roundtrip_ns":80}
        result.update(fences=fences,binary=IMAGE,transcript=report["transcript"],
                      receipts=[s["receipts"] for s in logs])
    else:
        fields = {"service_ns":16}
    for name,n in fields.items():
        check(len(obs[name])==n and all(type(t)==int and t>0 for t in obs[name]))
        result[name] = obs[name]
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
