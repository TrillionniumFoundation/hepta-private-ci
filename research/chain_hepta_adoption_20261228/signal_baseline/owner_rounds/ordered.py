"""Reference-order normalization. Compare two streaming passes and precomputed ordered units."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from aggregate import (transform,fields,packed,need,digest,np,time,json,features,contribution,decode,
                       reduce_rows,combine,fit,scores,solve)



def advance(buf,x,center):
    # This is a single owner's contiguous range. Only the accumulator is forwarded.
    n,total=fields(buf)
    need(len(total)==9,'accumulator')
    y=x.astype(np.float64).reshape(-1,9)
    if center is not None:
        y=(y-center)**2
    result=np.add.accumulate(np.vstack((total,y)),axis=0,dtype=np.float64)[-1]
    return packed(n+len(y),result)


def ordered_normalization(x,g):
    ids=np.flatnonzero(g[1:]!=g[:-1])+1
    ranges=list(zip([0]+ids.tolist(),ids.tolist()+[len(g)]))
    sizes=[]
    hops=0
    counters=[]
    samples=125*len(g)
    center=None
    for pass_number in range(2):
        buf=packed(0,np.zeros(9))
        for start,end in ranges:
            need(np.all(g[start:end]==g[start]),'participant')
            buf=advance(buf,x[start:end],center)
            sizes.append(len(buf))
        n,v=fields(buf)
        need(n==samples,'window count')
        hops+=len(ranges)
        counters.append(n)
        if not pass_number:
            center=v/n
        else:
            scale=v
    # Accounting includes the first hop with the initial zero accumulator, the
    # return to the coordinator on each pass, plus one mean delivery per owner.
    per_owner=9*8*len(np.unique(g))
    return (samples,center,scale), dict(ranges=len(ranges),serial_owner_steps=hops,
        point_packets=hops+2,forward_bytes=sum(sizes)+2*len(buf),between_bytes=per_owner,
        point_visits=counters)


def ordered_study(x,y,g,folds):
    c=int(y.max())+1
    result=[]
    for i in range(folds):
        start=time.monotonic()
        test=(g-1)//2==i
        val=(g-1)//2==(i+1)%folds
        train=~(test|val)
        owners=sorted(map(int,np.unique(g[train])))
        a=x[train].astype(np.float64)
        u,s=a.mean((0,1)),a.std((0,1))
        summary,traffic=ordered_normalization(x[train],g[train])
        n,mean,ss=summary
        sd=np.sqrt(ss/n)
        original=(np.clip((x-u)/s,-5,5)/5).astype('<f4')
        new=transform(x,summary)
        out=dict(fold=i,people=owners,traffic=traffic,mean_equal=mean.tobytes()==u.tobytes(),
             sd_equal=sd.tobytes()==s.tobytes(),counts=[int(q.sum()) for q in [train,val,test]],
             input_bytes=[int(new[m].nbytes)for m in [train,val,test]],
             changed=[int(np.count_nonzero(new[m]!=original[m]))for m in [train,val,test]],
             reference=digest(original),updated=digest(new),test_input=digest(new[test]),
             prior_mean=digest(u),prior_sd=digest(s),mean=digest(mean),sd=digest(sd))
        packets=[]
        for owner in owners:
            own=g==owner
            view=features(transform(x[own],summary))['spectrum']
            packets.append(contribution(view,y[own],c))
        traffic.update(second=sum(map(len,packets)),down=2*9*8*len(owners))
        raw=features(original)['spectrum']
        ref=scores(raw[val|test],fit(raw,y,train))
        mask=test[val|test]
        gap=float(np.min(np.diff(np.sort(ref,axis=1)[:,-2:],axis=1)))
        head_input=features(new[val|test])['spectrum']
        out.update(margin=gap,orders=[])
        for order in ('serial','reverse','tree'):
            merged=reduce_rows([decode(m,c) for m in packets],combine,order)
            need(merged[0]==train.sum(),'train samples')
            params,residual=solve(merged)
            response=scores(head_input,params)
            pred=response.argmax(1)
            error=float(np.max(abs(response-ref)))
            out['orders'].append(dict(name=order,residual=residual,score_error=error,bounded=2*error<gap,
                different=int((pred!=ref.argmax(1)).sum()),output=digest(pred[mask].astype('<i8')),
                correct_test=int((pred[mask]==y[test]).sum()),correct_validation=int((pred[~mask]==y[val]).sum())))
        out['seconds']=time.monotonic()-start
        result.append(out)
    return result
def from_windows(path,folds):
    arrays=np.load(path,allow_pickle=False)
    x,y,g,k=[arrays[key]for key in ('x','y','g','k')]
    return dict(x=digest(x),y=digest(y),g=digest(g),k=digest(k),numpy=np.__version__,
                records=ordered_study(x,y,g,folds))


if __name__=='__main__':
    import sys
    for name,path,folds in zip(['motion','sports'],sys.argv[1:],[5,4],strict=True):
        result=from_windows(path,folds)
        with open(name+'_ordered.json','x')as fh:json.dump(result,fh,indent=1,sort_keys=True,allow_nan=False)
        print(name,len(result['records']),max(r['different']for d in result['records']for r in d['orders']),
              max(r['score_error']for d in result['records']for r in d['orders']),flush=True)
