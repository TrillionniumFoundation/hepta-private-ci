"""Original 72 public trials only. Regenerate the old baseline hashes before scoring changes."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import compare as c
from ..student_teacher_lift import score as old
from prefix import encoded,root,task_root

s,a,check,HERE=c.s,c.a,c.check,c.f.HERE
g=a.g


def reconstruct(repo):
    models,env,_,_,_=c.p.build(repo)
    prior=json.loads((HERE/"selection.json").read_bytes())
    results=json.loads((HERE/"comparison.json").read_bytes())
    heads={}
    with c.threadpool_limits(limits=1):
        examples,system,_=s.build()
        inputs=c.data(examples,system)
        for name in s.NAMES:
            base=models[name]
            methods=c.methods(system,inputs,base,prior["edits"][name])
            for tag,fn in methods.items():
                value,_=fn()
                check(root(value)==results["results"][name][tag]["model"])
                heads[f"{name}/{tag}"]=value
    return heads,env


def run(repo):
    start=a.tick()
    heads,env=reconstruct(repo)
    episodes,_,test,owners=g.inventory(repo,env[1])
    check(not any(k.truth for k in test.values()))
    original=json.loads((a.HERE/"actions.json").read_bytes())
    check(a.identity()==original["files"])
    checks={m:{str(n):{k:sha256() for k in heads} for n in a.BUDGET} for m in a.MODES}
    actions=[]
    counts=Counter()
    setup=a.elapsed(start)
    stamp=a.tick()
    for source in g.SOURCES:
        for ep in episodes[source]:
            uid=task_root("airline",ep["task_id"])
            if uid not in test:
                continue
            owner=test[uid].owner
            check(owner not in owners)
            cut,_=g.cut(ep["messages"],owner)
            outputs={}
            for mode in a.MODES:
                for n in a.BUDGET:
                    for name in heads:
                        out=a.execute(env,owner,cut,mode=="masked",heads,name,n)
                        outputs[mode,n,name]=out
                        counts.update(profiles=out.profile,details=len(out.used))
                        checks[mode][str(n)][name].update(encoded([len(actions),out.selected,out.used,
                                                                   out.profile,out.limit]))
            actions.append(a.Decision(source,uid,ep["trial"],owner,cut,outputs))
    check(len(actions)==72 and len(set(k.owner for k in actions))==6)
    digests={m:{n:{k:v.hexdigest() for k,v in arm.items()} for n,arm in d.items()} for m,d in checks.items()}
    for mode in a.MODES:
        for n in a.BUDGET:
            for name in s.NAMES:
                check(digests[mode][str(n)][f"{name}/before"]==original["actions"][mode][str(n)][name])
    result=dict(actions=digests,total=len(heads)*len(actions)*len(a.BUDGET)*len(a.MODES),usage=counts,
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                       ("selection.json","comparison.json","old.py","compare.py","structure.py","sparse.py")})
    return result,actions,env,dict(restore=setup,actions=a.elapsed(stamp),total=a.elapsed(start))


def score(repo):
    start=a.tick()
    receipt,actions,env,times=run(repo)
    lock=(HERE/"old_actions.json").read_bytes()
    check(json.loads(encoded(receipt))==json.loads(lock))
    _,_,test,_=g.inventory(repo,env[1],scoring=True)
    result={}
    for mode in a.MODES:
        result[mode]={}
        for n in a.BUDGET:
            records=defaultdict(Counter)
            per_case=defaultdict(Counter)
            by_trial=defaultdict(Counter)
            for action in actions:
                case=test[action.case]
                check(action.owner==case.owner and action.prefix is not None)
                user=env[1].users[action.owner]
                marks={k for k in user.reservations if mode=="visible" and g.host.mentioned(action.prefix.text,k)}
                ids=sorted(user.reservations,key=lambda k:(k not in marks,g.root([g.SALT,k])))
                labels={ids.index(z) for z in case.truth}
                for name in s.NAMES:
                    base=action.outputs[mode,n,f"{name}/before"]
                    initial=set(base.selected)==labels
                    for tag in c.NAMES:
                        key=f"{name}/{tag}"
                        out=action.outputs[mode,n,key]
                        check(out.used==base.used and out.profile==base.profile)
                        value=old.metrics(out,labels,n,bool(marks),False)
                        records[key].update(value)
                        per_case[key,action.case].update(value)
                        by_trial[key].update(changed=int(out.selected!=base.selected),
                                             gained=int(not initial and value["exact"]),
                                             lost=int(initial and not value["exact"]))
            table={}
            for key,record in records.items():
                stem=key.split("/")[0]+"/before"
                delta=[old.units(per_case[key,i])-old.units(per_case[stem,i]) for i in sorted(test)]
                table[key]=dict(**old.summary(record),**by_trial[key],**old.paired(delta))
                check(table[key]["exact"]-records[stem]["exact"]==by_trial[key]["gained"]-by_trial[key]["lost"])
            cols=(*old.COLUMNS,"changed","gained","lost",*old.PAIR)
            result[mode][n]=old.pack(table,cols)
    return dict(source=sha256(lock).hexdigest(),columns=cols,metrics=result),dict(
        replay=times,total=a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==4 and sys.argv[1] in ("choose","score"))
    repo=Path(sys.argv[3])
    if sys.argv[1]=="choose":
        row,_,_,times=run(repo)
    else:
        row,times=score(repo)
    c.p.emit(row,times,Path(sys.argv[2]))
