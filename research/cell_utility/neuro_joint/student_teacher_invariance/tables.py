"""Rebuild frozen local scores and the deployed four-symbol likelihood table."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import marginals as audit

k,t,fit,check,HERE=audit.k,audit.t,audit.fit,audit.check,audit.HERE
b,l,np=fit.b,fit.l,k.np
FILES=("PLAN.md","marginals.json","kernel.py","marginals.py","tables.py","test_tables.py",
       "../student_teacher_response/selection.json","../student_teacher_response/policy.py",
       "../student_teacher_response/response.cc","../student_teacher_stopping/selection.json",
       "../student_teacher_exchange/policies.py","../student_teacher_alphabet/fit.json",
       "../student_teacher_alphabet/fit.py","../student_teacher_alphabet/law.py",
       "../student_teacher_alphabet/law.cc","../student_teacher_alphabet/correction.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def freeze(arrays):
    # Avoid the ABI's uninitialized padding in each x87 long double.
    result=[]
    for x in arrays:
        check(x.dtype==l.F and x.min()>=0 and x.max()<=1)
        mantissa,exponent=np.frexp(x)
        bits=np.ldexp(mantissa,64).astype("<u8")
        shifts=exponent.astype("<i2")
        check(np.array_equal(np.ldexp(bits.astype(l.F),shifts.astype(np.int32)-64),x))
        result.extend([bits.tobytes(),shifts.tobytes()])
    return b"".join(result)


def thaw(blob,dimensions):
    start=0
    for shape in dimensions:
        n=shape[0]*shape[1]
        parts=np.frombuffer(blob,dtype="<u8",count=n,offset=start)
        power=np.frombuffer(blob,dtype="<i2",count=n,offset=start+8*n).astype(np.int32)
        result=np.ldexp(parts.astype(l.F),power-64).reshape(shape)
        check(result.min()>=0 and result.max()<=1)
        yield result
        start+=10*n
    check(start==len(blob))


def encode(local,peers,table,arms):
    pieces=[freeze([peers,local])]
    check(arms.min()>=-1 and arms.max()<=6)
    for words,answers in zip(table.words,table.answers,strict=True):
        count=len(answers)
        check(words.shape==(k.W,) and words.max()<count<=65536 and answers.shape==(count,96))
        pieces.extend((count.to_bytes(4,"little"),words.astype("<u2").tobytes(),answers.astype("<u4").tobytes()))
    pieces.append(arms.astype(np.int8).tobytes())
    return b"".join(pieces)


def decode(blob):
    start=10*96*(k.W+19600)
    peers,local=thaw(blob[:start],[(19600,96),(k.W,96)])
    values=np.empty((k.W,7,96),dtype=np.int64)
    for j in range(7):
        count=int.from_bytes(blob[start:start+4],"little")
        start+=4
        words=np.frombuffer(blob,dtype="<u2",count=k.W,offset=start)
        start+=2*k.W
        check(words.max()<count<=65536)
        answer=np.frombuffer(blob,dtype="<u4",count=count*96,offset=start).reshape(count,96)
        start+=count*96*4
        values[:,j]=answer[words]
    values*=np.asarray(b.a.MARGINS,dtype=np.int64)
    arms=np.frombuffer(blob,dtype=np.int8,offset=start)
    check(len(arms)==k.W and int(values.max())<1<<44 and int(values.min())>-(1<<44))
    check(arms.min()>=-1 and arms.max()<=6)
    return local,peers,values,arms


def select(local,values):
    out=[]
    for j in range(0,len(local),48):
        at=j if j+48<=len(local) else len(local)-48
        piece=fit.select((local[at:at+48],values[at:at+48]))
        out.extend(piece[j-at:].tolist())
    check(len(out)==len(local))
    return np.array(out,dtype=np.int8)


def run():
    launch=t.start()
    source=identity()
    proof=json.loads((l.HERE/"fit.json").read_bytes())
    check(proof["files"]==fit.identity() and proof["chosen"][-1]==[1,2,6])
    _,response,(earlier,_,_)=fit.r.sources()
    check(np.finfo(l.F).nmant==63 and b.k.SCALE==1<<36)
    clock=dict(start=t.elapsed(launch))
    with fit.g.a.library() as (fn,cc),b.c.library() as (dll,prior_cc),l.compiled() as (solver,compiler):
        check(cc==response["compiler"] and prior_cc==earlier["compiler"] and compiler==proof["compiler"])
        mark=t.start()
        table,report,_=b.prepare(dll,fn,earlier)
        check(report==response["profiles"])
        clock["response"]=t.elapsed(mark)
        mark=t.start()
        peers,meta,_=l.compute(solver,l.source(),(1,2,6))
        expected,=[v["model"] for v in proof["stages"][-1]["candidates"].values()
                   if v["model"]["cuts"]==proof["chosen"][-1]]
        check(meta==expected and sha256(freeze([peers])).hexdigest()==meta["lookup"])
        clock["peer"]=t.elapsed(mark)
    mark=t.start()
    states=k.states(32)
    weights=np.asarray(l.BASE,dtype=l.F)/l.D
    local=np.stack([fit.u.relative(h) for h in states])*weights
    check(local.shape==(k.W,96))
    check(all(int.from_bytes(b.q.c.pack(h),"little")==i for i,h in enumerate(states)))
    fit.u.relative.cache_clear()
    values=np.empty((k.W,7,96),dtype=np.int64)
    for i in range(7):
        values[:,i]=table.answers[i][table.words[i]]
    values*=np.asarray(b.a.MARGINS,dtype=np.int64)
    arms=select(local,values)
    low=[float(x[x>0].min()) for x in (local,peers)]
    check(min(low)>2.0**-400 and peers.min()>0)
    clock["local"]=t.elapsed(mark)
    mark=t.start()
    raw=encode(local,peers,table,arms)
    check(all(np.array_equal(x,y) for x,y in zip((local,peers,values,arms),decode(raw),strict=True)))
    clock["codec"]=t.elapsed(mark)
    check(source==identity())
    clock["total"]=t.elapsed(launch)
    return dict(files=source,sha256=sha256(raw).hexdigest(),bytes=len(raw),peer=meta["lookup"],minimum=low,
                arm_digest=sha256(arms.tobytes()).hexdigest(),frequencies=np.bincount(arms+1,minlength=8).tolist(),
                maximum=max(int(values.max()),-int(values.min()))),raw,clock


if __name__=="__main__":
    record,body,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    with Path(sys.argv[2]).open("xb") as out:
        out.write(body)
    print(json.dumps(record,indent=2,sort_keys=True))
