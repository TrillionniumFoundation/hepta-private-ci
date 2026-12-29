"""Offline experiments on one static analytic table plus ordinary synthetic examples."""
from argparse import ArgumentParser
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from math import comb
from pathlib import Path
import json
import runpy
import struct

ROOT=Path(__file__).resolve().parent
codec=runpy.run_path(str(ROOT/"q48_table.py"))
encode,decode=codec["encode"],codec["decode"]
M=1<<48
INPUT="4c94173f191d7e971f1b73a29e30625563e37d5411c7adb1a9b949beec92c63a"


def check(ok, name):
    if not ok:
        raise ValueError(name)


def sha(b):
    return sha256(b).hexdigest()


def raw(q):
    return b"".join(t.to_bytes(6,"big") for t in q)


def load(path):
    b=path.read_bytes()
    check(sha(b)==INPUT,"static projection")
    d=json.loads(b)
    w=list(map(F.from_float,struct.unpack(">151d",bytes.fromhex(d["final_bits"]))))
    s=sum(w)
    shares=[x*M/s for x in w]
    q=list(map(int,shares))
    for j in sorted(range(151),key=lambda i:(q[i]-shares[i],i))[:M-sum(q)]:
        q[j]+=1
    check(len(q)==151 and min(q)>0 and sum(q)==M and sha(raw(q))==d["q48_u48be_sha256"],"shares")
    return tuple(q),d


def brute_rank():
    tables=0
    for mass in range(2,11):
        for n in range(2,mass+1):
            ranks=set()
            for gaps in combinations(range(1,mass),n-1):
                q=[b-a for a,b in zip((0,)+gaps,gaps+(mass,))]
                k=codec["rank"](q)
                check(codec["unrank"](k,n,mass)==q,"rank inverse")
                ranks.add(k)
                tables+=1
            check(ranks==set(range(comb(mass-1,n-1))),"complete interval")
    return tables


def positive_examples():
    counts=[]
    for n in (2,3,7,9,15,32,63,151,256):
        q=[M//n]*n
        q[n//2]+=M-sum(q)
        options=[q,[M-n+1]+[1]*(n-1),[1]*(n-1)+[M-n+1]]
        a=[j*M//(n*(n+1)//2) for j in range(1,n+1)]
        a[-1]+=M-sum(a)
        options.append(a)
        for row in options:
            pin=sha256(raw(row)).digest()
            sizes=[]
            for mode in codec["supported"](n):
                data=encode(row,mode)
                got=decode(data,pin)
                check(got==tuple(row) and raw(got)==raw(row),"ordinary roundtrip")
                sizes.append(len(data))
            check(len(encode(row))==min(sizes),"shortest candidate")
            counts.append(len(sizes))
    return dict(tables=len(counts),roundtrips=sum(counts))


def group_audit(data, offset, count):
    v=[]
    cuts=[]
    costs=[]
    while len(v)<count:
        n,bits=data[offset]+1,data[offset+1]
        length=(n*bits+7)//8
        binary="".join(format(c,"08b") for c in data[offset+2:offset+2+length])
        check("1" not in binary[:len(binary)-n*bits],"block padding")
        binary=binary[len(binary)-n*bits:]
        values=[int(binary[j*bits:j*bits+bits],2) for j in range(n)] if bits else [0]*n
        check(max(values).bit_length()==bits,"per-block bits")
        v.extend(values)
        cuts.append([n,bits])
        costs.append(2+length)
        offset+=2+length
    check(offset==len(data) and len(v)==count,"full consumption")
    # Suffix potentials are a lower bound by telescoping over any path.
    potential=[0]*(count+1)
    for i in reversed(range(count)):
        options=[]
        high=0
        for j in range(i+1,count+1):
            high=max(high,v[j-1])
            cost=2+((j-i)*high.bit_length()+7)//8
            options.append(cost+potential[j])
        potential[i]=min(options)
        check(all(potential[i]<=c for c in options),"edge lower bound")
    check(potential[0]==sum(costs),"path equals bound")
    return v,dict(blocks=cuts,attained_group_bytes=potential[0],
                  potential_inequalities=count*(count+1)//2,
                  residual_bits=sum(n*b for n,b in cuts),
                  padding_bits=8*sum(c-2 for c in costs)-sum(n*b for n,b in cuts))


def cross_check(data, codes, q):
    # Independent inverse: signed residuals, rational nearest/even, reversed polynomial.
    u=int.from_bytes(data[6:12],"big")
    xs=[M]
    for i in range(4):
        xs.append(round(F(xs[-1]*round(F(u*u,M)),M)))
    coeff=[M]
    for root in xs[1:]:
        new=[0]+coeff
        for j,a in enumerate(coeff):
            new[j]-=round(F(a*root,M))
        coeff=new
    values=[x//2 if x%2==0 else -(x+1)//2 for x in codes]
    m=len(codes)//2
    out=[]
    p=M
    for z in values[:m]:
        t=round(F(p*xs[1],M))
        a=round(F(u*(M+p),M+t))
        out.append(z+round(F(a*out[-1],M)) if out else z)
        p=t
    ds=[0]*4
    for z in values[m:]:
        dot=sum(F(a*x,M) for a,x in zip(coeff[:-1],ds[-4:]))
        ds.append(z-round(dot))
    left=[r+d for r,d in zip(out,ds[4:])]
    got=tuple(left[::-1]+[M-sum(out)-sum(left)]+out)
    check(got==q and raw(got)==raw(q),"independent prediction")
    return dict(u48=u,center=q[m],right_abs_max=max(map(abs,values[:m])),
                mirror_abs_max=max(map(abs,values[m:])),exact_zero_residuals=values.count(0),
                residuals_abs_le_one=sum(abs(x)<=1 for x in values))


def main():
    p=ArgumentParser()
    p.add_argument("input",type=Path,nargs="?",default=ROOT.parent/"work427"/"inputs427.json")
    args=p.parse_args()
    q,d=load(args.input)
    pin=sha256(raw(q)).digest()
    table={}
    for mode in codec["MODES"]:
        data=encode(q,mode)
        got=decode(data,pin)
        check(got==q and raw(got)==raw(q) and sum(got)==M and min(got)>0,"total and order")
        check(encode(got,mode)==data,"wire roundtrip")
        entry=dict(frame_bytes=len(data),sha256=sha(data),positive=len(got),sum=sum(got))
        if mode in ("group_end","group_delta_end","mirror","predict"):
            values,entry["group_check"]=group_audit(data,12 if mode=="predict" else 6,len(q)-1)
            if mode=="predict":
                entry["independent_inverse"]=cross_check(data,values,q)
        elif mode not in ("rank","raw","raw_end"):
            entry["width"]=data[7 if mode=="fixed_peak" else 6]
        table[mode]=entry
    best=min(table,key=lambda mode:table[mode]["frame_bytes"])
    size=len(encode(q))
    check(best=="predict" and size==table[best]["frame_bytes"],"selection")
    cap=(comb(M-1,len(q)-1)-1).bit_length()
    check(2**(cap-1)<comb(M-1,len(q)-1)<=2**cap,"fixed-length counting")
    check(table["rank"]["frame_bytes"]==6+(cap+7)//8,"fixed-length construction")
    accounting={}
    for k,v in d["hrq"].items():
        base=v["sidecar"]+v["checkpoint"]+32
        accounting[k]=dict(previous_checkpoint=v["checkpoint"],previous_rate_table=v["sidecar"],
                           previous_config_pin=32,with_raw=base+len(raw(q)),with_frame=base+size,
                           with_frame_plus_independent_weight_pin=base+size+32)
    print(json.dumps(dict(
        ordered_u48be_sha256=pin.hex(),projection=INPUT,observed_table=dict(
        raw_bytes=len(raw(q)),raw_bits=len(raw(q))*8,min=min(q),max=max(q),n=len(q),sum=sum(q),
        best_of_observed=best,frame_bytes=size,bytes_saved_vs_raw=len(raw(q))-size,
        independent_weight_pin_extra=32),formats=table,rank_fixed_length_bits=cap,
        exhaustive_small_rank_tables=brute_rank(),synthetic_examples=positive_examples(),
        hypothetical_separate_objects=accounting, imported_by_native=False),
        indent=2,sort_keys=True))


if __name__=="__main__":
    main()
