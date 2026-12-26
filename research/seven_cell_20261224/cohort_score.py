"""Rebuild counts excluding each station directly, then serve the ten frozen policies."""
from collections import defaultdict
from contextlib import ExitStack
import csv
from fractions import Fraction
import gzip
import io
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from cohort_fit import ARMS,TARGETS
from crossing_score import keys,reconstruct,STREAM
from lag_data import TRAIN,SIZE,month,unwrap
from lag_native import NA,P
from room_data import check,digest,encode
from site_data import HERE,read

PIN="9f4b25dd93478d80547cebc3b0d7018ebf930d4217bd8b4eb00913d2b0a7edb7"


def read_again(source):
    single=read(HERE/"lag_freeze.json")
    series={}
    for raw in unwrap(source.read_bytes()):
        rows=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        result={k:[] for k in TARGETS}
        for j,r in enumerate(rows):
            if j==0:
                name=r["station"]
                check(name not in series and single["records"][name]["signature"]==digest(raw),"raw identity")
            check(r["station"]==name and int(r["No"])==j+1,"row order")
            for key,t in TARGETS.items():
                field=r[key].strip()
                v=NA if field in ("","NA","NaN") else (Fraction(field)*75000)//t
                check(0<=v<=NA,"range")
                result[key].append(v)
        check(all(len(v)==SIZE for v in result.values()),"chronology")
        series[name]=result
    check(set(single["records"])==set(series),"all sites")
    return series


def words(tables,width):
    return b"".join(struct.pack("<"+width*2,n,s) for f in (2,3,5) for n,s in tables[f])


def add(tables,donors):
    return [[[sum(tables[d][j][u][h] for d in donors) for h in (0,1)]
              for u in range(len(group))] for j,group in enumerate(tables[donors[0]])]


def kt(count):
    n,s=count
    return (P*(2*s+1)+n+1)//(2*n+2)


def direct(local,others,all_sites,one,previous,now,hour):
    _,parent,cross,delta,_,res=keys(previous,now,hour,1)
    def pure(t,j=2,g=cross):
        z=t[j][g]
        return kt(z if z[0] else t[1][parent])
    local_parent=kt(local[1][parent])
    source=pure(others)
    def shrink(p):
        n,s=local[2][cross]
        return (P*s+32*p+(n+32)//2)//(n+32)
    persistence=P//2 if now==NA else int(now>=75000)*P
    return (source,pure(others,3,delta),pure(others,5,res),kt(others[1][parent]),
            shrink(local_parent),local_parent,pure(all_sites),shrink(source),pure(one),persistence)


def verify(source,root):
    meta=read(HERE/"cohort_freeze.json")
    check(encode(meta)==(root/"cohort_freeze.json").read_bytes() and digest(encode(meta))==PIN
          and digest(source.read_bytes())==meta["source"] and meta["thresholds"]==TARGETS and
          meta["arms"]==list(ARMS),"frozen inputs")
    data=read_again(source)
    names=sorted(data)
    verified={}
    for key in TARGETS:
        reference=meta["records"][key]
        folder=root/key
        tables={name:reconstruct(data[name][key],1) for name in names}
        total=add(tables,names)
        raw=words(total,"I")
        check(raw==(folder/"aggregate.bin").read_bytes() and
              digest(raw)==reference["aggregate"],"aggregate layout")
        for j,name in enumerate(names):
            curr=tables[name]
            info=reference["records"][name]
            packet=words(curr,"H")
            check(packet==(folder/(name+".words")).read_bytes() and
                  digest(packet)==info["training_counts"] and
                  sum(a for a,b in curr[1])==info["n"],"local packet")
            others=add(tables,[k for k in names if k!=name])
            one=tables[names[(j+1)%len(names)]]
            v=data[name][key]
            values=(folder/(name+".bin")).read_bytes()
            check(digest(values)==info["forecast"] and len(values)==40*(SIZE-TRAIN-1),"forecast")
            for i,row in enumerate(struct.iter_unpack("<10I",values),TRAIN):
                check(row==direct(curr,others,total,one,v[i-1],v[i],i),"all predictions")
            verified[key,name]=(v,values)
    check(len(verified)==48,"complete before serving")
    return verified


def empty():
    return [0,0,0]+[[0]*len(ARMS) for _ in range(4)]


def serve(v,values):
    block=defaultdict(empty)
    with TemporaryDirectory() as tmp,ExitStack() as stack:
        handles=[]
        for side in (0,1):
            path=Path(tmp)/str(side)
            with path.open("xb") as out:
                for j,y in enumerate(v[TRAIN+1:]):
                    hit=y!=NA and int(y>=75000)==side
                    out.write(STREAM.pack(j,side,int(hit)))
            handles.append(stack.enter_context(path.open("rb")).fileno())
        for t,ps in enumerate(struct.iter_unpack("<10I",values)):
            x=v[t+TRAIN+1]
            y=None if x==NA else int(x>=75000)
            r=block[month(TRAIN+t)]
            r[0]+=1
            r[1]+=int(y is not None)
            r[2]+=y or 0
            chosen=int(ps[0]*2>=P)
            for j,p in enumerate(ps):
                first=int(2*p>=P)
                found=None
                for side in (first,1-first):
                    a,b,hit=STREAM.unpack(os.pread(handles[side],16,t*16))
                    check(a==t and b==side and hit in (0,1),"returned record")
                    r[4][j]+=1
                    if hit:
                        found=side
                        break
                check(found==y,"truth or explicit absence")
                if y is not None:
                    r[3][j]+=(p-P*y)**2
                    r[5][j]+=int(chosen==y and first!=y)
                    r[6][j]+=int(chosen!=y and first==y)
    return dict(block)


def run(source,root,dest):
    checked=verify(source,root)
    dest.mkdir()
    for key in TARGETS:
        scores={name:serve(*args) for (k,name),args in checked.items() if k==key}
        raw=encode(dict(freeze=PIN,arms=ARMS,task=key,sites=scores))
        buf=gzip.compress(raw,mtime=0)
        with (dest/("cohort_"+key+".json.gz")).open("xb") as f:
            f.write(buf)
        print(key,len(buf),digest(raw),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
