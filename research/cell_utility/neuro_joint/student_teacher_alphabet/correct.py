"""Anchor J at its exact old law while using quantized conditionals within each J."""
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from . import base as a

bit,x,p,np,m,check,HERE = a.bit,a.x,a.p,a.np,a.m,a.check,a.HERE
v,b,g = a.v,a.b,a.g
FILES = ("base.json","base.py","correct.py","test_correct.py","CORRECTION.md",
         "../student_teacher_bit/law.py","../student_teacher_bit/lookup.json",
         "../student_teacher_bit/selection.json","../student_teacher_table/packed.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def ratios(exact,coarse):
    check(len(exact)==len(coarse) and all(v>0 for row in coarse for v in row))
    result=[]
    for true,approx in zip(zip(*exact,strict=True),zip(*coarse,strict=True),strict=True):
        rel=[Q(i,j) for i,j in zip(true,approx,strict=True)]
        top=max(rel)
        row=[]
        for value in rel:
            scaled=value/top
            shift=scaled.denominator.bit_length()-scaled.numerator.bit_length()+63
            mantissa=(scaled.numerator<<shift)//scaled.denominator
            check(1<<62<=mantissa<1<<64 and shift<1<<16)
            check(mantissa*scaled.denominator<=scaled.numerator<<shift<(mantissa+1)*scaled.denominator)
            row.append((mantissa,shift))
        result.append(row)
    return result


def model():
    raw=json.loads((HERE/"base.json").read_bytes())
    check(raw["files"]==a.identity())
    original,*_=bit.sources()
    den,weights=bit.a.probabilities()
    hist=[bit.a.histogram(row,den,m.B) for row in weights]
    check(x.digest(json.dumps(hist,separators=(",",":")).encode())==original["histogram"])
    _,old=bit.a.peer_law([sum(t[6:]) for t in hist],132*den**m.B)
    check(json.loads(json.dumps(bit.a.encode(old)))==original["lookup"])
    compact=a.letters(raw["weights"],a.START)
    _,fresh=bit.a.peer_law([row[1] for row in compact],a.SIZE)
    check(x.digest(json.dumps(fresh,separators=(",",":")).encode())==raw["summary"]["binary_projection"])
    refined=ratios(old,fresh)
    check(bit.a.restore(refined).min()>0)
    return raw,refined,bit.a.restore(bit.a.encode(fresh)),bit.a.restore(original["lookup"])


def run(source,body):
    files=identity()
    start=x.source.timestamp()
    raw,refined,approx,original=model()
    times=dict(analytic=p.interval(start))
    projection,response,(earlier,_,_)=bit.r.sources()
    seed,commit=g.seed()
    law=g.tables(projection)
    packed=json.loads((v.HERE/"packed.json").read_bytes())
    previous=json.loads((bit.HERE/"selection.json").read_bytes())
    check(previous["seed"]==commit and previous["files"]==bit.identity())
    check(x.digest(body)==packed["summary"]["direct"] and packed["files"]==v.identity())
    old=np.frombuffer(body,dtype="<u4").reshape(v.N,m.P)
    inputs={}
    noted=x.source.timestamp()
    with g.library() as (draw,cc),g.a.library() as (fn,response_cc),b.c.library() as (dll,risk_cc):
        check(cc==projection["compiler"] and response_cc==response["compiler"] and risk_cc==earlier["compiler"])
        for key,n in g.PANEL.items():
            ref=previous["conditions"][key]
            data=source.read(n*m.P*4)
            check(x.digest(data)==ref["choices"])
            decisions=np.frombuffer(data,dtype="<u2").reshape(n,m.P,2)
            inputs[key]=(*a.audit(draw,law,seed,key,ref,decisions,old),decisions)
        check(source.read(1)==b"")
        times["prefixes"]=p.interval(noted)
        table,report,times["prepare"]=b.prepare(dll,fn,earlier)
        check(report==response["profiles"])
        noted=x.source.timestamp()
        unique=np.unique(np.concatenate([h.ravel() for h,j,r in inputs.values()]))
        changes=[]
        matrix=np.zeros_like(old)
        for h in unique:
            matrix[h]=v.row(int(h),approx,table)
            for j in np.flatnonzero(matrix[h]!=old[h]):
                changes.append([int(h),int(j),int(old[h,j]),int(matrix[h,j])])
                check(v.row(int(h),original,table)==old[h].tolist())
        check(len(changes)==raw["any_j_changed"] and len(unique)==raw["rows"])
        mismatches=[]
        for key,(words,peers,decisions) in inputs.items():
            differences=np.argwhere(matrix[words,peers]!=old[words,peers])
            check(len(differences)==raw["observed"][key]["differences"])
            for panel,slot in differences.tolist():
                people,actor=g.profiles(seed,key,panel),g.initial(seed,key,panel)
                prefix,current=g.draw(draw,law,seed,key,panel,people,actor,g.PREFIX)
                hist=bit.i.profiles(prefix)
                price,_,actual,_=bit.i.compute(hist,table,peers[panel],original)
                _,_,other,_=bit.i.compute(hist,table,peers[panel],approx)
                suffix,_=g.draw(draw,law,seed,key,panel,people,current,g.CONTINUE)
                first,_=b.decide(table.policy,price,suffix[:,:-1])
                def pair(arms):
                    chosen=int(arms[slot])
                    return [int(first[slot,chosen]) if chosen>=0 else 0,chosen+1]
                check(pair(actual)==decisions[panel,slot].tolist())
                mismatches.append(dict(group=key,h=int(words[panel,slot]),j=int(peers[panel,slot]),
                                       original=pair(actual),rounded=pair(other)))
        times["audit"]=p.interval(noted)
    check(files==identity())
    times["all"]=p.interval(start)
    limit=Q(raw["summary"]["panel_bound"])+Q(raw["summary"]["binary_upper"])
    return dict(files=files,correction=refined,changed=changes,observed=mismatches,
                total_variation=str(limit),anchor_bytes=96*48*10),times


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as source:
        report,times=run(source,Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(times,indent=2,sort_keys=True),file=clock)
    print(json.dumps(report,indent=2,sort_keys=True))
