from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_live import *
import process_place_window as adapter
from process_diagnose import TRAIN,score as metric
def run(train,dst):
    parent,p,eng=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    v,info=write(parent,p,eng)
    prior,_=grid(ROOT/'process_readout.json')
    models=dict(online=Gate(parent,p,eng,prior,False),guarded=Gate(parent,p,eng,v,False),
       policy=Gate(parent,p,eng,prior,True),context=Gate(parent,p,eng,v,True),
       selfedit=Tracker(p,eng,variant(parent,63),True),causal=Tracker(p,eng,variant(parent,63),False))
    heads,notes=updated()
    for n,w,h in (('live',LIVE,EXIST),('loc',LOC,PLACE)):
        with (dst/(n+'.json')).open('xb')as f:f.write(frozen(w,h))
    b=train.read_bytes();require(digest(b)==TRAIN)
    refs=[];outputs={};n=0
    host=[[score(w,k)for k in range(4096)]for w in (LIVE,LOC)]
    for row in map(json.loads,b.splitlines()):
        refs.extend(row.pop('states'))
        out={k:m.predict(row)for k,m in models.items()}
        for k,x in [('window','bounded'),('control','own'),('swap','swapped')]:
            out[k]=adapter.predict(row,x)
        for mode,donor,override in (('life','window',None),('isolated',None,None),
            ('other','control',None),('randomized','swap',None),('fixed','window','fixed'),
            ('prior','window','prior'),('lax','window','lax'),('direct','window',None)):
            out[mode]=resolve(p,row,out,heads,True,donor,override)
        out['direct']=resolve(p,row,out,host)
        require(out['life']==out['direct'])
        out['forward']=resolve(p,row,out,heads,False,None)
        # Recompute causal streams without any future sentence or answer arrays.
        for t in range(1,len(row['sentence_texts'])+1):
            cut=dict(row,sentence_texts=row['sentence_texts'][:t])
            past={k:models[k].predict(cut)for k in ('online','causal','guarded')}
            require(resolve(p,cut,past,heads,False,None)==[x[:t+1]for x in out['forward']])
            require(past['guarded']==[x[:t+1]for x in out['guarded']])
            n+=len(row['participants'])
        for k,x in out.items():outputs.setdefault(k,[]).extend(x)
    return dict(train=TRAIN,files={k:digest((ROOT/k).read_bytes())for k in ('process_life.py','process_live.py','process_live_train.py')},
        checked=n,heads=notes,metrics={k:metric(refs,a,outputs['policy'])for k,a in outputs.items()})
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
