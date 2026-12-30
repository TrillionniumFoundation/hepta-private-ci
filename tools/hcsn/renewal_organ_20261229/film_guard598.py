"""Training-only write of four immutable generations.
Keep the old leave-one-out decisions and prove componentwise minimal new biases.
"""
from pathlib import Path
from hashlib import sha256
import numpy as np
import base64,sys,time,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from ctx598_native import Min,N,S,INF,quantize,check,weight,sha
BASE=288
def file(p):return sha(p.read_bytes())
ORDER='ADWGYLTRVadwgyltrv'
EVERY=(1<<len(ORDER))-1
OMIT=1<<58
CUTS=(288,366,444,521,598)
def assignment():
    # Hash the physical row number only. Earlier columns always win ties.
    ids=sorted(range(BASE,N),key=lambda i:sha(('enroll-521-v1/'+str(i)).encode()))
    return np.array(list(range(BASE))+ids)
def first(domains):
    return np.asarray([sum(1<<ORDER.index(p)for p in d)for d in domains],dtype='<i8')
def tagof(roles):
    return np.array([1<<ORDER.index(p[0])for p in roles],dtype='<i8')
def load(path,pin):
    check(file(path)==pin,'payload')
    with np.load(path,allow_pickle=False)as z:
        return {k:z[k]for k in z.files}
def setup(queries,domain,view,order,loo):
    s=queries['score']+np.float32(1)/np.sqrt(queries['lengths'])
    cost=quantize(queries[view][:,:,order])
    edge=2*quantize(s)
    live=domain[queries['ids']]
    if loo:
        check(len(s)==N,'loo')
        cost[order,:,np.arange(N)]=OMIT
    return edge,cost,live
def pick(op,edge,cost,live,w,joint=True,optional=False):
    best,idx=op.score(cost,live,w)
    vacant=(best>=OMIT).all(1)
    if vacant.any():
        check(optional,'no legal candidate in protected panel')
        full=np.full_like(live[vacant],(1<<50)-1)
        best[vacant],idx[vacant]=op.score(cost[vacant],full,w)
    rank=np.where(best>=OMIT,INF,edge+(best if joint else 0))
    if vacant.any():rank[vacant]=edge[vacant]
    order=np.argsort(rank,axis=1,kind='stable')
    pos=order[:,0]
    i=np.arange(len(pos))
    check((rank[i,pos]<OMIT).all() and (idx[i,pos]<N).all(),'empty')
    return dict(rank=order,who=pos,role=idx[i,pos],cost=rank[i,pos],fallback=int(vacant.sum()))
def constraints(edge,cost,live,tags,a,b,prior,history):
    # Every old winner is over columns [0,a). Every new column [a,b) loses ties,
    # unless the new entry is on an earlier row of the shortlist.
    E=edge[history]
    template=prior['cost'][history,None,None]
    bestpos=prior['who'][history,None,None]
    order=np.arange(E.shape[1])[None,:,None]
    delta=template-E[:,:,None]-cost[history,:,a:b]+(order<bestpos)
    permitted=(live[history,:,None]&tags[None,None,a:b])!=0
    changes=np.where(permitted,delta,0)
    bias=changes.max(axis=(0,1)).clip(min=0)
    check((bias<1<<54).all(),'penalty limit')
    check((changes<=bias).all(),'upper')
    positive=bias>0
    check(((changes[:,:,positive]>bias[positive]-1).any((0,1))).all(),'lower')
    return bias
def measure(p,items,labels,tid,perm):
    i=np.arange(len(labels))
    entity=items['ids'][i,p['who']]
    decision=perm[p['role']]
    s=entity==tid
    good=np.asarray(labels)[decision]==np.asarray(labels)
    return np.stack((s,good,s&good),axis=1)
def fit(op,items,allowed,labels,truth,mode):
    seq=assignment()
    tags=tagof(labels)[seq]
    edge,cost,live=setup(items,first(allowed),mode,seq,True)
    weights={}
    rows=[]
    bias=np.zeros(N,dtype='<i8')
    free=bias.copy()
    allrows=np.arange(N)
    def compute(bias,n):
        w=weight(tags,bias,allrows<n)
        p=pick(op,edge,cost,live,w)
        status=measure(p,items,labels,truth,seq)
        return p,w,status
    prev,last,ok=compute(bias,BASE)
    weights['parent']=last
    openprior=ok
    for j,(a,b)in enumerate(zip(CUTS,CUTS[1:]),1):
        review=seq[:a]
        incoming=seq[a:b]
        bias[a:b]=constraints(edge,cost,live,tags,a,b,prev,review)
        follow,wguard,good=compute(bias,b)
        for key in ('who','role','cost'):
            check(np.array_equal(follow[key][review],prev[key][review]),'prior violated')
        public,wopen,current=compute(free,b)
        weights['guard'+str(j)]=wguard
        weights['open'+str(j)]=wopen
        # Disable new rows and verify the original decision for every query.
        restored=weight(tags,bias,allrows<a)
        again=pick(op,edge,cost,live,restored)
        for key in ('rank','role','cost'):
            check(np.array_equal(again[key],prev[key]),'rollback')
        def change(s,t,idx):
            x,y=s[idx],t[idx]
            return dict(before=x.sum(0).tolist(),after=y.sum(0).tolist(),
                        plus=(~x&y).sum(0).tolist(),minus=(x&~y).sum(0).tolist())
        rows.append(dict(protected=a,added=b-a,paid=int((bias[a:b]>0).sum()),
              largest=int(bias[a:b].max()),rollback=N,old=change(ok,good,review),
              new=change(ok,good,incoming),all=change(ok,good,seq),
              old_open=change(openprior,current,review),new_open=change(openprior,current,incoming),
              all_open=change(openprior,current,seq)))
        prev,ok,openprior=follow,good,current
    return weights,rows
def assemble(folder,proj,dictionary,data,elf,out,pin):
    from film_enroll import roles,PINS
    from film_predict import dump
    start=time.monotonic()
    names,labels,forms,truth,allowed,tag=roles(folder,proj,dictionary)
    items=load(data,pin)
    op=Min(elf)
    report={}
    banks={}
    for mode in ('mixed','raw'):
        arrays,log=fit(op,items,allowed,labels,truth,mode)
        report[mode]=log
        banks[mode]={k:dict(sha=sha(v.tobytes()),data=base64.b64encode(v.tobytes()).decode())
                        for k,v in arrays.items()}
    manifest=dict(schema='hepta.utterance.masked.v1',source=PINS,scale=S,cuts=CUTS,
               order=assignment().tolist(),route_map=tag,banks=banks)
    return dict(order=sha(assignment().astype('<i8').tobytes()),weights=dump(out,manifest),
        source=file(Path(__file__)),costs=pin,assignment=tag,log=report,
        rows=op.rows,pairs=op.rows*N,calls=op.calls,seconds=time.monotonic()-start)
if __name__=='__main__':print(json.dumps(assemble(*map(Path,sys.argv[1:7]),sys.argv[7]),
                                         separators=(',',':'),sort_keys=True))
