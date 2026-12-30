"""Counter-specific column constraints for a fixed shortlist and graph. Training only."""
from pathlib import Path
from collections import defaultdict
import sys,time,json,base64,zlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_guard598 import Min,weight,assignment,tagof,load,pick,measure,constraints,setup,first,CUTS,OMIT
from film_third import exact_domain
from film_enroll import roles,N,BASE
from film_ear import mm,Cinema,read,check,dump,file
from ctx598_native import quantize,sha
CACHE='35df097cba92b86a7d041f16364602c917e5949be78ed8497c8dc0b4ae1d5747'
def geometry(q,mode,seq,loo):
    # Keep candidate acceptance and joint ranking separate. Apply a duration
    # residual once, to the entity component, never to the context cost.
    span=q['end'].astype('f8')-q['start']+1.
    length=q['lengths'].astype('f8')
    scale=np.abs(np.log(span/(length+1.))).clip(0.,1.)
    score=q['score'].astype('f8')+1/np.sqrt(length)+.20*scale
    cost=quantize(q[mode][:,:,seq])
    if loo:
        check(len(score)==N,'loo')
        cost[seq,:,np.arange(N)]=OMIT
    return 2*quantize(score),cost
def apply_extra(cost,ids,records):
    # One shared public graph entity index and training column, never a test-row ID.
    seen=defaultdict(list)
    for entity,col,b in records:seen[entity].append((col,b))
    altered=0
    for i,row in enumerate(ids.tolist()):
        for j,entity in enumerate(row):
            if entity in seen:
                for col,b in seen[entity]:
                    cost[i,j,col]+=b
                    altered+=1
    return altered
def local_min(E,D,ids,live,tags,a,b,previous,seen):
    gap=previous['cost'][seen,None,None]-E[seen,:,None]-D[seen,:,a:b]
    gap+=np.arange(E.shape[1])[None,:,None]<previous['who'][seen,None,None]
    allow=(live[seen,:,None]&tags[None,None,a:b])!=0
    penalty=defaultdict(int)
    i,j,k=np.where((gap>0)&allow)
    values=gap[i,j,k]
    for e,t,g in zip(ids[seen[i],j].tolist(),(k+a).tolist(),values.tolist()):
        penalty[e,t]=max(penalty[e,t],g)
    rows=sorted([e,t,g]for (e,t),g in penalty.items())
    check(all(0<=e<43234 and a<=t<b and 0<g<(1<<54)for e,t,g in rows),'ranges')
    return rows
def fit(q,op,labels,truth,mode,local,links,masks):
    order=assignment()
    E,D=geometry(q,mode,order,True)
    cols=np.arange(N)
    z=np.zeros(N,dtype='<i8')
    tags=masks.astype('<i8')
    memory=[]
    logs=[]
    def select(n):
        W=weight(tags,z,cols<n)
        p=pick(op,E,D,links,W)
        ok=measure(p,q,labels,truth,order)
        return p,ok
    old,base=select(BASE)
    for a,b in zip(CUTS,CUTS[1:]):
        seen=order[:a]
        before=select(b)[1]
        if local:
            patches=local_min(E,D,q['ids'],links,tags,a,b,old,seen)
            apply_extra(D,q['ids'],patches)
            memory.extend(patches)
            paid=len(patches)
        else:
            z[a:b]=constraints(E,D,links,tags,a,b,old,seen)
            paid=int((z[a:b]>0).sum())
        after,ok=select(b)
        for k in ('who','role','cost'):
            check(np.array_equal(old[k][seen],after[k][seen]),'regression')
        again=select(a)[0]
        for k in ('who','role','cost','rank'):
            check(np.array_equal(again[k],old[k]),'disable')
        logs.append(dict(anchors=a,protected=int(len(seen)),positive=paid,rollback=N,
              before=base.sum(0).tolist(),after=ok.sum(0).tolist(),
              unprotected=before.sum(0).tolist(),
              changes=[int((~base[:,2]&ok[:,2]).sum()),int((base[:,2]&~ok[:,2]).sum())]))
        old,base=after,ok
    return dict(bias=z.tolist(),extra=sorted(memory)),logs
def train(folder,proj,dictionary,cache,elf,out):
    tic=time.monotonic()
    names,labels,forms,truth,allowed,tag=roles(folder,proj,dictionary)
    q=load(cache,CACHE)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    bits,links=exact_domain(graph,labels,names,q['ids'],allowed)
    check(graph.bank.fingerprint()==graph.start,'unchanged graph')
    op=Min(elf)
    arrays={}
    results={}
    for mode,local,key in [('mixed',True,'spanlocal'),('mixed',False,'spanguard'),('raw',True,'spanraw')]:
        arrays[key],results[key]=fit(q,op,labels,truth,mode,local,links,bits)
    # New cells contain only address and penalty integers.
    snap=dict(schema='hepta.subject.adjust.v1',graph=graph.start,train=CACHE,table=tag,patches=arrays)
    return dict(source=file(Path(__file__)),weights=dump(out,snap),train=CACHE,rows=op.rows,
          pairs=op.rows*N,calls=op.calls,seconds=time.monotonic()-tic,log=results)
if __name__=='__main__':print(json.dumps(train(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
