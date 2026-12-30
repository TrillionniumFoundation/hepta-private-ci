from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_life import *
import process_place_window as adapter
from process_diagnose import TRAIN,score as metric
def run(train,dst):
    parent,p,eng=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    v,info=write(parent,p,eng)
    prior,_=grid(ROOT/'process_readout.json')
    models=dict(online=Gate(parent,p,eng,prior,False),guarded=Gate(parent,p,eng,v,False),
       policy=Gate(parent,p,eng,prior,True),context=Gate(parent,p,eng,v,True),
       selfedit=Tracker(p,eng,variant(parent,63),True),causal=Tracker(p,eng,variant(parent,63),False))
    heads,notes=tables()
    for n,w,h in (('exist',E,EXIST),('place',L,PLACE)):
        with (dst/(n+'.json')).open('xb')as f:f.write(frozen(w,h))
    b=train.read_bytes();require(digest(b)==TRAIN)
    refs=[];outputs={};n=0
    for row in map(json.loads,b.splitlines()):
        refs.extend(row.pop('states'))
        out={k:m.predict(row)for k,m in models.items()}
        for k,x in [('window','bounded'),('control','own'),('swap','swapped')]:
            out[k]=adapter.predict(row,x)
        for mode,donor,override in (('life','window',None),('isolated',None,None),
            ('other','control',None),('randomized','swap',None),('always','window','live'),
            ('seeded','window','seed'),('unbound','window','raw'),('empty',None,'none')):
            out[mode]=gridlife(p,row,out,heads,True,donor,override)
        out['forward']=gridlife(p,row,out,heads,False,None)
        # Recompute causal streams without any future sentence or answer arrays.
        for t in range(1,len(row['sentence_texts'])+1):
            cut=dict(row,sentence_texts=row['sentence_texts'][:t])
            past={k:models[k].predict(cut)for k in ('online','causal','guarded')}
            require(gridlife(p,cut,past,heads,False,None)==[x[:t+1]for x in out['forward']])
            require(past['guarded']==[x[:t+1]for x in out['guarded']])
            n+=len(row['participants'])
        for k,x in out.items():outputs.setdefault(k,[]).extend(x)
    return dict(train=TRAIN,files={k:digest((ROOT/k).read_bytes())for k in ('process_life.py','process_life_train.py')},
        checked=n,heads=notes,metrics={k:metric(refs,a,outputs['policy'])for k,a in outputs.items()})
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
