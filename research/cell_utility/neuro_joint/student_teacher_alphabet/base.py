"""Quantize K once so every refinement projects to exactly the same binary law."""
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from ..student_teacher_bit import train as bit
from ..student_teacher_table import pack as v

a,g,p,x,m,b,check,np = bit.a,bit.g,bit.p,bit.x,bit.m,bit.b,bit.check,bit.np
HERE = Path(__file__).parent
CHOICES = (1,2,3,4,8,10)
START = (6,)
SIZE = 1<<48
TRAIN = 512
FILES = ("PLAN.md","__init__.py","base.py","test_base.py","../student_teacher_bit/lookup.json",
         "../student_teacher_bit/law.py","../student_teacher_bit/selection.json",
         "../student_teacher_bit/train.py","../student_teacher_table/pack.py",
         "../student_teacher_table/packed.json","../student_teacher_table/results.json",
         "../student_teacher_exchange/projection.json","../student_teacher_exchange/generator.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def quantize(hist,total,scale=SIZE):
    check(min(hist)>=0 and sum(hist)==total>0)
    positive = [i for i,w in enumerate(hist) if w]
    d = len(positive)
    check(d<scale)
    raw = [(scale-d)*v for v in hist]
    values = [int(v>0)+w//total for v,w in zip(hist,raw,strict=True)]
    remain = scale-sum(values)
    check(0<=remain<d)
    for i in sorted(positive,key=lambda i:-(raw[i]%total))[:remain]:
        values[i] += 1
    check(sum(values)==scale and all((w>0)==(v>0) for w,v in zip(hist,values,strict=True)))
    error = Q(sum(abs(w*scale-v*total) for w,v in zip(hist,values,strict=True)),2*scale*total)
    check(error<=Q(3*d,2*scale))
    return values,error


def letters(weights,thresholds):
    check(tuple(sorted(set(thresholds)))==thresholds and 0<thresholds[0] and thresholds[-1]<=m.B)
    left = (0,)+thresholds
    right = thresholds+(m.B+1,)
    rows = [[sum(row[i:j]) for i,j in zip(left,right,strict=True)] for row in weights]
    check(len(rows)==96 and all(sum(row)==SIZE for row in rows))
    return rows


def baseline():
    original,*_ = bit.sources()
    den,weights = a.probabilities()
    hist = [a.histogram(t,den,m.B) for t in weights]
    check(x.digest(json.dumps(hist,separators=(",",":")).encode())==original["histogram"])
    total = 132*den**m.B
    law,errors = zip(*(quantize(row,total) for row in hist),strict=True)
    scale = Q(3*(m.B+1),2*SIZE)
    compact = letters(law,START)
    old_den,old = a.peer_law([sum(row[6:]) for row in hist],total)
    denominator,fresh = a.peer_law([row[1] for row in compact],SIZE)
    check(denominator==3*(SIZE*a.D)**47)
    deviation = max(Q(sum(abs(i*denominator-j*old_den) for i,j in zip(first,second,strict=True)),
                      2*denominator*old_den) for first,second in zip(old,fresh,strict=True))
    check(deviation<=47*max(errors)<=47*scale)
    summary = dict(scale=SIZE,histogram=original["histogram"],worst=str(max(errors)),
                   single_bound=str(scale),panel_bound=str(47*scale),binary_upper=str(Q(-((-deviation*(1<<80))//1),1<<80)),
                   binary_projection=x.digest(json.dumps(fresh,separators=(",",":")).encode()))
    return law,fresh,summary


def audit(draw,law,seed,category,expected,old,direct):
    n = g.PANEL[category]
    bits = np.zeros((n,m.P),dtype=np.uint8)
    words = np.zeros((n,m.P),dtype=np.int32)
    for j in range(n):
        people,actor = g.profiles(seed,category,j),g.initial(seed,category,j)
        prefix,_ = g.draw(draw,law,seed,category,j,people,actor,g.PREFIX)
        hist = bit.i.profiles(prefix)
        words[j] = [int.from_bytes(b.q.c.pack(h),"little") for h in hist]
        bits[j] = [h[4]>=6 for h in hist]
    peers = (bits.sum(axis=1,keepdims=True)-bits).astype(np.uint8)
    check(x.digest(bits.tobytes())==expected["all_bits"] and x.digest(peers.tobytes())==expected["peers"])
    check(np.array_equal(direct[words,peers]&7,old[:,:,1]))
    return words,peers


def run(source,raw):
    files = identity()
    start = x.source.timestamp()
    weights,fresh,summary = baseline()
    times = dict(analytic=p.interval(start))
    noted = x.source.timestamp()
    projection,response,(earlier,_,_) = bit.r.sources()
    seed,commit = g.seed()
    model = g.tables(projection)
    packed = json.loads((v.HERE/"packed.json").read_bytes())
    verified = json.loads((v.HERE/"results.json").read_bytes())
    previous = json.loads((bit.HERE/"selection.json").read_bytes())
    check(previous["seed"]==commit and previous["files"]==bit.identity() and packed["files"]==v.identity())
    check(verified["files"]["packed.json"]==x.digest((v.HERE/"packed.json").read_bytes()))
    check(verified["files"]["../student_teacher_bit/selection.json"]==x.digest((bit.HERE/"selection.json").read_bytes()))
    check(x.digest(raw)==packed["summary"]["direct"])
    original = np.frombuffer(raw,dtype="<u4").reshape(v.N,m.P)
    inputs = {}
    for category in g.PANEL:
        check(verified["classes"][category]["peers"]==previous["conditions"][category]["peers"])
    with g.library() as (draw,cc),g.a.library() as (fn,response_cc),b.c.library() as (dll,risk_cc):
        check(cc==projection["compiler"] and response_cc==response["compiler"] and risk_cc==earlier["compiler"])
        times["build"] = p.interval(noted)
        noted = x.source.timestamp()
        for category,n in g.PANEL.items():
            prior = previous["conditions"][category]
            data = source.read(n*m.P*4)
            check(prior["choices"]==x.digest(data))
            old = np.frombuffer(data,dtype="<u2").reshape(n,m.P,2)
            inputs[category] = audit(draw,model,seed,category,prior,old,original)
        check(source.read(1)==b"")
        times["observations"] = p.interval(noted)
        table,report,times["prepare"] = b.prepare(dll,fn,earlier)
        check(report==response["profiles"])
    noted = x.source.timestamp()
    matrix = np.zeros_like(original)
    unique = np.unique(np.concatenate([words.ravel() for words,peers in inputs.values()]))
    lookup = a.restore(a.encode(fresh))
    for h in unique:
        matrix[h] = v.row(int(h),lookup,table)
    impact = {}
    for category,(words,peers) in inputs.items():
        impact[category] = dict(devices=words.size,keys=len(np.unique(words*m.P+peers)),
                                differences=int((matrix[words,peers]!=original[words,peers]).sum()))
    records = dict(files=files,weights=weights,summary=summary,observed=impact,rows=len(unique),
                   compared=len(unique)*m.P,any_j_changed=int((matrix[unique]!=original[unique]).sum()))
    times["verify"] = p.interval(noted)
    times["all"] = p.interval(start)
    check(files==identity())
    return records,times


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as source:
        report,times = run(source,Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(times,indent=2,sort_keys=True),file=clock)
    print(json.dumps(report,indent=2,sort_keys=True))
