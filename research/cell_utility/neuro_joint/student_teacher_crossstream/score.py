"""Post-lock scoring only. Compare all masks under equal budgets and both fixed orders."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import process_time_ns, perf_counter_ns
import json
import numpy as np
import sys

from .replay import HERE, BASE, RANK, INTENTS, PARTS, MODES, TEACHERS, LEVELS, MASKS, hash_file, require
from ..student_teacher_crossdeadline import pair

TAGS=tuple(f"{k}/{m}/{price}" for k in LEVELS for m in MASKS for price in ("pure","price"))
PRIMARY=TAGS.index("R/7/pure")
COLUMNS=("saving","active_saving","coverage","volume","operations","transfers","false_alerts",
         "op_recall","handoff_recall","wins","losses","worst","best","alert_ceiling",
         "macro_fee","raw_fee")
TESTS=("positive","same_teacher","other_teachers","all_single","all_double","all_rules",
       "tasks","passed")


def decode_bits(raw):
    chunk=np.frombuffer(raw,dtype=np.uint8).reshape(-1,2,6)
    bits=np.unpackbits(chunk[:,:,:4],axis=2,bitorder="little")
    support=np.unpackbits(chunk[:,:,4:],axis=2,bitorder="little")
    require(not bits[:,:,28:].any() and not support[:,:,14:].any())
    active=np.repeat(support[:,:,:14],2,axis=2)
    values=bits[:,:,:28]
    require(np.all(values<=active) and np.all(values[:,:,0::2]<=values[:,:,1::2]))
    return values,active


def groups_for(repo):
    # Order from the public inventory only, reconstructed independently of the live learner.
    identity=json.loads((pair.amended.HERE/"actions.json").read_bytes())["targets"]
    tasks={}
    for name in TEACHERS:
        filename=repo/identity[name]["path"]
        require(hash_file(filename)==identity[name]["digest"])
        for entry in json.loads(filename.read_bytes())["simulations"]:
            raw=entry["task_id"]
            uid=pair.split.task_root("telecom",raw)
            intent,_,atom=pair.split.shape(raw)
            require(tasks.setdefault(uid,(intent,atom))==(intent,atom))
    ordered={}
    for intent in INTENTS:
        keys={s for k,(i,s) in tasks.items() if i==intent}
        blocks=[sorted(k for k,tag in tasks.items() if tag==(intent,s)) for s in keys]
        ordered[intent]=sorted(blocks)
    return ordered


def paired(repo,path,lock):
    require(hash_file(path)==lock["tape"] and hash_file(BASE/"reader.py")==lock["reader"])
    for f,value in lock["files"].items():
        require(hash_file(HERE/f)==value)
    index=groups_for(repo)
    _,_,folds=pair.split.run(repo)
    recordings={s:pair.amended.src.read(repo,s)[0] for s in TEACHERS}
    release=json.loads(pair.ORIGINAL.read_bytes())["modes"]
    transcript=sha256()
    signed={}
    for scope in INTENTS:
        for mode in MODES:
            rows,_=pair.stream(recordings,folds[scope][1],mode,scope,release)
            transcript.update(np.array([r[-2] for r in rows],dtype="<u2"))
            transcript.update(bytes(r[-1] for r in rows))
            assignments={}
            for key,trial,t,ordinal,x,y in rows:
                events=assignments.setdefault((key,t),[])
                events.append(y)
            require(len(assignments)==len(folds[scope][1])*3)
            signed[mode,scope]=assignments
    require(transcript.hexdigest()==json.loads((pair.HERE/"pair.json").read_bytes())["paired"])
    data={}
    with path.open("rb") as stream:
        require(stream.read(4)==b"CST1")
        for mode in MODES:
            for rank in RANK:
                for scope in INTENTS:
                    batches=index[scope]
                    reference=lock["results"][f"{mode}/{rank}/{scope}"]
                    if rank=="reverse":
                        batches=batches[::-1]
                    meta=Counter()
                    for block in batches:
                        bits=stream.read(1)[0]
                        require(bits in (0,1,3))
                        for p,part in enumerate(PARTS):
                            meta[part]+=int(bool(bits>>p&1))
                        for uid in block:
                            for t,name in enumerate(TEACHERS):
                                labels=signed[mode,scope][uid,t]
                                n=len(labels)
                                y=np.array(labels,dtype=np.int64)
                                issued,covered=decode_bits(stream.read(12*n))
                                require(len(issued)==n)
                                hit=np.zeros((2,4,len(TAGS)),dtype=np.int64)
                                for k in range(4):
                                    hit[:,k]=issued[y==k].sum(axis=0)
                                counts=np.bincount(y,minlength=4)
                                for i,part in enumerate(PARTS):
                                    active=bool(bits>>i&1)
                                    coverage=covered[:,i,:].sum(axis=0).astype(np.int64)
                                    require(active or not coverage.any())
                                    data.setdefault((mode,rank,part,scope,name),[]).append(
                                        (active,n,counts,hit[i],coverage))
                    require(all(reference["access"][k]["delivered"]==meta[k] for k in PARTS))
        require(not stream.read(1))
    return data


def rounded(x):
    if type(x) is F:
        return round(float(x),10)
    if type(x) is dict:
        return {k:rounded(v) for k,v in x.items()}
    if type(x) in (tuple,list):
        return [rounded(v) for v in x]
    return x


def metrics(rows,student,labels):
    active=0
    n=0
    moves=[]
    count=[0]*4
    support=volume=F(0)
    for ready,steps,_,records,covered in rows:
        x=[int(v) for v in records[:,student]]
        active+=ready
        n+=steps
        count=[v+w for v,w in zip(count,x)]
        moves.append(F(4*(x[2]+x[3])-x[0]-x[1],steps))
        support+=F(int(covered[student]),steps)
        volume+=F(sum(x),steps)
    size=len(rows)
    saving=sum(moves,F(0))/size
    micro=4*sum(count[2:])-sum(count[:2])
    all_targets=sum((r[2] for r in rows),np.zeros(4,dtype=np.int64))
    recalls=[F(count[j],int(all_targets[j])) if all_targets[j] else None for j in (2,3)]
    return (saving,sum(moves,F(0))/active if active else None,support/size,volume/size,
            count[2],count[3],count[0]+count[1],*recalls,
            sum(x>0 for x in moves),sum(x<0 for x in moves),min(moves),max(moves),
            saving*size/volume if saving>0 else None,
            saving*n/labels if saving>0 and labels else None,
            F(micro,labels) if micro>0 and labels else None)


def judge(bank,t):
    best=bank[PRIMARY]
    s=best[0]
    same=bank[TAGS.index(f"R/{1<<t}/pure")][0]
    others=bank[TAGS.index(f"R/{7^(1<<t)}/pure")][0]
    single=max(bank[TAGS.index(f"R/{i}/pure")][0] for i in (1,2,4))
    dual=max(bank[TAGS.index(f"R/{i}/pure")][0] for i in (3,5,6))
    competing=max(row[0] for j,row in enumerate(bank) if j!=PRIMARY)
    return (s>0,s>same,s>others,s>single,s>dual,s>competing,best[10]==0,
            s>max(0,single,dual) and best[10]==0)


def evaluate(repo,tape):
    lock=json.loads((HERE/"actions.json").read_bytes())
    groups=paired(repo,tape,lock)
    outputs={}
    for mode in MODES:
        for rank in RANK:
            for part in PARTS:
                cells={}
                scores=Counter()
                for scope in (*INTENTS,"all"):
                    source=[intent for intent in INTENTS if scope in ("all",intent)]
                    reads=sum(lock["results"][f"{mode}/{rank}/{d}"]["students"][part+"/R/7"]["read"]
                              for d in source)
                    for t,name in enumerate(TEACHERS):
                        rows=[row for d in source for row in groups[mode,rank,part,d,name]]
                        bank=[metrics(rows,j,reads) for j in range(len(TAGS))]
                        tests=judge(bank,t)
                        cells[f"{name}/{scope}"]=dict(tasks=len(rows),opportunities=sum(v[1] for v in rows),
                            active=sum(row[0] for row in rows),eligible=sum(row[1] for row in rows if row[0]),
                            target=np.sum([v[2] for v in rows],axis=0).tolist(),
                            access=reads,metrics=bank,tests=tests)
                        if scope!="all":
                            scores.update({k:int(v) for k,v in zip(TESTS,tests,strict=True)})
                outputs[f"{mode}/{rank}/{part}"]=dict(passed=scores,cells=cells)
    exact=sha256(json.dumps(outputs,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
    return dict(files={f:hash_file(HERE/f) for f in ("actions.json","score.py","test_score.py")},
                exact=exact,models=TAGS,primary=PRIMARY,fields=COLUMNS,tests=TESTS,results=rounded(outputs))


if __name__=="__main__":
    require(len(sys.argv)==4)
    start=process_time_ns(),perf_counter_ns()
    result=evaluate(Path(sys.argv[2]),Path(sys.argv[3]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
