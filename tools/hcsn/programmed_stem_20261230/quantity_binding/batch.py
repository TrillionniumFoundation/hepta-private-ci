"""Raw request API. Inference is blind to evaluation sources and caller order."""
from collections import Counter
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from observe import Read,LinearCell,EquationCell,from_layers,image,sha,Planner
from binding import Bind

MODES=("primary","previous","direct","no_votes","no_scale","short","no_linear","no_check","no_prior")

def freeze(v):
    return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()

def assess(work,requests,key="10",mode="primary",extra=None,*,checkpoint=None,audit=None):
    if not __debug__:raise RuntimeError("checks required")
    if not isinstance(requests,list) or not all(type(s) is str for s in requests):
        raise ValueError("expected list of strings")
    if key not in ("05","10") or mode not in MODES:raise ValueError("unknown mode")
    work=Path(work)
    matrix=image(work,key)
    f=Read(matrix,mode,extra)
    engine=EquationCell if mode in ("no_linear","previous") else LinearCell
    outputs=[]
    paths,states,steps,solvers,codes=Counter(),Counter(),Counter(),Counter(),Counter()
    proof=hashlib.sha256()
    with engine(work/"deps",*from_layers(matrix),checkpoint=checkpoint) as h:
        for s in requests:
            plan=Planner(f.old) if mode=="previous" else Bind(f)
            answer=plan.answer(s,h)
            outputs.append(answer)
            graph=plan.g
            solver=getattr(plan,"solver","previous")
            count=getattr(graph,"steps",None)
            selected=getattr(plan,"codes",[])
            paths[plan.path]+=1
            states[plan.status]+=1
            solvers[solver]+=1
            steps[str(count)]+=1
            codes.update(selected)
            proof.update(freeze([plan.path,plan.status,graph.values,graph.dims,graph.facts,selected]))
            if audit is not None:
                audit.append(dict(path=plan.path,status=plan.status,steps=count,solver=solver,
                                facts=len(graph.facts),codes=selected))
        stats=h.stats()
        identity=h.identity
    return outputs,dict(tier=key,mode=mode,image=sha(matrix.tobytes()),lexical=f.old.fingerprint,
        supplementary=f.digest,extra_supplied=extra is not None,identity=identity,
        answer=sha(freeze(outputs)),count=len(outputs),issued=sum(v is not None for v in outputs),
        bindings=proof.hexdigest(),calls=stats,states=dict(states),paths=dict(paths),
        features=sorted(f.used),steps=dict(steps),solvers=dict(solvers),
        codes=dict(codes),inherited_words=sorted(f.old.used))

def predict_batch(work,requests,key="10",mode="primary",extra=None,*,checkpoint=None):
    return assess(work,requests,key,mode,extra,checkpoint=checkpoint)[0]

def run(work,raw,dest):
    requests=json.loads(raw)
    dest=Path(dest)
    dest.mkdir(exist_ok=False)
    result=dict(source=sha(raw),runs={})
    for key,mode in [("05","primary"),("10","primary")]+[("05",m) for m in MODES[1:]]:
        outputs,summary=assess(work,requests,key,mode)
        name=key+"_"+mode
        (dest/(name+".json")).write_bytes(freeze(outputs))
        result["runs"][name]=summary
    result["equal_outputs"]=result["runs"]["05_primary"]["answer"]==result["runs"]["10_primary"]["answer"]
    result["equal_graphs"]=result["runs"]["05_primary"]["bindings"]==result["runs"]["10_primary"]["bindings"]
    (dest/"SEALED.json").write_bytes(freeze(result))
    return result

if __name__=="__main__":
    work,source,out=map(Path,sys.argv[1:])
    run(work,source.read_bytes(),out)
