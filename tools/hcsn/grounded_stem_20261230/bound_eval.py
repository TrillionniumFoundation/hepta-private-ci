"""Frozen paired proposal evaluation, aggregate results only. No proposed action is executed."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/"policy.py").is_file() else HERE/"tools/hcsn/grounded_stem_20261230"
sys.path.insert(1,str(BASE))
from bound_action import BoundChild, GroundedChild, RelationChild
from bound_desktop import REVISION, DEV, EVAL, PINS, prepare, references
from policy import Policy, ThetaMemory
from propose_probe import observation

MODELS=(Policy,RelationChild,GroundedChild,BoundChild)
PIN='c42a58f56ea113c8b9ba782ce27fa74db66d31bdd4ac0bca4450d05b5da4b5fb'
OK={'correct_action','correct_reject'}
ALL=('correct_action','wrong_action','missed_action','correct_reject','false_action','exception')


def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(obj):
    return sha256(wire(obj)).hexdigest()


def check(vm):
    manifest=(HERE/'BOUND_ACTION_FROZEN.sha256').read_bytes()
    if sha256(manifest).hexdigest()!=PIN:
        raise ValueError('model lock changed')
    for line in manifest.decode().splitlines():
        pin,name=line.split('  ',1)
        path=(HERE if name in ('bound_action.py','BOUND_ACTION_PROTOCOL.md') else BASE)/name
        if sha256(path.read_bytes()).hexdigest()!=pin:
            raise ValueError('source mismatch '+name)
    for line in (BASE/'hia-vm-sources.sha256').read_text().splitlines():
        pin,name=line.split('  ',1)
        if sha256((vm/name).read_bytes()).hexdigest()!=pin:
            raise ValueError('VM source mismatch '+name)
    import hepta.hia_program
    if Path(hepta.hia_program.__file__).resolve()!=(vm/'hepta/hia_program.py').resolve():
        raise ValueError('unexpected interpreter')


def snapshots(path):
    raw=path.read_bytes()
    return [observation(json.loads(line)) for line in raw.splitlines()],sha256(raw).hexdigest()


def expected(path,pin):
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=pin:
        raise ValueError('changed cases')
    out=[]
    ids=set()
    for line in raw.splitlines():
        case=json.loads(line)
        if case['id'] in ids:
            raise ValueError('duplicate case ID')
        ids.add(case['id'])
        target=case['want']
        item=None if target is None else [*case['nodes'][target[0]][2:4],target[1]]
        out.append((case.get('kind','case'),item))
    return out


def predict(inputs):
    if not inputs or any(set(x)!={'q','nodes','p'} for x in inputs):
        raise ValueError('unsealed observation contract')
    before=digest(inputs)
    kernel=ThetaMemory(backend='hia')
    records={}
    for model in MODELS:
        out=[]
        for item in inputs:
            try:
                a=model('full',kernel).propose(item)
                out.append(None if a is None else [*a.point,a.text])
            except Exception as e:
                out.append({'error':type(e).__name__})
        records[model.__name__]=out
        if digest(inputs)!=before:
            raise ValueError('mutated observations')
    seal=digest([before,records])
    print('sealed',len(inputs),seal,file=sys.stderr,flush=True)
    return records,seal


def hit(pred,target,desktop):
    if pred is None or isinstance(pred,dict) or target is None:
        return False
    if not desktop:
        return pred==target
    left,top,right,bottom=target
    x,y,literal=pred
    return literal is None and left<=x<right and top<=y<bottom


def status(pred,target,desktop):
    if isinstance(pred,dict):
        return 'exception'
    if target is None:
        return 'correct_reject' if pred is None else 'false_action'
    if pred is None:
        return 'missed_action'
    return 'correct_action' if hit(pred,target,desktop) else 'wrong_action'


def changes(now,prior):
    if len(now)!=len(prior):
        raise ValueError('unequal denominators')
    table=Counter((a,b) for a,b in zip(prior,now,strict=True))
    return dict(gained=sum(v for (a,b),v in table.items() if a not in OK and b in OK),
                lost=sum(v for (a,b),v in table.items() if a in OK and b not in OK),
                transitions={a+'->'+b:v for (a,b),v in sorted(table.items())})


def summarize(inputs,records,seal,refs,desktop):
    n=len(inputs)
    if len(refs)!=n or len(records)!=len(MODELS) or any(len(v)!=n for v in records.values()):
        raise ValueError('incomplete denominator')
    if seal!=digest([digest(inputs),records]):
        raise ValueError('predictions changed after sealing')
    outcomes={m:[status(pred,target,desktop) for pred,(_,target) in zip(v,refs,strict=True)]
              for m,v in records.items()}
    def stats(indices):
        counts={}
        for model,labels in outcomes.items():
            c=Counter(labels[i] for i in indices)
            counts[model]=dict(correct=sum(c[k] for k in OK),**{k:c[k] for k in ALL})
        pos=sum(refs[i][1] is not None for i in indices)
        ceiling=sum(any(hit([*node['xy'],None],refs[i][1],True) for node in inputs[i]['nodes'])
                    for i in indices) if desktop else None
        return dict(n=len(indices),present=pos,absent=len(indices)-pos,clickable_centres=ceiling,models=counts)
    result=stats(range(n))
    result.update(inputs=digest(inputs),selection_seal=seal,outcomes=digest(outcomes),
                  per_kind={k:stats([i for i,(t,_) in enumerate(refs) if t==k])
                            for k in sorted({t for t,_ in refs})},
                  paired={m:{b:changes(v,outcomes[b]) for b in ('Policy','RelationChild') if b!=m}
                          for m,v in outcomes.items()})
    return result


def diagnostic(path):
    inputs,source=snapshots(path)
    records,seal=predict(inputs)
    refs=expected(path,source)
    return dict(source=source,**summarize(inputs,records,seal,refs,False))


def desktop(root,download,dev=False):
    inputs,positions,eligible=prepare(root,download,dev)
    records,seal=predict(inputs)
    refs=references(root,positions,dev)
    return dict(revision=REVISION,shard=DEV if dev else EVAL,pins=PINS,eligible=eligible,
                sampled_positions=digest(positions),**summarize(inputs,records,seal,refs,True))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--vm',type=Path,required=True)
    p.add_argument('--root',type=Path,default=Path('.glance'))
    p.add_argument('--download',action='store_true')
    p.add_argument('--desktop',action='store_true')
    p.add_argument('--dev',action='store_true')
    p.add_argument('--cases',type=Path,nargs='+')
    args=p.parse_args()
    check(args.vm)
    if args.desktop:
        report=desktop(args.root,args.download,args.dev)
    elif args.cases:
        report={path.name:diagnostic(path) for path in args.cases}
    else:
        p.error('pass --desktop or --cases')
    print(json.dumps(dict(model_lock=PIN,device_actions=0,results=report),
                     sort_keys=True,indent=2,ensure_ascii=False))
