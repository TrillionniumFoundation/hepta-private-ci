"""Separate exact interval algorithm over the 65 by 65 weight lattice."""
from itertools import accumulate
import json
from pathlib import Path
from fractions import Fraction as F
import random
import struct
import sys

from artifact_set import sealed_load
from sense_fit import COHORT
from sense_native import public_score
from sense_prepare import HERE,check,digest,pin
from sense_source import LOCK

FINE="82ec1b3f2d4b4d1aafde0edaf0f050542008c85efa9a5f25104a91979a2f3a68"


class Fine:
    def __init__(self,folder,owner):
        raw=(folder/"manifest.json").read_bytes()
        check(pin(raw)==FINE and raw==(HERE/"fine_kernel.json").read_bytes(),"lock")
        record=json.loads(raw)
        item=record["artifacts"]["fine_cells"]
        check(item["source_sha256"]==digest(HERE/item["source"]),"fine source")
        self.ops=sealed_load(folder/"fine_cells.so",item,owner.fds,record["arguments_u64"])
        self.calls=0

    def score(self,states,phase,event,a,b):
        x=states[0]
        y=states[phase+1]
        z=states[event+8] or x
        raw=self.ops["fine_predict"](x,y,z,a,b)
        decision=self.ops["fine_control"](raw)
        exact=16*public_score(x,y,z,F(a,16),F(b,16))
        self.calls+=1
        check(raw-(1<<37)==exact*(x%128)*(y%128)*(z%128) and decision==int(exact>0),"fine receipt")
        return decision


def one(table,constant,increment,value):
    if increment>0:
        begin=min(65,max(0,(-constant)//increment+1))
        length=65-begin
        table[begin]+=value
        table[65]-=value
    elif increment<0:
        length=min(65,max(0,(constant-increment-1)//(-increment)))
        table[0]+=value
        table[length]-=value
    elif constant>0:
        table[0]+=value
        table[65]-=value
        length=65
    else:
        length=0
    return length


def compare():
    gen=random.Random(3412)
    tests=[(m,n) for m in range(-200,201) for n in range(-5,6)]
    tests+=[(gen.randrange(-(1<<35),1<<35),gen.randrange(-(1<<33),1<<33)) for _ in range(500)]
    for m,n in tests:
        row=[0]*66
        weight=gen.choice((-1088,-1,1,960))
        length=one(row,m,n,weight)
        expected=[weight*int(m+n*b>0) for b in range(65)]
        check(list(accumulate(row))==expected+[0] and weight*length==sum(expected),"boundary")
    return len(tests)


def execute(file):
    check(digest(HERE/"sense_lock.json")==LOCK,"primary")
    ref=json.loads((HERE/"sense_lock.json").read_bytes())
    data=file.read_bytes()
    check(pin(data)==ref["reduced"],"input")
    control=json.loads((HERE/"sense_surface.json").read_bytes())["result"]["groups"]
    records=list(struct.iter_unpack("<"+"IB"*11+"H"*21,data))
    result=[]
    combined=[0]*(65*65)
    current=65*32+32
    for j,(low,high) in enumerate(zip(COHORT,COHORT[1:])):
        arr=[[0]*66 for _ in range(65)]
        norders=0
        for record in records[low:high]:
            s=record[:22:2]
            n=record[1:22:2]
            gross=sum(s[:7])
            for t,code in enumerate(record[22:],65):
                context,amount=divmod(code,2049)
                y=amount-1088
                c=7+context
                den=n[c] or 42
                csum=s[c] if n[c] else gross
                # A has 42 samples, six per phase. Multiply by 42*den.
                start=64*(gross-42*1088)*den
                slope=(7*s[t%7]-gross)*den
                event=42*csum-gross*den
                for row in arr:
                    norders+=one(row,start,event,y)
                    start+=slope
        grid=[v for row in arr for v in list(accumulate(row))[:-1]]
        h=pin(struct.pack("<4225q",*grid))
        check(h==control[j]["digest"],"direct dense response")
        check([grid[a*65+b] for a in range(0,65,16) for b in range(0,65,16)]==
              ref["growth"][j]["totals"][:25],"primary")
        combined=[v+w for v,w in zip(grid,combined,strict=True)]
        nxt=current if combined[current]==max(combined) else combined.index(max(combined))
        result.append(dict(current=divmod(current,65),next=divmod(nxt,65),orders=norders,group=h,
                           cumulative=pin(struct.pack("<4225q",*combined)),total=combined[nxt]))
        current=nxt
    return dict(choices=result,updates=4227*21*65,source=digest(Path(__file__)),
                rules=digest(HERE/"SENSE_DETAIL.md"),examples=compare())


if __name__=="__main__":
    print(json.dumps(execute(Path(sys.argv[1])),sort_keys=True,indent=2))
