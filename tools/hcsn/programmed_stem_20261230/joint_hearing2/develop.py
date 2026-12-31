"""Reproduce all pilot choices with the development prompts only."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cases import DEV,REGISTER,enrollment,synth,text,noise
from cochlea import Enhanced,Model
from acoustic import Hearing
from image import restore
from paths import agreement


def totals(found,targets):
    return dict(right=sum(p==t for p,t in zip(found,targets,strict=True)),
                wrong=sum(bool(p) and p!=t for p,t in zip(found,targets,strict=True)),
                refused=sum(not p for p in found))


def tabulate(pred,truth):
    return dict(raw=totals([p for p,_,_ in pred],truth),
                local=totals([p if ok else () for p,ok,_ in pred],truth))


def run(image):
    _,w,l=restore(image)
    E=enrollment()
    old=Hearing(w,l,E)
    enhanced=Enhanced(E)
    truth=DEV*2
    clean=[synth(v,text(t)) for v in REGISTER for t in DEV]
    noisy=[noise(x,6,j+43) for j,x in enumerate(clean)]
    results={}
    for key,clips in [('clean',clean),('white6',noisy)]:
        out={}
        first=[old.analyze(x,True) for x in clips]
        out['v1']={name:tabulate([y[name] for y in first],truth)
                   for name in ('overlay','external','raw')}
        for mode in ('raw','full'):
            out[mode]={}
            for th in (.0005,.003,.01,.03):
                m=Model(E,mode,threshold=th)
                out[mode][str(th)]=tabulate([m.analyze(x) for x in clips],truth)
        rows=[enhanced.analyze(x) for x in clips]
        out['enhanced']={str(k):totals([d.admit(k) for d in rows],truth)
                         for k in (0,.02,.05,.055,.07,.09,.11,.15)}
        out['repeat']=totals([agreement(x,y) for x,y in zip(rows[:12],rows[12:])],DEV)
        results[key]=out
    return results


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
