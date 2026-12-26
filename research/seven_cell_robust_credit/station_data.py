"""First station only. Build disjoint chronological records from the public prefix and delayed reward."""
from collections import Counter
import csv
from datetime import datetime,timedelta
from decimal import Decimal
from hashlib import sha1
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,pin,put
from stack_live import Stack
from year_data import History,LOCK,STACK,price,q

PLAN = "3c7515878ae8ba58e8c82de5b1134ad12f044792e543633d863203f9cef28e43"
ORIGIN = "1d16c8f4f943005d613b5bc962e9eeb06058cf07"
OBJECTS = ("a52c4925778c07c1ef1a2cf6fd01594919717d9e","6e3760778598fdee5208213d3fce122637307eec")
COLS = ("HUFL","HULL","MUFL","MULL","LUFL","LULL","OT")
START = 168
CUT = 12000
ROW = struct.Struct("<HHhH35H")
POINT = struct.Struct("<7q")
DAYS = (24,48,72,168)


def public(repo,index):
    check(index in (0,1) and digest(HERE/"STATION_PLAN.md")==PLAN,"study")
    argv = ["git","-C",repo,"--no-lazy-fetch"]
    name = ORIGIN+":ETT-small/ETTh"+str(index+1)+".csv"
    oid = subprocess.check_output(argv+["rev-parse",name]).decode().strip()
    check(oid==OBJECTS[index],"member")
    buf = subprocess.check_output(argv+["cat-file","blob",oid])
    check(sha1(("blob "+str(len(buf))+"\0").encode()+buf).hexdigest()==oid,"object")
    records = csv.reader(buf.decode("utf-8-sig").splitlines())
    check(tuple(next(records))==("date",)+COLS,"header")
    rows = []
    for j,line in enumerate(records):
        check(len(line)==8,"width")
        date = datetime.fromisoformat(line[0])
        if not j:
            start = date
        check(date==start+timedelta(hours=j),"clock")
        row = tuple(round(Decimal(x)*1000000) for x in line[1:])
        check(max(map(abs,row))<=1<<50,"units")
        rows.append(row)
    check(CUT+4<len(rows)<=30000,"length")
    return rows


def basis(warm):
    check(len(warm)==START,"first week")
    return max(1,sorted(abs(a-b) for a,b in zip(warm,warm[1:]))[83])


class Column:
    def __init__(self,warm,api,settle):
        self.x = list(warm)
        self.s = basis(warm)
        self.memory = History(self.s,api.f["temporal_q24"])
        self.settle = settle
        self.credits = [None]
        for j in range(1,len(warm)-1):
            self.finish(j)

    def finish(self,j):
        check(j==len(self.credits),"no missing gain")
        value = price(*self.x[j-1:j+2],self.s,self.settle)
        self.credits.append(value[2])
        if j>=4:
            self.memory.update(value,j)
        return value[2]

    def advance(self,value):
        check(type(value) is int and abs(value)<=1<<50,"new value")
        self.x.append(value)
        return self.finish(len(self.x)-2)

    def snapshot(self):
        t = len(self.x)
        check(len(self.credits)==t-1,"feedback")
        extra,delta = [],[]
        for k in DAYS:
            j = t-k
            if j<1:
                extra.append(1088)
                delta.append(128)
            else:
                extra.append(self.credits[j]+1088)
                d = self.x[j]-self.x[j-1]
                delta.append(128+(1 if d>=0 else -1)*q(d,self.s))
        return self.memory.snapshot(self.x)+extra+delta


def build(repo,stack,kernel,out):
    values = public(repo,0)
    out.mkdir(mode=0o700)
    n = len(values)
    stats = Counter()
    stats["rows"] = n
    api = Stack(stack)
    owned = []
    try:
        check(api.lock==STACK,"stack")
        fn = mapped(kernel,LOCK,"year",owned)["year_credit"]
        state = [Column(ys,api,fn) for ys in zip(*values[:START],strict=True)]
        with (out/"A").open("xb") as a,(out/"B").open("xb") as b:
            for t in range(START,n-1):
                for i,h in enumerate(state):
                    check(len(h.x)==t,"state")
                    if t!=CUT-1:
                        features = h.snapshot()
                        gain = price(values[t-1][i],values[t][i],values[t+1][i],h.s,fn)[2]
                        slot = "A" if t<CUT-1 else "B"
                        (a if slot=="A" else b).write(ROW.pack(i,t,gain,n,*features))
                        stats[slot]+=1
                    current = h.advance(values[t][i])
                    check(current==h.credits[t-1],"clock")
                    stats["visible"]+=1
        check(stats["A"]==7*(CUT-1-START) and stats["B"]==7*(n-1-CUT),"split")
        return dict(code=digest(Path(__file__)),stack=STACK,kernel=LOCK,plan=PLAN,object=OBJECTS[0],
                    counts=dict(stats),row=ROW.size,files={k:digest(out/k) for k in ("A","B")})
    finally:
        api.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
