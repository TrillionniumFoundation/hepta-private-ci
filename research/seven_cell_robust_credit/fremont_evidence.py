"""Check the completed role against its own raw source, account and terminal traffic."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

from deferred_check import HERE,wire
from fremont_reference import YEARS,amount,recorded,source
from scale_audit import check
from settle_observed_check import build_pin,canonical
from settle_split_check import digest,phase_audit

WORDS = ("abstain","read")


def prefix(ids,i,j):
    role = "train" if j<6 else "use" if j==16 else ("candidate" if j%2==0 else "parent")
    return f"S {i} {j//2} {ids[i][j//2]} {role} "


def record(tables,ids,i,j,t,flag):
    word = WORDS[flag]
    line = prefix(ids,i,j)
    hit = int(flag==(amount(t)>20))
    _,x,y = t
    key = "A" if j<6 else "C" if j==16 else "B"
    tables[key].append((line,word,hit,x,y))
    return [word,hit,"","new"]


def evaluator(root,ids,table):
    with closing(sqlite3.connect((root/"B"/"ledger").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("SELECT position, action FROM settlement ORDER BY position").fetchall()
    check(len(rows)==80)
    blocks = []
    tables = {"B":[]}
    for i,questions in enumerate(table["B"]):
        block = []
        for j in range(10):
            index = 10*i+j
            position,action = rows[index]
            flag = WORDS.index(action.split(" ")[-1])
            check(position==index and action==prefix(ids,i,j+6)+WORDS[flag])
            block.append(record(tables,ids,i,j+6,questions[j//2],flag))
        blocks.append(block)
    return blocks,tables


def frames(mode,ids,blocks,stamps):
    channel = sha256()
    cases = []
    check(len(stamps)==len(set(stamps))==len(blocks)==8 and all(map(canonical,stamps)))
    for i,(entries,stamp) in enumerate(zip(blocks,stamps,strict=True)):
        check(len(entries)==10)
        bits = [e[1] for e in entries]
        check(all(type(v)==int and v in (0,1) for v in bits))
        words = [e[0] for e in entries]
        check(all(v[2:]==["","new"] for v in entries))
        check(words==[words[0],"abstain"]*5)
        flags = "".join(str(WORDS.index(w)) for w in words)
        check(all((bits[j]==bits[j+1])==(flags[j]=="0") for j in range(0,10,2)))
        actions = [prefix(ids,i,6+j)+w for j,w in enumerate(words)]
        pin = digest(wire([mode,i,actions,stamp]))
        k = [mode,i,digest(wire([mode,i,actions,bits])),stamp]
        for message in (["outputs",mode,i,flags,stamp,pin],["scored",*k,bits],
                        ["replayed",*k],["verified",*k]):
            channel.update(wire(message))
        slope = sum(bits[::2])-sum(bits[1::2])
        cases.append([int(flags[0]),slope,int(slope>2)])
    return channel.hexdigest(),cases


def actor(ids,table,blocks,obs,cases):
    tape,control = sha256(),sha256()
    markers = set()
    tables = {"A":[],"C":[]}
    def add(h,line,response):
        h.update((line+"\n").encode("ascii"))
        h.update(wire(response))
    check(len(obs["logs"])==8 and len(obs["observations"])==80)
    for i,(log,panel,verdict) in enumerate(zip(obs["logs"],blocks,cases,strict=True)):
        add(tape,f"I {i}",ids[i])
        wanted,margin,adopted = verdict
        probes = []
        for j in range(6):
            probes.append(record(tables,ids,i,j,table["A"][i][j//2],1-j%2))
        check(wanted==int(sum(v[1] for v in probes[::2])>=2))
        observed = obs["observations"][10*i:10*i+10]
        check(digest(wire(observed))==obs["stamps"][i])
        for j,(q,step) in enumerate(zip(observed,panel,strict=True)):
            word,_,_,_ = step
            line,receipt = q.rsplit(" ",1)
            check(line=="O"+prefix(ids,i,j+6)[1:]+word and canonical(receipt) and receipt not in markers)
            markers.add(receipt)
            add(control,q,[q,"observed"])
        question = f"V {i} {ids[i][3]} {ids[i][7]} {WORDS[wanted]} abstain"
        add(control,question,[question,"verified"])
        last = record(tables,ids,i,16,table["C"][i][0],adopted)
        steps = probes+panel+[last]
        check(wire(log)==wire(dict(steps=steps,receipts=6+adopted)))
        for j,(word,hit,_,_) in enumerate(steps):
            q = prefix(ids,i,j)+word
            add(tape,q,[q,str(hit)])
        add(tape,f"R {i} {last[0]} {6+adopted} 54 {last[1]}",["recorded"])
    check(tape.hexdigest()==obs["transcript"] and control.hexdigest()==obs["fences"] and len(markers)==80)
    return tables

def provenance(role,mode,timed,*,build=None):
    names = ("fremont_live.py",)
    if timed:
        names += ("fremont_timing.py","settle_timing.py")
    if build is not None:
        check(timed and build in ("reference","selector"))
        names += ("selector_fremont.py","fremont_evidence.py","settle_observed_check.py")
        return wire([role,mode,build,build_pin(build),*(digest((HERE/f).read_bytes()) for f in names)])
    return wire([role,mode,*(digest((HERE/f).read_bytes()) for f in names)])


def verify(folder,year,root,role,*,timed=False,build=None):
    mode = f"fremont{year}"
    ids,table,_ = source(folder,year,role)
    raw = (root/"observed").read_bytes()
    obs = json.loads(raw)
    info = json.loads((root/"assignment").read_bytes())
    check(wire(obs)==raw and info["mode"]==obs["mode"]==mode and not (root/"failure").exists())
    check(info["ids"]==ids and obs["role"]==role and set(info["pins"])==set(role))
    check(all((root/k).exists()==(k in role) for k in "ABC"))
    check((root/"started").read_bytes()==provenance(role,mode,timed,build=build))
    public = (root/"public").read_bytes()
    check(digest(public)==recorded("fremont_b.json")["entries"][mode]["public"])
    check(mode==json.loads(public)[0])
    if role=="B":
        check(wire([mode,[r[3:8] for r in ids]])==public)
        blocks,tables = evaluator(root,ids,table)
        times = {"service_ns":16}
    else:
        ids = [q[:3]+p+q[8:] for q,p in zip(ids,json.loads(public)[1],strict=True)]
        check(recorded("fremont_join.json")[mode]==obs["assignment"]==digest(wire(ids)))
        check(obs["binary"]==build_pin(build))
        blocks = [log["steps"][6:16] for log in obs["logs"]]
        times = {"exchange_ns":16,"elapsed_ns":8,"roundtrip_ns":80}
    channel,cases = frames(mode,ids,blocks,obs["stamps"])
    check(channel==obs["channel"])
    summary = dict(mode=mode,role=role,source=digest(raw),channel=channel,cases=cases,stamps=obs["stamps"])
    if role=="AC":
        tables = actor(ids,table,blocks,obs,cases)
        summary.update(binary=obs["binary"],control=obs["fences"],protocol=obs["transcript"])
    summary["counts"] = {p:phase_audit(root/p,mode,info["pins"][p],tables[p]) for p in role}
    for field,n in times.items():
        check(len(obs[field])==n and all(type(t)==int and t>0 for t in obs[field]))
        summary[field] = obs[field]
    return summary


if __name__=="__main__":
    directory,trials,role,*which = sys.argv[1:]
    result = {}
    for y in (list(map(int,which)) or YEARS):
        result[y] = verify(Path(directory),y,Path(trials)/f"fremont{y}",role)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
