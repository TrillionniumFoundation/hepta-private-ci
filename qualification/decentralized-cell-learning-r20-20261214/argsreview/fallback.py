"""Trace each fallback in the frozen scalar reader. No serialized rows."""
from sources import *
def trace(x,train,y):
    shape=modal([key(y[j])for j in train])
    support=[j for j in train if key(y[j])==shape]
    model=[]
    active=x[support]
    for i,path in enumerate(shape):
        values=[y[j][i][1]for j in support]
        base,order=rules(active,values)
        model.append((path,base,order))
    return model

def check_fallback(tau,folds):
    mask,tefold,pred=folds
    x,groups,y=load(tau);logs=[]
    for f in range(20):
        train=np.flatnonzero(mask[f]);te=np.flatnonzero(tefold==f)
        reference=fit(x,groups,y,train,te,pred)['full']
        row=Counter()
        for t in range(1,len(TOOLS)):
            tr=train[d.y[train]==t]
            if not len(tr):continue
            model=trace(x,tr,y)
            for i in te[pred[te]==t]:
                fallback=absent=user=current=tool=0
                local=set(x[i]);result=[]
                for path,base,order in model:
                    j=next((k for k in order if x[i,k]),None)
                    value=base if j is None else int(x[i,j])
                    if path:
                        if j is None:
                            fallback+=1;absent+=int(value not in local)
                        elif groups[j]==2:tool+=1
                        elif groups[j]==1:user+=1
                        else:current+=1
                    result.append((path,value))
                assert tuple(result)==reference[i]
                good=d.y[i]==pred[i] and tuple(result)==y[i]
                row.update(proposed=1,correct=int(good),empty=int(model[0][0]==()),
                    fallback=int(fallback>0),unsupported=int(absent>0),tool=int(tool>0),
                    prior_user=int(user>0),current=int(current>0),
                    correct_fallback=int(good and fallback>0),
                    correct_unsupported=int(good and absent>0),correct_tool=int(good and tool>0),
                    fallback_leaves=fallback,unsupported_leaves=absent)
        assert len(reference)==row['proposed']
        logs.append(row)
    totals=aggregate(logs)
    assert totals['correct']==3531
    return dict(folds=logs,totals=totals)

if __name__=='__main__':
    root=Path(sys.argv[1])
    print(json.dumps(check_fallback(root,split(root)),sort_keys=True,indent=2))
