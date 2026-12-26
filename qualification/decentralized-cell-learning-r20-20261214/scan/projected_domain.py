"""Separate post-hoc full-grammar diagnostic of the boundary-focused weight projection."""
from finite import *
from recipe import decode_omp

def review(archive,index):
    p,_,_,_,_,_=load(archive,index)
    files=Files(archive,index)
    source=lines(files.get(SCAN+'tasks.txt'))
    ids={name:i for i,name in enumerate(sorted(source))}
    chosen=json.loads((ROOT/'recipes.json').read_text())
    models={k:decode_omp(p,bytes.fromhex(v)) for k,v in chosen.items() if k.startswith('focused_')}
    summary={name:{} for name in models}
    for where,jump in [('old',False),('new',True)]:
        commands=[name for name in ids if ('jump' in name.split())==jump]
        ds=encode(commands,source,ids)
        x,y=ds['x'],ds['y']
        m=next(iter(models.values())) if jump else p
        for i,H in enumerate(batches(x,m)):
            idx=slice(i*SIZE,i*SIZE+len(H))
            target=y[idx]
            ref=logits(H,m).argmax(2)
            valid=target!=-1
            for name,model in models.items():
                val=logits(H,model)
                pred=val.argmax(2)
                result=summary[name].setdefault(where,dict(rows=0,correct=0,wrong_slots=0))
                wrong=(target!=pred)&valid
                result['rows']+=len(H)
                result['correct']+=int((~wrong.any(1)).sum())
                result['wrong_slots']+=int(wrong.sum())
                if not jump:
                    result['changed_slots']=result.get('changed_slots',0)+int(((pred!=ref)&valid).sum())
                    result['changed_all']=result.get('changed_all',0)+int((pred!=ref).sum())
            if (i+1)%256==0:print(where,(i+1)*SIZE,flush=True,file=sys.stderr)
    return summary

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=options()
    summary=review(a.archive,a.index)
    if a.verify:
        assert summary==json.loads((ROOT/'projected_domain.json').read_text())
        print('verified focused projection full grammar')
    else:print(json.dumps(summary,sort_keys=True,indent=2))
