"""Run the pinned upstream network from BOS on each distinct observation."""
from pathlib import Path
from subprocess import run as execute
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run import assignment, check, prepare, sha, tick, write


def build(folder,out):
    from tiny_story import checked
    check(sys.byteorder=="little")
    for name in ("run.c","stories260K.bin"):
        (out/name).write_bytes(checked(folder/"input",name))
    (out/"native.c").write_bytes((HERE/"native.c").read_bytes())
    execute(["cc","-std=gnu11","-O2","-ffp-contract=off","native.c","-lm","-o","probe"],
            cwd=out,check=True)


def invoke(directory,contexts,d):
    check(d.shape==(172,64) and np.isfinite(d).all() and 0<len(contexts)<=20000)
    packet = [len(contexts)]
    for ids in contexts:
        check(2<=len(ids)<=256 and ids[0]==1 and min(ids)>=0 and max(ids)<512)
        packet.extend([len(ids),*ids])
    data = np.asarray(d.T,dtype="<f4").tobytes()+np.asarray(packet,dtype="<u2").tobytes()
    out = execute(["./probe","stories260K.bin"],cwd=directory,input=data,
                  check=True,capture_output=True).stdout
    scores = np.frombuffer(out,dtype="<f4").astype(float).reshape(len(contexts)+400,512)
    check(np.isfinite(scores).all())
    return scores[:200],scores[200:400],scores[400:]


def replay(directory,model,p,n,ids,u,cases,previous,ref):
    from prefix import BASE
    folds,costs = [],[]
    p = p.subset(p.success)
    for k,(_,params) in enumerate(cases):
        data = p.subset(assignment(n,k)[p.group]==2)
        bits,rev = np.unique(data.x[:,1:BASE],axis=0,return_inverse=True)
        rev = rev.ravel()
        contexts = [[1,*(3+np.flatnonzero(row)).tolist(),258] for row in bits]
        groups = np.unique(np.column_stack((data.group,data.source,data.trial)),
                           axis=0,return_inverse=True)[1].ravel()
        t = tick()
        x,h = zip(*(tuple(z[-1] for z in model.forward(tokens)) for tokens in contexts),strict=True)
        cost = dict(python_cache=(tick()-t).tolist())
        row = dict(unique=len(bits),positions=sum(map(len,contexts)),rows=len(rev),
                   trials=len(set(groups)),arms={})
        for arm,(_,d) in params.items():
            z = model.logits(np.stack(h)+np.stack(x)@d)
            t = tick()
            old,story,native = invoke(directory,contexts,d)
            cost[arm] = (tick()-t).tolist()
            check(np.array_equal(old.argmax(axis=1),ref))
            a = native.argmax(axis=1)
            b = z.argmax(axis=1)
            error = np.max(abs(native-z),axis=1)
            best = np.sort(z,axis=1)
            margin = best[:,-1]-best[:,-2]
            stable = margin>2*error
            check(np.all(stable <= (a==b)))
            truth = np.asarray(ids)[data.y]
            correct = a[rev]==truth
            prev = previous[k]["arms"][arm]["static"]
            check(int(np.sum(b[rev]==truth))==prev["correct"])
            changed = old.argmax(axis=1)!=story.argmax(axis=1)
            row["arms"][arm] = dict(confirmed=int(stable[rev].sum()),
                different=int(np.sum(a[rev]!=b[rev])),distinct_differences=int(np.sum(a!=b)),
                max_error=float(error.max()),min_reference_gap=float(margin.min()),
                min_gap_after_error=float((margin-2*error).min()),
                correct=int(correct.sum()),exact=int(np.sum(np.bincount(groups,weights=~correct)==0)),
                nonaction=int(np.sum(~np.isin(a[rev],ids))),
                changes=[int(changed[:64].sum()),int(changed[64:].sum())])
        folds.append(row)
        costs.append(cost)
        print(k,"complete",flush=True)
    return folds,costs


def main(root,folder):
    settings,calls,model,_ = prepare(root,folder)
    check(settings==json.loads((HERE.parent/"shifts.json").read_bytes()))
    previous = json.loads((HERE.parent/"shifts_eval.json").read_bytes())
    check(previous["selection"]==sha(HERE.parent/"shifts.json"))
    context = [1]
    for _ in range(200):
        context.append(int(model.logits(model.forward(context)[1][-1:]).argmax()))
    output = dict(pins={f:sha(HERE/f) for f in
                  ("PLAN.md","native.c","check_c.py","../shifts.json","../shifts_eval.json")})
    times = dict(compiler=execute(["cc","--version"],capture_output=True,check=True,
                                  text=True).stdout.splitlines()[0])
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        build(folder,directory)
        for dom,call in calls.items():
            print(dom,flush=True)
            output[dom],times[dom] = replay(directory,model,*call,previous[dom],context[1:])
    write(root/"shift_c.json",output)
    write(root/"shift_c_time.json",times)


if __name__=="__main__":
    main(*[Path(s).resolve() for s in sys.argv[1:]])
