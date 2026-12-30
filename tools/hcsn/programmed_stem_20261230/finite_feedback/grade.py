"""Full locked ledger verification. Includes all retained, missed and refused inputs."""
from partial import *

def summary(rows,y,z):
    masks={tag:np.array([k==tag for s,k in rows]) for tag in OBJECT}
    masks['oos']=np.array([k=='oos' for s,k in rows])
    masks['other']=(y==-1)&~masks['oos']
    def report(x):
        by={k:dict(n=int(m.sum()),correct=int((m&(x==y)).sum())) for k,m in masks.items()}
        return dict(groups=by,correct=int((x==y).sum()),positive=int(((x==y)&(y>=0)).sum()),
                    wrong=int(((x!=y)&(x>=0)&(y>=0)).sum()),miss=int(((x<0)&(y>=0)).sum()),
                    oos_false=int((masks['oos']&(x>=0)).sum()),other_false=int((masks['other']&(x>=0)).sum()),
                    by_object=[int(((x==y)&(y==i)).sum()) for i in range(3)])
    return [report(x) for x in z]

def audit(folder):
    staged=json.loads((HERE/'PARTIAL.json').read_bytes())
    demand(staged==partial(folder))
    ret={}
    selected=set(i for a in staged['stages'] for i in a['options'].values())|{0,64}
    for split in ('train','val'):
        lock,z=panel(folder,split)
        rows=source(folder,split)
        y=np.array([OBJECT.get(t,-1) for x,t in rows],dtype='i1')
        results=summary(rows,y,z)
        base=results[0]
        deltas=[r['correct']-base['correct'] for r in results]
        def protect(j):
            r=results[j]
            return dict(net=deltas[j]>0,alarm=r['by_object'][0]>=base['by_object'][0],
                calendar=r['by_object'][1]>=base['by_object'][1],weather=r['by_object'][2]>=base['by_object'][2],
                other=r['other_false']<=base['other_false'],oos=r['oos_false']<=base['oos_false'])
        def profile(stage):
            n=stage['reviewed']
            feedback={i:int(y[i]) for i in lock['order'][:n]}
            rs=[record(z[0],y0,feedback) for y0 in z[1:]]
            demand(digest(rs)==stage['all_records_digest'])
            demand(all(r['minimum']<=d for r,d in zip(rs,deltas[1:],strict=True)))
            return dict(reviewed=n,confidence_misses=sum(r['confidence']>d for r,d in zip(rs,deltas[1:],strict=True)),
                picks={k:dict(candidate=i,net=deltas[i],remainder=deltas[i]-(rs[i-1]['observed_gain'] if i else 0),
                         tests=protect(i),all_tests=all(protect(i).values())) for k,i in stage['options'].items()})
        ret[split]=dict(n=len(rows),disagreements=len(lock['order']),groups={str(i):results[i] for i in sorted(selected)},
             all_deltas=deltas,tests_pass=sum(all(protect(i).values()) for i in range(1,65)),
             uniform_mean_net=sum(deltas[1:])/64,
             stages=[profile(a) for a in staged['stages']] if split=='train' else None)
    final=staged['stages'][-1]['options']['minimum']
    passed=ret['train']['stages'][-1]['picks']['minimum']['all_tests']
    result=final if passed else 0
    receipt=json.loads((HERE/'TRAIN_LOCK.json').read_bytes())
    parent=load()
    if result<64:
        restored=compile_program(parent,fields(),result,Native())
        demand(digest(restored)==receipt['candidates'][result])
    if not passed:
        demand(digest(parent)==staged['first']==receipt['candidates'][result])
    return dict(data=ret,chosen=final,eligible_on_this_ledger=passed,research_pointer=result,
        restored_or_retained_parent=result==0,selected_digest=receipt['candidates'][result],
        production_updated=False,executed=False,authority='DENY_ALL')

if __name__=='__main__':
    print(json.dumps(audit(sys.argv[1]),sort_keys=True,indent=1))
