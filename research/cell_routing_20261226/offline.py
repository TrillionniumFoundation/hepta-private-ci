"""Precompute conditional counts while peers are online. Replay from a restricted file set."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock
import zlib

import numpy as np

from construct_fit import digest
from fourth_frame import HEAD
from fourth_solve import choose
from prefix import DOMAINS, HERE, require
from reselect_eval import locked
from reselect_gate import packet, select, selector
from supplement import keys, material, merge, preserved, read_reply, read_start, request, size
from supplement_transfer import path, plan, ranks, run_workers

INPUTS = ("OFFLINE_PLAN.md","offline.py","supplement.py","supplement_transfer.py",
          "reselect_gate.py","reselect.hepta","reselect_eval.py","fourth_solve.py",
          "fourth_frame.py","compact.py","prefix.py","sources.json")


def stamp(d,t,new,versions):
    require(set(versions)==set(range(3))-{t},"members")
    raw = b"offline-v1"+d.encode("ascii")+bytes([t,*new])
    for k,h in sorted(versions.items()):
        require(len(h)==32,"digest length")
        raw += bytes([k])+h
    return sha256(raw).digest()


def encode_sum(d,t,new,versions,side,values):
    old,_,m = material(d)
    extra, = set(new)-set(old)
    j = new.index(extra)
    seq = np.fromiter((values[x] for x in keys(j,m)),count=size(m),dtype="<u2")
    require(0<side[()]<65536 and len(+values)==np.count_nonzero(seq) and
            seq[0]==side[extra,] and seq.max()<=seq[0], "counts")
    header = HEAD.pack(b"SUM1",stamp(d,t,new,versions),t,m,side[()],len(+values))
    return header+zlib.compress(seq.tobytes(),level=3)


def decode_sum(d,t,new,versions,side,raw):
    old,_,m = material(d)
    extra, = set(new)-set(old)
    j = new.index(extra)
    require(len(raw)>HEAD.size,"short")
    code,kind,target,width,n,count = HEAD.unpack_from(raw)
    require((code,kind,target,width,n)==(b"SUM1",stamp(d,t,new,versions),t,m,side[()]),"version")
    dec = zlib.decompressobj()
    length = size(m)*2
    body = dec.decompress(raw[HEAD.size:],length+1)
    require(len(body)==length and dec.eof and not dec.unused_data, "length")
    seq = np.frombuffer(body,dtype="<u2")
    require(np.count_nonzero(seq)==count and seq[0]==side[extra,] and seq.max()<=seq[0], "range")
    hist = Counter({k:int(v) for k,v in zip(keys(j,m),seq,strict=True) if v})
    for i in range(64):
        x = tuple(sorted({i,j}))
        require(hist[x]==sum(hist[x+(64+a,)] for a in range(m)), "conditional labels")
    return hist


def combine(tmp,d,fn):
    totals = {}
    for t,new,ask,peers,_,side in ranks(tmp,d,fn):
        copies = {}
        versions = {p:sha256((tmp/f"{p}.base").read_bytes()).digest() for p in peers}
        merged = requests = 0
        if ask:
            values = Counter()
            for p in ask:
                query = path(tmp,t,p,"ask").read_bytes()
                require(query==request(d,t,p,new),"order")
                raw = path(tmp,t,p,"reply").read_bytes()
                copies[p] = len(raw)
                requests += len(query)
                values.update(read_reply(d,t,p,query,raw,side[p]))
            active = sum((side[i] for i in peers),Counter())
            record = encode_sum(d,t,new,versions,active,values)
            require(decode_sum(d,t,new,versions,active,record)==values,"sum")
            with (tmp/f"{t}.sum").open("xb") as f:
                f.write(record)
            merged = len(record)
        totals[t] = dict(individual=copies,summary=merged,requests=requests)
    return totals


def rebuild(folder,d,t,fn,mode):
    old,_,m = material(d)
    peers = sorted(set(range(3))-{t})
    frames,side,versions = {},{},{}
    for i in peers:
        raw = (folder/f"{i}.base").read_bytes()
        versions[i] = sha256(raw).digest()
        frames[i],side[i] = read_start(d,i,raw)
    # Deliberately start from the two surviving inputs. No marginal for the deleted peer.
    fit = sum((side[i] for i in peers if i<2),Counter())
    new = select(fn,packet(fit,Counter()))
    initial = sum((preserved(h,old,new) for h in frames.values()),Counter())
    extra = set(new)-set(old)
    allowed = {f"{i}.base" for i in peers}
    if extra:
        require(len(extra)==1,"multiple changes")
        if mode=="summary":
            name = f"{t}.sum"
            allowed.add(name)
            active = sum(side.values(),Counter())
            decoded = decode_sum(d,t,new,versions,active,(folder/name).read_bytes())
            initial.update(decoded)
        elif mode=="individual":
            available = {}
            for p in peers:
                q = path(folder,t,p,"reply")
                allowed.add(q.name)
                if q.is_file():
                    ask = request(d,t,p,new)
                    available[p] = read_reply(d,t,p,ask,q.read_bytes(),side[p])
            initial = merge(initial,peers,available)
        else:
            raise ValueError("absent")
    require(set(f.name for f in folder.iterdir())==allowed,"unexpected input")
    _,params = choose(initial,m)
    return dict(rows=initial[()],mapped=sha256(bytes(new)).hexdigest(),new=digest(params),
                files=len(allowed),kept=sum((folder/x).stat().st_size for x in allowed))


def snapshot(tmp,base,d,t,mode,peers):
    folder = base/d/str(t)/mode
    folder.mkdir(parents=True)
    for i in range(3):
        if i!=t:
            shutil.copyfile(tmp/f"{i}.base",folder/f"{i}.base")
    if mode=="summary" and (tmp/f"{t}.sum").is_file():
        shutil.copyfile(tmp/f"{t}.sum",folder/f"{t}.sum")
    for i in peers:
        shutil.copyfile(path(tmp,t,i,"reply"),path(folder,t,i,"reply"))
    return folder


def verify_event(folder,d,t,fn):
    answer = rebuild(folder/"summary",d,t,fn,"summary")
    controls = []
    if answer["files"]==3:
        alternative = rebuild(folder/"individual",d,t,fn,"individual")
        for k in ("rows","mapped","new"):
            require(alternative[k]==answer[k],"individual")
        slots = folder/"individual"
        for i in range(3):
            mask = [(t+j)%3 for j in (1,2) if (i>>(j-1))&1]
            with TemporaryDirectory() as tmp:
                target = Path(tmp)
                for f in slots.glob("*.base"):
                    shutil.copyfile(f,target/f.name)
                for peer in mask:
                    shutil.copyfile(path(slots,t,peer,"reply"),path(target,t,peer,"reply"))
                try:
                    rebuild(target,d,t,fn,"individual")
                except ValueError as e:
                    require(str(e)=="missing reply", "missing control")
                else:
                    raise ValueError("missing counts accepted")
                controls.append(dict(kept=mask,refused=True))
        answer["individual_bytes"] = alternative["kept"]
    answer["controls"] = controls
    return answer


def main(root,*paths):
    data = dict(inputs={name:sha256((HERE/name).read_bytes()).hexdigest() for name in INPUTS})
    for d in DOMAINS:
        with TemporaryDirectory() as destination:
            dest = Path(destination)
            with TemporaryDirectory() as source:
                tmp = Path(source)
                base,startup = run_workers([["base",root,d,i,tmp/f"{i}.base"] for i in range(3)])
                with selector(*paths,{}) as (fn,_):
                    jobs = plan(tmp,d,fn)
                    _,elapsed = run_workers([["patch",root,d,i,path(tmp,t,i,"reply"),
                                              t,path(tmp,t,i,"ask")] for t,i in jobs])
                    start = clock()
                    records = combine(tmp,d,fn)
                    stored = clock()-start
                initial = [(tmp/f"{i}.base").stat().st_size for i in range(3)]
                require(initial==[v["frame"]+v["side"] for v in base],"size")
                for t in range(3):
                    snapshot(tmp,dest,d,t,"summary",[])
                    if records[t]["individual"]:
                        snapshot(tmp,dest,d,t,"individual",records[t]["individual"])
            require(not tmp.exists(),"staging expired")
            start = clock()
            cmd = [sys.executable,"-B",str(HERE/"offline.py"),"offline",destination,d,*map(str,paths)]
            receipt = json.loads(subprocess.check_output(cmd))
            replay = clock()-start
        expected = locked()[d]["remove"]
        for t in range(3):
            actual = receipt[str(t)]
            for k in ("rows","mapped","new"):
                require(actual[k]==expected[str(t)][k],"reconstruction")
            fixed = sum(initial)-initial[t]
            require(actual["kept"]==fixed+records[t]["summary"], "summary bytes")
            if records[t]["individual"]:
                require(actual["individual_bytes"]==fixed+sum(records[t]["individual"].values()),
                        "individual bytes")
        data[d] = dict(initial=initial,archive=records,receipt=receipt,
                       ns=dict(base=startup,conditional=elapsed,combine=stored,offline=replay))
    print(json.dumps(data,sort_keys=True,indent=2))


if __name__=="__main__":
    if sys.argv[1]=="offline":
        base,d = Path(sys.argv[2]),sys.argv[3]
        with selector(*(Path(v).resolve() for v in sys.argv[4:]),{}) as (f,_):
            print(json.dumps({t:verify_event(base/d/str(t),d,t,f) for t in range(3)}))
    else:
        main(*(Path(v).resolve() for v in sys.argv[1:]))
