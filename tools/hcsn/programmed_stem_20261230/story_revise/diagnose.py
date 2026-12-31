"""Retrospective labeled ceilings; never used to issue answers."""
from pathlib import Path
import sys,json
from collections import Counter
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from transfer import rows,text,previous,score_file,decode,run,h,OPS,Roles,pack,D
from grade_new import answer,state,stats
def lift(values):
    return stats(Counter({k:int((values==s).sum()) for k,s in zip('YX-',[1,-4,0],strict=True)}))
def main(raw,parent,stage,pred):
    assert h(pred.read_bytes())==json.loads((D/'SEALED.json').read_bytes())['sealed']
    reference=json.loads(pred.read_bytes())['events']
    parent_policy=previous(parent)
    daughter=decode(score_file(stage/'dense.f32'))
    changed=list(zip(*np.nonzero(parent_policy!=daughter),strict=True))
    rg=Roles()
    xs=text(raw)
    labels=[answer(x.findtext('Answer','')) for x in rows(raw)]
    groups={}
    work=[];ids=[]
    for i,(b,q) in enumerate(xs):
        c=rg.choose(b,q)
        if not c.pair:continue
        groups.setdefault((c.row,c.col),[]).append(i)
        ids.append(i)
        work.extend([[]]+[[op,*c.pair] for op in OPS[1:]])
    replay=run(work,parent)
    values=np.zeros((len(xs),5),dtype=int)
    for j,i in enumerate(ids):
        for t in range(5):
            y=replay['answers'][5*j+t]
            values[i,t]={'Y':1,'X':-4,'-':0}[state(y,labels[i])]
    result={};edited=[]
    for tag,policy in [('parent',parent_policy),('two',daughter)]:
        total=np.zeros(len(xs),dtype=int)
        for k,v in groups.items():
            total[v]=values[v,policy[k]]
        expected=np.array([{'Y':1,'X':-4,'-':0}[state(a[1],y)] for a,y in zip(reference[tag],labels,strict=True)])
        assert np.array_equal(total,expected)
        result[tag]=lift(total)
    upper=np.zeros(len(xs),int);guarantee=upper.copy()
    bound=0
    for k,v in groups.items():
        a=values[v]
        top=int(np.argmax(a.sum(axis=0)))
        upper[v]=a[:,top]
        viable=(a>=0).all(axis=0)
        guarantee[v]=a[:,viable][:,np.argmax(a[:,viable].sum(0))]
        bound+=int((a==1).sum(axis=0).max())
    for k in changed:
        v=groups.get(k,[])
        a=values[v,parent_policy[k]];b=values[v,daughter[k]]
        delta=b-a
        edited.append(dict(row=int(k[0]),column=int(k[1]),old=OPS[parent_policy[k]],new=OPS[daughter[k]],
          before=lift(a),after=lift(b),delta=int(delta.sum()),unparsed=sum(labels[i] is None for i in v)))
    maxsubset=int(sum(max(0,z['delta']) for z in edited))
    totals={sum(a['delta'] for t,a in enumerate(edited) if mask>>t&1) for mask in range(2**len(edited))}
    assert maxsubset==max(totals) and sum(a['delta'] for a in edited)==result['two']['utility']-result['parent']['utility']
    result.update(by_edit=edited,subset_limit=maxsubset,subsets=2**len(edited),bound_events=len(ids),
        live_addresses=len(groups),labels_known_max_request=lift(values.max(1)),labels_known_max_address=lift(upper),
        labels_known_zero_wrong=lift(guarantee),labels_known_max_correct=bound)
    print(json.dumps(result,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
