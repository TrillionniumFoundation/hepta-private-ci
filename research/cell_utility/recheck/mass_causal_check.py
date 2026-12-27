"""Recompute past-round teachers and the four feedback/calibration arms without an SDK."""
from hashlib import sha256
from base64 import b64decode
import json
from pathlib import Path
import sys
import zlib
import numpy as np
from .mass_inputs import (N,T,need,code,digest,read_array,checked,panel,PIN,teacher)
from .mass_menu import PINS
from .mass_live_check import solve
from .mass_score import decision
from .mass_cross import archive
from .mass_direct import best

HERE = Path(__file__).parent


def choose(v,prev):
    if len(prev)<2:
        return int(np.argmax(v))
    return max(range(len(v)),key=lambda j:len(prev)*int(v[j])-sum(int(p[j]) for p in prev))


def verify_policy(root,key,rec,o,schedule):
    meta = checked(root,key)
    domain = read_array(root,key,"domain",meta,(T,18))[:N]
    need(sha256(domain.tobytes()).hexdigest()==rec["first"],"first table")
    detail = read_array(root,key,"action",meta,(T,2,9))[:N]
    past = []
    route = np.zeros(N,dtype=int)
    for rows in schedule:
        for i in rows:
            route[i] = choose(domain[i],past)
        past.extend(domain[rows])
    options = [np.flatnonzero(o==j) for j in range(18)]
    archived = teacher(root,key,o)[:N]
    length = 4*sum(len(options[j]) for j in route)
    dec = zlib.decompressobj()
    raw = dec.decompress(b64decode(rec["details"],validate=True),length+1)
    need(len(raw)==length and dec.eof and not dec.unused_data,"menu bytes")
    seen = [[] for _ in options]
    menus = []
    off = unique = missing = 0
    for i,j in enumerate(route):
        n = len(options[j])
        unique += int(n==1)
        v = np.frombuffer(raw,dtype="<i4",count=n,offset=off)
        off += 4*n
        need(v[0]==0 and abs(v.astype("i8")).max()<=32000*(1<<16),"menu")
        shared = [k for k in (0,1) if o[archived[i,k]]==j]
        for k in shared:
            need(np.array_equal(v,detail[i,k,:n]),"archived repeat")
        missing += int(not shared)
        menus.append(v)
    result = np.zeros(N,dtype=int)
    for rows in schedule:
        for i in rows:
            j = route[i]
            result[i] = options[j][choose(menus[i],seen[j])]
        for i in rows:
            seen[route[i]].append(menus[i])
    need([N]+list(map(len,seen))==rec["arrivals"],"history")
    need([N,N-unique,unique]==rec["forwards"] and missing==rec["absent_from_both"],"inference")
    need(int(np.count_nonzero(route!=o[archived[:,1]]))==rec["rerouted"],"switches")
    return result,archived[:,1]


def process(x,p,queries,y,o,lang,schedule,doc,choices,step,live):
    h0,w0 = np.zeros((64,18)),2*p
    domain = o[y]
    a,b = np.zeros((2,N),dtype=int)
    runs,out = [],{}
    def refit():
        return solve(x,domain,a,h0,4),solve(x,y,b,w0,64)
    def record(name):
        h,w = refit()
        picks = []
        for z in queries:
            s = z@w
            domain_mask = best(z@h)[:,None]==o[None,:]
            picks.append((best(s),best(np.where(domain_mask,s,-1e12))))
        out[name] = picks
        return [int(np.count_nonzero(v)) for v in (a,b)]
    record("base")
    for j,rec in enumerate(doc["results"]):
        who = 1<<j
        n = count = 0
        hits = np.zeros((4,2),dtype=int)
        log = []
        need(rec["source"]==who and rec["peak"]==4 and len(rec["order"])==N,"source")
        for t,rows in enumerate(schedule):
            h,w = refit()
            s = x[rows]@w
            permitted = best(x[rows]@h)[:,None]==o[None,:]
            guesses = np.stack([best(s),best(np.where(permitted,s,-1e12))],1)
            order = rec["order"][4*t:4*t+4]
            need(all(type(i) is int for i in order) and sorted(order)==sorted(rows),"barrier")
            for i in order:
                k = lang[i]
                pred = guesses[k]
                hits[k] += pred==y[i]
                u = int(choices[j][i])
                ok = int(u==y[i])
                n += ok
                new = int(ok and b[i]==0)
                if ok or step and o[u]==domain[i]:
                    a[i] |= who
                if ok:
                    b[i] |= who
                count += new
                log.append([i,*pred.tolist(),int(o[u]),u,ok,new])
        if live:
            need([l[4] for l in log]==rec["observed"] and digest(log)==rec["events"],"transcript")
            need(hits.tolist()==rec["hits"] and n==rec["accepted"] and count==rec["new"],"counts")
            need(rec["elapsed_ns"]>0 and len(rec["errors"])==4
                 and all(0<=v<1e-8 for v in rec["errors"]),"solver")
        runs.append(dict(online=hits.sum(0).tolist(),active=record("sqm"[j]),accepted=n,new=count))
    if live:
        need([digest([v.tolist(),np.where(v,z,-1).tolist()]) for v,z in ((a,domain),(b,y))]
             ==doc["states"],"states")
    deleted = []
    for who,item in zip((2,1,4),doc["revoked"],strict=True):
        counts = []
        for arr in (a,b):
            counts.append([int(np.count_nonzero(arr&who)),int((arr==who).sum())])
            arr &= ~who
        if live:
            need(item[0]==who and item[1]==counts and len(item[2])==4 and
                 all(0<=v<1e-8 for v in item[2]) and item[3]>0,"revoked")
        deleted.append(record("remove"+str(who)))
    need(deleted[-1]==[0,0] and np.array_equal(refit()[1],w0),"reset")
    hashes = {k:[[decision(u),decision(v)] for u,v in items] for k,items in out.items()}
    need(hashes["remove4"]==hashes["base"],"prior")
    return dict(stamps=hashes,runs=runs,remaining=deleted),out


def check(root,doc):
    need(doc["panel"]==PIN["panel"] and doc["prior"]==PINS["v"] and len(doc["results"])==3,"source")
    x,p,_,q = archive(root)
    y,k,o = panel(root,False)
    y,k = y[:N],k[:N]
    schedule = np.stack([np.flatnonzero(k==j) for j in range(4)],axis=1)
    pairs = [verify_policy(root,key,rec,o,schedule) for key,rec in zip("sqm",doc["results"],strict=True)]
    reports,actions = {},{}
    for index,mode in enumerate(("past","archive")):
        for step in (False,True):
            name = mode+("-step" if step else "-one")
            reports[name],actions[name] = process(x[:N],p,q,y,o,k,schedule,doc,
                         [z[index] for z in pairs],step,name=="past-one")
    original = json.loads((HERE/"mass_live_check.json").read_bytes())
    a = reports["archive-step"]
    need([r["online"] for r in a["runs"]]==[r["predictions"] for r in original["runs"]],"archive")
    need([a["stamps"][s][2][0] for s in ("s","q","m","remove2","remove1","remove4")]
         ==[r["second"] for r in original["runs"]+original["withdrawal"]],"old stamps")
    return reports,actions


def make(root):
    raw = (HERE/"mass_causal.json").read_bytes()
    need(sha256(raw).hexdigest()=="dc272b7ef2c88125972176529d8c5e5350fb0ea31eb589321bdad20c417739b6","pin")
    return check(root,json.loads(raw))


if __name__=="__main__":
    print(code(make(sys.argv[1])[0]))
