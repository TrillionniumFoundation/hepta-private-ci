"""Over-approximate reachable emit masks, then produce constructive counterexamples with text."""
import json,sys,itertools
from collections import Counter
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_edit import collect
from openpi_param import bits,analytic,read
from openpi_model import Model,FLOW,MOVE,run,mark
def require(v):
    if not v:raise ValueError('certificate')
def permitted(k):
    m,v,s,d,t,u,r,p,f,c,q,b=map(bool,bits(k))
    return b and (not m or v)and (not p or (f and not s))and (not u or (not d and (r or t)))
def synthetic():
    yield ['Place the bowl of soup on the table.','Serve the bowl of soup.']
    subjects=('the paper','sugar','the paper bag','a blue cup','the silver coin','the box','water','the red brick','the book','the cards','lemon juice')
    for item in subjects:
        first='Put '+item+' in the bowl.'
        for verb,end in itertools.product(('Place','Get','Keep','Serve','Press','Return','Mix','Wash','Attach','Fold','Add'),(' in the bowl.',' on the table.',' into the folder.',' to a cloth.',' under the sheet.',' with the paper.',' in a basket.',' beside the tile.',' near the wall.','.',' in the red box.')):
            s=verb+' '+item+end
            yield [s]
            yield [first,s]
            yield [first,verb+' it'+end]
    for item,other in itertools.product(subjects[:7],subjects[4:]):
        for act in ('Put','Mix','Get','Take','Place','Keep','Move','Serve','Arrange'):
            yield [act+' '+item+' and '+other+' into a bowl.']
            yield ['Pour water into a bowl.',act+' '+item+' and '+other+'.']
def operation(rows,banks):
    m=Model(banks)
    records={}
    for t,s in enumerate(rows):
        _,ev=m.advance(s)
        for _,idx,y,k,_ in m.trace[-1]:
            require(permitted(k))
            if [idx,y]in ev:records[k]=(t,idx,y)
            elif k not in records:records[k]=(t,idx,y)
    return records
def analyze(root):
    records=json.loads((HERE/'openpi_ports.json').read_bytes())
    banks=read({k:records[k]for k in ['emit','place','link','subject','commit']})
    seen,total=collect(root,banks)
    visible={k for topic,f in seen for k,*_ in f}
    require(all(map(permitted,visible)))
    tables=[analytic(records[n]['assignment']['coefficients'])for n in ('emit','one','two')]
    active=list(range(2048,4096));relax=[k for k in active if permitted(k)]
    mover=FLOW|set('store serve drop set hang stick attach spread apply lay push arrange slide wrap dip'.split())
    require(not mover-MOVE)
    a,b,c=map(np.array,tables)
    old=records['two']['assignment']['coefficients']
    trial=old.copy();trial[5]+=2
    delta=np.array(analytic(trial))
    zones=[(a>0)!=(b>0),(b>0)!=(c>0),(a>0)!=(c>0),(delta>0)!=(c>0)]
    def tally(keys):
        return [len(keys)]+[int(sum(x[k]for k in keys))for x in zones]

    all_seen=set();witness={};n=0
    for s in synthetic():
        n+=1
        ids=operation(s,banks)
        for k in ids:
            all_seen.add(k)
            if k not in visible:
                witness.setdefault(k,s)
    # Explore bounded two-coordinate silent edits. This is diagnostics, never added to the blind arm.
    u=np.array([bits(k)for k in range(4096)])
    v=sorted(visible);held=sorted(witness)
    counts=Counter();chosen=None
    candidates=[]
    for j,i in itertools.combinations(range(12),2):
        for d,e in itertools.product((-8,-6,-4,-2,2,4,6,8),repeat=2):
            counts['two']+=1
            x=c+u[:,j]*d+u[:,i]*e
            changed=(x>0)!=(c>0)
            if changed[v].any():continue
            counts['train_silent']+=1
            if not changed[relax].any():continue
            counts['also_possible']+=1
            busy=[k for k in held if changed[k]]
            if busy:
                counts['observed_synthetic']+=1
                candidates.append((abs(d)+abs(e),j,d,i,e,busy))
    for cost,j,d,i,e,busy in sorted(candidates):
        for k in busy:
            s=witness[k]
            new=old.copy();new[j]+=d;new[i]+=e
            qa,_=run(s,dict(banks,emit=tables[2]))
            qb,_=run(s,dict(banks,emit=analytic(new)))
            if qa['events']!=qb['events']:
                chosen=dict(changed=[[j,d],[i,e]],code=k,text=s,events_prior=qa['events'],events_after=qb['events'])
                break
        if chosen:break
    axis_example=None
    for k in held:
        if not zones[3][k]:continue
        s=witness[k]
        qa,_=run(s,dict(banks,emit=tables[2]))
        qb,_=run(s,dict(banks,emit=analytic(trial)))
        if qa['events']!=qb['events']:
            axis_example=dict(code=k,text=s,events_prior=qa['events'],events_after=qb['events'])
            break
    require(tally(relax)[4]==tally(all_seen)[4]==2 and axis_example is not None)
    examples=[]
    for k in held:
        if not zones[2][k]:continue
        s=witness[k]
        qa,_=run(s,banks);qb,_=run(s,dict(banks,emit=tables[2]))
        if qa['events']!=qb['events']:
            examples.append(dict(code=k,text=s,events_prior=qa['events'],events_after=qb['events']))
    return dict(columns=['support','initial_first','first_final','initial_final','silent_axis'],cube=tally(active),
                possible=tally(relax),train=tally(visible),synthetic=tally(all_seen),cases=n,
                synthetic_outside=tally(held),union=tally(visible|all_seen),two_axis=counts,
                axis_example=axis_example,actual_witness=chosen,uncovered_edit_examples=examples[:3])
if __name__=='__main__':print(json.dumps(analyze(Path(sys.argv[1])),indent=1,sort_keys=True))
