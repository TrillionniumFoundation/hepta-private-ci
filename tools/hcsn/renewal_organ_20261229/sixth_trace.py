"""Post-seal replay. Trace addresses, decisions and margins without evaluation labels."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import film_sixth as f
from film_ear import check,file
def trace(args):
    seal=HERE/'sixth_seal.json'
    check(file(seal)=='2fa08fa2525108b7156f60bf99135f5349e5b13f08d4de0661f42d9c05755f7b','seal')
    ref=json.loads(seal.read_bytes())
    check(ref['program']==file(Path(f.__file__)),'program')
    data={}
    calls=[]
    orig=f.combine
    bank=f.open_bank
    def context(a,b,labels):
        memory,tags=bank(a,b,labels)
        vals=sorted(set(labels))
        new=[memory['routes'][j].decode('ascii')for j in memory['order']]
        check(tags.tolist()==[1<<vals.index(k) for k in new],'order')
        data['tags']=np.array([vals.index(k)for k in new],dtype='u1')
        data['prior']=np.array([vals.index(labels[j])for j in f.assignment()],dtype='u1')
        data['labels']=np.array(vals,dtype='S8')
        return memory,tags
    def capture(op,ctx,tags,links,prior,n):
        out=orig(op,ctx,tags,links,prior,n)
        calls.append(n)
        if len(calls)>2:
            for k in ('who','role','cost'):
                for prefix,row in (('g%d'%(n//75),out),('g0',prior[1])):
                    data[prefix+'_'+k]=row[k].copy()
        if len(calls)==7:
            E,old,best,idx,vacant=prior
            check(not vacant.any(),'missing')
            data.update(entity=E,ctx=ctx.copy(),links=links,best=best,idx=idx)
        return out
    f.open_bank=context
    f.combine=capture
    try:r=f.infer(*args)
    finally:f.open_bank=bank;f.combine=orig
    check(r['capture']==ref and len(calls)==7,'predictions')
    target=args[-1].parent/'address.npz'
    with target.open('xb')as w:np.savez(w,**data)
    return dict(source=file(Path(__file__)),sealed=r['seal'],predictions=44,trace=file(target),
               size=target.stat().st_size,elapsed=r['elapsed'],calls=calls,
               fields={k:[str(x.dtype),list(x.shape)]for k,x in data.items()},gpu=False)
if __name__=='__main__':
    print(json.dumps(trace(list(map(Path,sys.argv[1:]))),sort_keys=True,indent=1))
