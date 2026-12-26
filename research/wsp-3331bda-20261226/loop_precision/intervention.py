"""Post hoc causality check on the same first four development examples."""
from execution import (Runner,DEFAULT,HERE,Path,digest,GOALS,I,OFFSETS,
                       np,json,csv_rows,sys,verify)
from scipy.sparse import diags


def swap(original,ideal,flag):
    replaced,changed=[],0
    for j,(p,q) in enumerate(zip(original,ideal,strict=True)):
        rows=p.toarray()
        expected=rows[I,GOALS[j]]
        peak=rows.max(axis=1)
        tied=(peak==expected)&((rows==peak[:,None]).sum(axis=1)>1)
        wrong=expected<peak
        apply={'tie':tied,'wrong':wrong,'both':tied|wrong,'all':np.ones(len(I),bool)}[flag]
        changed+=int(apply.sum())
        replaced.append((diags((~apply).astype('f4'))@p+diags(apply.astype('f4'))@q).tocsr())
    return replaced,changed


def first(example,bad,good):
    h=bad.embedded(example)
    for t in range(1,1801):
        a,b=bad.step(h),good.step(h)
        # Shared dynamic inputs. Q/K are cached, never read from the dynamic slots.
        diff=np.flatnonzero(np.any(a[:,7:15]!=b[:,7:15],axis=1))
        if len(diff):
            index=int(diff[0])
            heads=[]
            for j in range(4):
                row=bad.attention[j].getrow(index)
                goal=int(GOALS[j][index])
                if row.nnz==1 and row.indices[0]==goal:
                    continue
                heads.append(dict(head=j,expected=goal,weight=float(row[0,goal]),
                                  nonzeros=int(row.nnz),peak=float(row.max())))
            assert heads
            return dict(step=t,index=index,affected_cells=len(diff),heads=heads,
                        wrong_bits=int(np.count_nonzero(a[index,7:15]!=b[index,7:15])))
        h=a
    raise AssertionError('no effect of attention replacement')


def run(root):
    cases=csv_rows(root,'train')[:4]
    bad=Runner(root,'b_shift')
    good=Runner(root,'b_gauge')
    original=bad.attention
    correct=good.attention
    witnesses=[first(q,bad,good) for q,_ in cases]
    summary={}
    for mode in ('wrong','tie','both','all','reverse'):
        if mode=='reverse':
            network=good
            network.attention=original
            n=3600
        else:
            network=bad
            network.attention,n=swap(original,correct,mode)
        results=[network.solve(q) for q,_ in cases]
        summary[mode]=dict(rows=n,
             exact=sum(int(a==label) for (_,label),(a,_,_) in zip(cases,results,strict=True)),
             shortest=sum(int(verify(q,a,30)[0][1]) for (q,_),(a,_,_) in zip(cases,results,strict=True)),
             loops=[i for _,i,_ in results])
    assert summary['wrong']['rows']==6 and summary['tie']['rows']==520
    return dict(witnesses=witnesses,summary=summary,
                executor=digest((HERE/'execution.py').read_bytes()),
                source=digest((HERE/'intervention.py').read_bytes()))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else DEFAULT),
                     sort_keys=True,indent=2,allow_nan=False))
