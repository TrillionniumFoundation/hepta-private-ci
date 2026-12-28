"""Predict routes before any suffix label release. Output only deployable choices plus a replay digest."""
from bisect import bisect_left,bisect_right
from hashlib import sha256
from pathlib import Path
import json,os,sys,time
from lineage_source import check,wire,digest
from reg123_freeze import file
from reg123_weight import native,evaluate

CAL="83e5933617d6f25d568b14d7db58be9ebff9ee581c71a9a32fe7e7f2758ae740"
LOCK="71e75d5d03917f3c1f9d81faeed1d5e98a872386ee9e812a1afe42fe961f831d"
RULES=("parent","qwen","global","domain","polarity_domain","rank","knn15","vote","no_margin","no_tag")
BASES=("logistic","extra_trees")
CAL_D=[0]*64+[1]*64+[2]*64
TEST_D=[0]*343+[1]*361+[2]*360


def rank(ordered,g):
    return 32*(bisect_left(ordered,g)+bisect_right(ordered,g))//len(ordered)


def build():
    paired=file("frozen")
    ab=file("ab")
    check(digest(paired)==LOCK and digest(ab)==CAL and ab["ab"]==paired["ab"])
    labels=list(map(int,ab["labels"]))
    rows=paired["results"]
    check(len(rows)==1256 and len(labels)==192)
    valid=[i for i,(p,_,q,*_) in enumerate(rows[:192]) if p!=q]
    check(len(valid)>=15)
    r1=sorted(rows[i][1] for i in valid)
    r2=sorted(rows[i][3] for i in valid)

    def encode(i,d):
        p,g,q,h,m,_,_=rows[i]
        a,b=rank(r1,g),rank(r2,h)
        return (d,p,q,a,b,[g/1e6,h/1e6,a,b,q,int(d==0),int(d==1),int(d==2),m])
    old=[encode(i,CAL_D[i]) for i in valid]
    target=[int(labels[i]==rows[i][2]) for i in valid]
    fresh=[encode(i+192,d) for i,d in enumerate(TEST_D)]
    check(set(target)=={0,1} and all(p!=q for d,p,q,*_ in old))
    return old,target,fresh


def majority(bits):
    values=list(bits)
    return int(2*sum(values)>len(values))


def policies(fn,train,y,new):
    choices={name:[] for name in RULES}
    tape=sha256()
    pairs=0
    for j,(d,p,q,a,b,_) in enumerate(new):
        bits=[0]*len(RULES)
        if p!=q:
            votes=[0]*3
            nearest=[]
            for i,((s,_,u,c,h,_),bit) in enumerate(zip(train,y,strict=True)):
                t=int(s!=d)+2*int(q!=u)
                w,dist=evaluate(fn,a,b,c,h,t)
                flat,_=evaluate(fn,0,0,0,0,t)
                untagged,_=evaluate(fn,a,b,c,h,0)
                for k,val in enumerate((w,flat,untagged)):
                    votes[k]+=val*(2*bit-1)
                nearest.append((dist,i))
                pairs+=1
            cuts=sorted(nearest)[:15]
            bits=[0,1,majority(y),majority(y[i] for i,x in enumerate(train) if x[0]==d),
                  majority(y[i] for i,x in enumerate(train) if x[0]==d and x[2]==q),
                  int(b>a),majority(y[i] for dist,i in cuts),*map(lambda z:int(z>0),votes)]
            tape.update(wire([j,votes,cuts]))
        for key,bit in zip(RULES,bits,strict=True):
            choices[key].append(str(bit))
    return dict(calibration=len(train),fresh=len(new),pairs=pairs,weight_calls=3*pairs,
                trace=tape.hexdigest(),actions={k:"".join(v) for k,v in choices.items()})


def stamp():
    return time.monotonic_ns(),time.process_time_ns()


def measured(label,times,func,*args):
    a,b=stamp()
    result=func(*args)
    c,d=stamp()
    times[label]=[c-a,d-b]
    return result


def main():
    times={}
    train,target,fresh=measured("features",times,build)
    owned,fn=(native(Path(sys.argv[1])) if len(sys.argv)>1 else ([],None))
    try:
        result=measured("shared_rules_and_checks",times,policies,fn,train,target,fresh)
    finally:
        for fd in owned:
            os.close(fd)
    if len(sys.argv)>1:
        with Path("rules_cost.json").open("xb") as out:
            out.write(wire(times))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
