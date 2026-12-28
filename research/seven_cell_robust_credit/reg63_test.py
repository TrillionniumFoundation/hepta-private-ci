"""Load a pinned, exhaustive stop table and replay every HIA address and interval decision."""
import base64
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import zlib

from lineage_arithmetic import sealed_load
from lineage_source import check,wire,digest

HERE=Path(__file__).resolve().parent
BAD=2**64-1
TOTAL=107250
PIN="32b9b840c2857d7fd34f8b5f718a746087a9023d18ac3b11f99d9d218f16d39e"


def unpack(raw):
    check(len(raw)<=16384)
    info=json.loads(raw)
    check(info["bytes"]==TOTAL and info["sha256"]==PIN)
    stream=zlib.decompressobj()
    data=stream.decompress(base64.b64decode(info["data"],validate=True),TOTAL+1)
    check(len(data)==TOTAL and stream.eof and not stream.unused_data and not stream.unconsumed_tail)
    check(sha256(data).hexdigest()==PIN)
    return data


def load(folder):
    raw=(folder/"manifest.json").read_bytes()
    check(raw==(HERE/"reg63_native.json").read_bytes())
    check(sha256(raw).hexdigest()=="92c2673e7d24fe052b8d1f4a9c90245b29a07644dc2eef9316b9e1072ea92840")
    owned=[]
    fn={}
    for name,it in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/it["source"]).read_bytes()).hexdigest()==it["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),it,owned,{name:{"regaddr":4,"regact":5}[name]}))
    return owned,fn["regaddr"],fn["regact"]


class Policy:
    def __init__(self,folder,path):
        self.owned,self.address,self.act=load(folder)
        self.data=unpack(path.read_bytes())

    def proceed(self,depth,steady,alternating,group,price):
        args=depth,steady,alternating,group,price
        check(all(type(x) is int and 0<=x<BAD for x in args))
        i=self.address(depth,steady,group,price)
        check(i<TOTAL and i%2==0)
        value=self.act(depth,steady,alternating,self.data[i],self.data[i+1])
        check(value in (0,1))
        return value


def exercise(folder):
    root=HERE/"reg63_table.json"
    obj=Policy(folder,root)
    cases=json.loads((HERE/"reg62_robust.json").read_bytes())
    check(digest(cases)=="350dd3e7a00edc598f85b38c69d047c538fbced4cb7463ca3d5e88b26295733e")
    groups=[]
    entries=0
    tests=0
    monotone=0
    for g,item in enumerate(cases["cases"]):
        bits=[]
        count=0
        for n in range(65):
            for i in range(n+1):
                for price in range(5):
                    check(obj.address(n,i,g,price)==2*entries)
                    entries+=1
                for j in range(n-i+1):
                    row=[obj.proceed(n,i,j,g,h) for h in range(5)]
                    check(row==sorted(row))
                    monotone+=1
                    count+=sum(row)
                    tests+=len(row)
                    bits.append([n,i,j,row])
        check(digest(bits)==item["hia"]==item["direct"])
        groups.append(dict(p16=item["p16"],digest=digest(bits),continue_count=count))
    check(2*entries==TOTAL and tests==1197625)
    invalid=[0,0,0,0]
    for n,i,g,p in product([0,1,63,64,65,BAD],[0,1,2,64,65,BAD],[0,4,5,BAD],[0,4,5,BAD]):
        if n>64 or i>n or max(g,p)>4:
            check(obj.address(n,i,g,p)==BAD)
            invalid[0]+=1
    for n,i,j,l,h in product([0,1,62,63,64,65,BAD],repeat=5):
        valid=(n<=64 and i+j<=n and ((l==h==65) or (n<64 and l<=h<=n-i)))
        y=obj.act(n,i,j,l,h)
        if valid:
            check(y==int(l<=j<=h))
        else:
            check(y==BAD)
            invalid[1]+=1
    for bad in (True,False,-1,None,BAD,2**64,2.5):
        for i in range(5):
            args=[0]*5
            args[i]=bad
            try:
                obj.proceed(*args)
            except ValueError:
                invalid[2]+=1
            else:
                raise ValueError("host validation")
    for data in (obj.data[:-1],obj.data+b"0",obj.data[::-1],obj.data[:1]+b"0"+obj.data[2:]):
        candidate=json.loads(root.read_bytes())
        candidate["data"]=base64.b64encode(zlib.compress(data)).decode("ascii")
        try:
            unpack(wire(candidate))
        except ValueError:
            invalid[3]+=1
        else:
            raise ValueError("table validation")
    return dict(groups=groups,entries=entries,tests=tests,price_order=monotone,rejected=invalid)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(exercise(Path(sys.argv[1]))))
