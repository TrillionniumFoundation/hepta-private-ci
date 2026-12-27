"""One device holds the local design, projects a dual column and runs native decisions."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from four_worker import VIEWS,validate
from native_life import child,need,packet,Q,Z
from ridge_gram import digest,send as triangle
from ridge_solve import SCALE,WINDOWS,labels

CATALOGS = ("0a8d4a410d69bb57dd7b80c4de55084be07e47a2a5a742e2e132e408e655928c",
            "5fbf6355c057609ca86be943c0264f77606d6f2765c7d65e4e4a86bff3cfc099")
LENGTHS = (78,512,512,512,512,512)


def payload(p,mode,tool,message):
    validate(p)
    j = p["view"]
    a = message["updates"][mode]
    rows = labels(p["train"],mode)
    need(tool in VIEWS and len(a)==len(rows) and all(len(r)==4 and
         all(type(v) is int and abs(v)<=2*SCALE for v in r) for r in a),"dual column")
    data = dict(view=j,words=[p["words"][i] for i,y in rows],alpha=[r[tool] for r in a])
    need(len(packet(data))<=4096,"budget")
    return data


def projection(data):
    x,y = data["words"],data["alpha"]
    w = [0]
    for j in range(1,64):
        w.append(sum(t for word,t in zip(x,y,strict=True) if word>>j&1))
    w.append(sum(y)-SCALE//2 if data["view"]==0 else 0)
    w = [round(Fraction(t,1<<22)) for t in w]
    need(sum(abs(v) for v in w)<=Q,"local norm")
    return w


def window(exe,folder,session,query,previous,counts):
    n = len(query)
    w = session["w"]
    need(1<=n<=512 and session["n"]==n,"window")
    with child(exe,folder,"cut",session) as (write,read):
        write(query[0])
        tag,calls,reads,current = read()
        need((tag,calls,reads)==("pending",1,0) and
             (previous is None or previous==current),"initial head")
    records = []
    scores = []
    with child(exe,folder,"resume",session) as (write,read):
        for x in query:
            write(x)
            entry = read()
            y,s,_,_ = entry
            value = w[-1]+sum(c for j,c in enumerate(w[:-1]) if x>>j&1)
            need(value==s and abs(value)<=Q and int(value>0)==y,"native projection")
            scores.append(s)
            records.append(entry)
        need(read()==["resumed",n-1,1,n],"recovery")
    with child(exe,folder,"inspect",session) as (write,read):
        for row in records:
            write(row)
        need(read()==["ready",n,current],"readback")
        write(counts)
        g,head,proposed,stamp = read()
        need(stamp==sha256(packet(counts)).hexdigest() and proposed==projection(counts),"projection")
        changed = proposed!=w
        need(g==session["generation"]+int(changed) and (head!=current)==changed,"transition")
    size = sum((folder/k).stat().st_size for k in ("control","witness","journal"))
    return scores,proposed,[g,head,stamp,digest(records),n,size,int(changed)]


def cell(binary,folder,p,mode,tool,message,panels):
    data = payload(p,mode,tool,message)
    name = f"ridge-{mode}-{p['view']}-{'ABCD'[tool]}"
    scores,stamps = [],[]
    w,g,head,prior = Z,1,None,"0"*64
    for i,x in enumerate([[p["words"][0]],*panels],1):
        session = dict(domain=name,round=i,generation=g,prior=prior,w=w,n=len(x))
        with TemporaryDirectory(dir=folder) as tmp:
            t,w,receipt = window(binary,Path(tmp),session,x,head,data)
        g,head,prior = receipt[:3]
        if i==1:
            need(t==[0],"zero head")
        else:
            need(receipt[:3]==stamps[0][:3] and not receipt[-1],"read only")
            scores.extend(t)
        stamps.append(receipt)
    packed = pack(f"<{len(scores)}i",*scores)
    return dict(tool=tool,receipts=stamps,scores=b64encode(packed).decode(),
                logical_bytes=len(packet(data)),weights=digest(w))


def check(p,message,previous,fresh):
    validate(p)
    j = p["view"]
    modes = WINDOWS[int("free" in p["train"])]
    h = message["header"]
    need(set(h)=={"profile","grams","labels"} and h["profile"]=="public-dual-ridge-q40-v1" and
         len(h["grams"])==4 and h["grams"][j]==digest(triangle(p)) and
         h["labels"]==digest(p["train"]) and set(message)=={"header","updates"} and
         set(message["updates"])==set(modes),"sealed training")
    for q,c,n in zip((previous,fresh),CATALOGS,(512,2048),strict=True):
        validate(q["base"])
        need(set(q)=={"view","base","catalog","queries"} and q["catalog"]==c and
             q["view"]==q["base"]["view"]==j and q["base"]["words"]==p["words"] and
             len(q["queries"])==n and all(type(v) is int and 0<v<2**(1+len(range(j,245,4)))
                                         and v%2==1 for v in q["queries"]),"query view")
    panels = [p["words"][64:],previous["queries"]]+[fresh["queries"][i:i+512] for i in range(0,2048,512)]
    need(tuple(map(len,panels))==LENGTHS,"allocation")
    return modes,panels


def read(path):
    return json.loads(path.read_bytes())


def run(exe,folder,p,message,previous,fresh):
    modes,panels = check(p,message,previous,fresh)
    result = dict(view=p["view"],training=digest(p),request=digest(message),queries=digest(panels),
                  executable=sha256(exe.read_bytes()).hexdigest(),groups={})
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in modes:
            start = perf_counter_ns()
            jobs = [pool.submit(cell,exe,folder,p,mode,k,message,panels) for k in VIEWS]
            cells = [j.result() for j in jobs]
            result["groups"][mode] = dict(cells=cells,ns=perf_counter_ns()-start)
    return result


if __name__=="__main__":
    os.umask(0o077)
    exe,folder,source,broadcast,old,new,out = map(Path,sys.argv[1:])
    result = run(exe.resolve(strict=True),folder,read(source),read(broadcast),read(old),read(new))
    b = packet(result)+b"\n"
    with out.open("xb") as dst:
        dst.write(b)
    print(len(b),sha256(b).hexdigest())
