"""Construct fixed arithmetic inputs without loading either implementation."""
import hashlib
import json
import math
from pathlib import Path
MIN=0x3F80000000000000
MAX=0x3FEFC00000000000
ONE=0x3FF0000000000000
D=1<<59
POLICIES=(2,3,1001,2000,(1<<32)-1)
def wire(p,c,d,magic=b"RETAIN01",version=1):
    return magic+b"".join(x.to_bytes(8,"little") for x in (version,p,c,d))
def main():
    rows=[]
    def add(group,src,numeric,out=96,work=0):
        k=len(rows)
        rows.append({"ordinal":k,"group":group,"numeric":numeric,"source_hex":src.hex(),
          "output_before_hex":bytes((165+k+7*j)&255 for j in range(out)).hex(),
          "workspace_before_hex":bytes((90+k+j)&255 for j in range(work)).hex()})
    anchors={MIN,MIN+1,MIN+2,MAX-2,MAX-1,MAX}
    for e in range(1016,1023):
        for f in (0,1,2,(1<<52)-2,(1<<52)-1):
            w=(e<<52)+f
            if MIN<=w<=MAX:anchors.add(w)
    for center in (0x3FD0000000000000,0x3FE0000000000000,0x3FE8000000000000):
        anchors.update(center+x for x in (-2,-1,0,1,2))
    sizes={}
    for d in POLICIES:
        parents=set(anchors)
        for e in range(1016,1023):
            unit=1<<(e-1016)
            low=(1<<52)*unit
            high=min(((1<<53)-1)*unit,127*(1<<52))
            stride=math.lcm(d,unit)
            middle=(low+high)//2
            for aligned in ((middle//stride)*stride,D-((D-middle)//stride)*stride):
                for offset in (-unit,0,unit):
                    p=aligned+offset
                    if low<=p<=high and p%unit==0:
                        word=(e<<52)+(p//unit-(1<<52))
                        if MIN<=word<=MAX:parents.add(word)
        sizes[str(d)]=len(parents)
        for p in sorted(parents):
            for c in sorted({0,1,MIN-1,MIN,p-1,p,p+1,MAX,MAX+1,ONE}):
                add("boundary_and_division",wire(p,c,d),True)
    state=0x4845505441525332
    for i in range(1024):
        state=(6364136223846793005*state+1442695040888963407)&((1<<64)-1)
        p=MIN+state%(MAX-MIN+1)
        state=(6364136223846793005*state+1442695040888963407)&((1<<64)-1)
        add("fixed_word_stress",wire(p,state%(ONE+1),POLICIES[i%5]),True)
    for p in (0,1,MIN-1,MAX+1,ONE,1<<63,0x7FF8000000000000,(1<<64)-1):
        add("bad_parent",wire(p,0,2000),False)
    for c in (ONE+1,1<<63,0x7FF8000000000000,0x7FF0000000000000,(1<<64)-1):
        add("bad_candidate",wire(MIN,c,2000),False)
    for d in (0,1,1<<32,(1<<64)-1):
        add("bad_policy",wire(MIN,MIN,d),False)
    for magic,version in ((b"XETAIN01",1),(b"RETAIN01",0),(b"RETAIN01",2)):
        add("bad_header",wire(MIN,MIN,2000,magic,version),False)
    ordinary=wire(MIN,MIN,2000)
    for n in (0,39,41):add("bad_length",(ordinary+b"x")[:n],False)
    for n in (0,95,97):add("bad_length",ordinary,False,out=n)
    add("bad_length",ordinary,False,work=1)
    assert len(rows)<10000
    obj={"schema":"hepta.retention-narrow.inputs.r0","cases":rows,
         "denominators":list(POLICIES),"boundary_parents_by_policy":sizes,
         "fixed_word_cases":1024,"new_task_samples":0}
    raw=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()
    with (Path(__file__).resolve().parent/"INPUT_CASES_R0.json").open("xb") as f:f.write(raw)
    print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
      "cases":len(rows),"numeric":sum(r["numeric"] for r in rows),
      "refusals":sum(not r["numeric"] for r in rows),"implementation_calls":0},sort_keys=True))
if __name__=="__main__":main()
