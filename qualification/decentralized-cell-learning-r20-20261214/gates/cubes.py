"""Q24 piecewise teacher routing. Sparse decision tree vs materialized ReLU circuits."""
from support import q24,qscore
from model import *
import heapq,argparse,json
BUDGETS=(48,192,768,'exact')

class Cover:
    """Nodes store [bit index of split, left, right, fixed mask, fixed value]."""
    def __init__(self,old):
        self.n=0
        self.nodes=[]
        self.queue=[]
        self.leaves={}
        self.add(np.unique(keys(old)))
    def add(self,data):
        j=len(self.nodes)
        high=np.bitwise_or.reduce(data)
        low=np.bitwise_and.reduce(data)
        free=high^low
        self.nodes.append([0,j,j,int(ALL^free),int(low)])
        self.leaves[j]=(ALL^free,low)
        self.n+=1
        if len(data)<1<<int(free).bit_count():heapq.heappush(self.queue,(-len(data),j,data))
        return j
    def expand(self,limit):
        while self.queue and (limit=='exact' or self.n<limit):
            _,j,data=heapq.heappop(self.queue)
            bits=(data[:,None]&BITS)!=0
            i=int(np.argmin(np.abs(2*bits.sum(0)-len(data))))
            split=bits[:,i]
            assert split.any() and not split.all()
            del self.leaves[j]
            self.n-=1
            L=self.add(data[~split])
            R=self.add(data[split])
            self.nodes[j][:3]=[i,L,R]
        return np.array(list(self.leaves.values()),dtype='u8'),np.array(self.nodes,dtype='u8')
    @staticmethod
    def route(u,nodes):
        labels=keys(u)
        ix=np.zeros(len(u),dtype='u8')
        while True:
            j,L,R,m,v=nodes[ix].T
            next_=np.where((labels&BITS[j])!=0,R,L)
            if np.array_equal(ix,next_):return (labels&m)==v
            ix=next_

def literal(leaves):
    m,v=leaves.T
    a=((v[:,None]&BITS)>0)*2-((m[:,None]&BITS)>0)
    bias=1-np.bitwise_count(v).astype('i8')
    return np.column_stack([a,bias]).T

def neural_match(u,A):
    # Equivalent Q24 gate coefficients A*Q. Binary inputs and bounded sums are exact in float64.
    A=A.astype(float)
    out=[]
    for start in range(0,len(u),384):
        indicator=np.maximum(u[start:start+384]@A,0).sum(1)
        assert ((indicator==0)|(indicator==1)).all()
        out.append(indicator.astype(bool))
    return np.concatenate(out)

def gated(u,z,block):
    a,b=z
    x=u.astype('i8')
    h=np.column_stack([x*Q,np.maximum(x@a,0)])
    M=np.r_[np.full(62,Q),np.maximum(a[:-1],0).sum(0)+a[-1]].clip(min=0)
    assert M.max()<2**31 and (h<=M).all()
    selected=np.maximum(h-block[:,None]*M,0)
    assert int(selected.max())*int(np.abs(b.astype('i8')).sum(0).max())<2**63
    return selected@b

def point_repair(u,old,prior,teacher):
    code=keys(u)
    ordered,first=np.unique(code[old],return_index=True)
    residual=(prior-teacher)[old[first]]
    hi=(residual+Q//2)//Q
    lo=residual-hi*Q
    assert max(abs(hi).max(),abs(lo).max())<2**31
    cells=np.column_stack([np.full(len(ordered),ALL,dtype='u8'),ordered])
    A=literal(cells)
    # Explicit dense Q24 realization on a deterministic sample, exhaustive equivalent sparse evaluation.
    samples=np.unique(np.r_[old[:24],np.arange(min(len(u),24))])
    h=np.maximum(u[samples]@A,0).astype('i8')
    corr=(h*Q)@hi+h@lo
    ids=np.searchsorted(ordered,code).clip(max=len(ordered)-1)
    seen=ordered[ids]==code
    delta=seen[:,None]*(hi[ids]*Q+lo[ids])
    assert np.array_equal(corr,delta[samples])
    assert np.array_equal(teacher+delta,np.where(seen[:,None],prior,teacher))
    return dict(units=len(ordered)*2,parameter_bytes=len(ordered)*2*4*(62+prior.shape[1]),
                sparse_bytes=len(ordered)*8*(1+prior.shape[1]),quantized_delta_sha=sha([hi,lo]))

def hitrow(panel,idx,target,p):
    y=target[idx]
    return dict(hits=int((y==p[idx]).sum()),alarm=int(((p[idx]!=0)&(y==0)).sum()) if panel=='agent' else None)

def split(panel,j):
    x,y,folds,_=cases(panel)
    if panel=='digits':
        out=[]
        for f,parts,te in folds:
            train=np.sort(np.concatenate(parts))
            inc=(y[train]//2==j)
            out.append((f,[train[~inc]]+list(np.array_split(train[inc],5)),te))
        folds=out
    return inputs(x),y,folds

def trial(panel,j,u,y,f,blocks,te):
    old=blocks[0]
    fresh=np.concatenate(blocks[1:])
    rows=np.concatenate(blocks)
    assert not np.intersect1d(keys(u[rows]),keys(u[te])).size
    T=np.eye(y.max()+1)[y]
    start=time.process_time_ns()
    base=q24(direct(u[old],T[old]))
    base_ns=time.process_time_ns()-start
    prior=qscore(u,base)
    init=prior.argmax(1)
    data=dict(fold=f,old=len(old),new=len(fresh),base_ns=base_ns,base_sha=sha(base),
              baseline=hitrow(panel,te,y,init),global_models={},covers={})
    global_models={}
    raw={}
    for name in ('direct96','bp96'):
        start=time.process_time_ns()
        z=q24(fit(name,None,old,fresh,u,T,16 if panel=='agent' else 64))
        cost=time.process_time_ns()-start
        global_models[name]=z
        raw[name]=qscore(u,z)
        p=raw[name].argmax(1)
        data['global_models'][name]=dict(fit_ns=cost,weights=sha(z),old_changes=int((p[old]!=init[old]).sum()),
                    held=hitrow(panel,te,y,p),point=point_repair(u,old,prior,raw[name]))
    t=time.process_time_ns()
    tree=Cover(u[old])
    tree_ns=time.process_time_ns()-t
    previous=np.ones(len(u),bool)
    for width in BUDGETS:
        t=time.process_time_ns()
        cubes,nodes=tree.expand(width)
        tree_ns+=time.process_time_ns()-t
        t=time.process_time_ns()
        mask=tree.route(u,nodes)
        query_ns=time.process_time_ns()-t
        assert mask[old].all() and not ((~previous)&mask).any()
        previous=mask
        t=time.process_time_ns()
        A=literal(cubes)
        dense=neural_match(u,A)
        dense_ns=time.process_time_ns()-t
        assert np.array_equal(mask,dense)
        if width=='exact':assert np.array_equal(mask,np.isin(keys(u),keys(u[old])))
        stats=dict(build_ns=tree_ns,tree_ns=query_ns,dense_ns=dense_ns,nodes=len(nodes),tree_bytes=nodes.nbytes,
                   leaves=len(cubes),new_mask=int(mask[fresh].sum()),test_mask=int(mask[te].sum()),models={})
        for name,z in global_models.items():
            t=time.process_time_ns()
            guarded=gated(u,base,~mask)+gated(u,z,mask)
            select_ns=time.process_time_ns()-t
            assert np.array_equal(guarded,np.where(mask[:,None],prior,raw[name]))
            t=time.process_time_ns()
            sparse=np.empty_like(prior)
            sparse[mask]=qscore(u[mask],base)
            if (~mask).any():sparse[~mask]=qscore(u[~mask],z)
            sparse_ns=time.process_time_ns()-t
            assert np.array_equal(guarded,sparse)
            p=guarded.argmax(1)
            assert np.array_equal(p[old],init[old])
            if width=='exact':assert np.array_equal(guarded[te],raw[name][te])
            stats['models'][name]=dict(**hitrow(panel,te,y,p),new_hits=int((p[fresh]==y[fresh]).sum()),
                old_changes=int((p[old]!=init[old]).sum()),base_teacher_bytes=sum(w.nbytes for w in (*base,*z)),
                dense_choice_ns=select_ns,sparse_choice_ns=sparse_ns,
                novel_held=int(((p[te]==y[te])&(y[te]//2==j)).sum()) if panel=='digits' else None,
                pred_sha=sha([p[te].astype('u1')]))
        data['covers'][str(width)]=stats
    return data

def prune(row):
    if isinstance(row,list):return [prune(z) for z in row]
    if not isinstance(row,dict):return row
    return {k:prune(v) for k,v in row.items() if not k.endswith('_ns')}

def run(panel,single=False):
    all_data={}
    for j in ([4,0,1,2,3] if panel=='digits' else [-1]):
        u,y,folds=split(panel,j)
        output=[]
        for f,b,te in folds:
            output.append(trial(panel,j,u,y,f,b,te))
            print('cubes',panel,j,f,flush=True,file=sys.stderr)
            if single:break
        all_data[str(j)]=output
        if single:break
    return all_data

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('panel',choices=['digits','agent'])
    p.add_argument('--verify',action='store_true')
    p.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    data=run(a.panel,a.smoke)
    if a.verify:
        old=json.loads((HERE/('cubes_'+a.panel+'.json')).read_text())
        assert prune(old)==prune(data)
        print('verified',a.panel)
    else:print(json.dumps(data,sort_keys=True,separators=(',',':')))
