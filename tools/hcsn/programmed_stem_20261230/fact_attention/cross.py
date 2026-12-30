"""One-head post-LN Transformer cross-attention over sparse graph rows. CPU only."""
from pathlib import Path
import os,sys,json,time,hashlib,tempfile
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_path'))
from native import Native,pack,sha
from graph import Cell
def load(output,name):
    raw=(output/(name+'.u32')).read_bytes()
    seal=json.loads((D.parent/'fact_path'/'SEAL.json').read_bytes())
    assert sha(raw)==seal['graphs'][name]['digest']
    rows={}
    for a,r,b in np.frombuffer(raw,dtype='<u4').reshape(-1,3).tolist():
        rows[a,r]=rows.get((a,r),())+(b,)
    assert len(rows)==seal['graphs'][name]['rows']
    return rows
def bits(x,b):
    return np.ascontiguousarray((((x[:,None]>>np.arange(b))&1)*2-1).astype('f'))
def bal(x):return np.concatenate((x,-x),axis=1)
def layernorm(x):
    z=x-x.mean(axis=1,keepdims=True)
    return z/np.sqrt((z*z).mean(axis=1,keepdims=True)+np.float32(1e-5))
class Cross:
    # Query [12 address sign bits, 12 property bits, 1, 13 zeroes] with negated copy.
    # KV tokens use the last 13 slots as target address and validity.
    # One null row matches all queries at dot product 23 vs 24 for an exact address.
    def __init__(self,rows,alpha):
        self.alpha=alpha
        e=np.asarray([(a,r,v[0] if len(v)==1 else 0) for (a,r),v in sorted(rows.items())])
        assert 0<e[:,:2].min() and e.max()<4096
        k=np.column_stack((bits(e[:,0],12),bits(e[:,1],12),np.zeros(len(e),'f')))
        value=np.column_stack((bits(e[:,2],12),np.where(e[:,2]>0,1,-1).astype('f')))
        table=np.vstack((np.column_stack((k,value)),np.zeros((1,38),'f')))
        table[-1,24]=23
        table[-1,25:]=-1
        self.source=bal(table)
        eye=np.eye(76,dtype='f')
        self.Wq=eye[:,:25].copy()
        self.Wk=eye[:,:25].copy()
        self.Wv=eye[:,25:38].copy()
        self.Wo=(eye[25:38]-eye[63:76]).copy()
        self.K=(self.source@self.Wk).T.copy()
        self.V=self.source@self.Wv
        # After the first residual, clear query lanes by ReLU(-u)-ReLU(u).
        # Clip each payload lane with relu(u+.5)-relu(u-.5)-.5 .
        x=eye[:,25:38]
        self.W1=np.concatenate((eye,-eye,x,x),axis=1)
        self.b1=np.repeat(np.array([0.,.5,-.5],dtype='f'),[152,13,13])
        self.W2=np.concatenate((-eye,eye,self.Wo,-self.Wo),axis=0)
        self.b2=-.5*self.Wo.sum(axis=0)
        assert all(t.dtype==np.float32 for t in [self.source,self.K,self.V,self.W1,self.b1,self.W2,self.b2])
    def forward(self,a,r):
        first=np.column_stack((bits(a,12),bits(r,12),np.ones(len(a),'f'),np.zeros((len(a),13),'f')))
        x=bal(first)
        logits=((x@self.Wq)@self.K)*np.float32(self.alpha)
        logits-=logits.max(axis=1,keepdims=True)
        np.exp(logits,out=logits)
        logits/=logits.sum(axis=1,keepdims=True)
        y=layernorm(x+(logits@self.V)@self.Wo)
        z=layernorm(y+np.maximum(y@self.W1+self.b1,0)@self.W2+self.b2)
        ids=(z[:,25:37]>0).astype('i')@(1<<np.arange(12))
        return np.where(z[:,37]>0,ids,0),float(np.abs(z[:,25:38]).min())
    def read(self,pairs,batch=256):
        outputs=[]
        margin=1e6
        for k in range(0,len(pairs),batch):
            a,r=pairs[k:k+batch].T
            out,m=self.forward(a,r)
            margin=min(margin,m)
            outputs.append(out)
        return np.concatenate(outputs),margin
    def size(self):
        return {k:v.nbytes for k,v in vars(self).items() if isinstance(v,np.ndarray)}
def evaluate(model,pairs,targets):
    pred,m=model.read(pairs)
    bad=pred!=targets
    return dict(items=len(pred),positive=int(np.count_nonzero(targets)),wrong=int(bad.sum()),
                missed=int(np.sum((pred==0)&(targets!=0))),spurious=int(np.sum((pred!=0)&(targets==0))),
                wrong_payload=int(np.sum((pred!=0)&(targets!=0)&bad)),min_abs_z=m,
                answers=sha(pred.astype('<u4').tobytes()))
def main(output,deps):
    rows=load(output,'combined')
    n=json.loads((D.parent/'fact_path'/'SEAL.json').read_bytes())['lex_size']
    relations=sorted({r for _,r in rows})
    pairs=np.array([(a,r) for a in range(1,n+1) for r in relations],dtype='i')
    table={k:v[0] for k,v in rows.items() if len(v)==1}
    values=np.array([table.get((int(a),int(r)),0) for a,r in pairs],dtype='i')
    assert int((values>0).sum())==len(table)
    with tempfile.TemporaryDirectory() as folder:
        nativ=Native(deps,Path(folder))
        h=Cell(rows,nativ)
        joined=[(int(a),int(r)) for a,r in pairs]
        def sparse():return np.fromiter((h.move(a,r) for a,r in joined),'i',len(pairs))
        def direct():return np.fromiter((table.get(k,0) for k in joined),'i',len(pairs))
        assert np.array_equal(sparse(),values) and np.array_equal(direct(),values)
        summary=dict(rows=len(rows),relations=relations,nodes=n,positives=len(table),
                     sparse_bytes=len(h.snapshot()),keys=len(pairs),identity=sha(values.astype('<u4').tobytes()))
        print('grid',len(pairs),flush=True)
        model=Cross(rows,12.)
        summary['parameters']=model.size()
        summary['grid']=evaluate(model,pairs,values)
        assert summary['grid']['wrong']==0
        print('grid verified',flush=True)
        # Hold shape fixed on this panel. Every stored row and one mirrored address per row.
        select=np.array(list(sorted(rows))+[(1+(a+2281)%n,r) for a,r in sorted(rows)],dtype='i')
        expected=np.array([table.get((int(a),int(r)),0) for a,r in select],dtype='i')
        summary['temperature']={str(k):evaluate(Cross(rows,k),select,expected) for k in [.2,.5,1.,2.,4.,6.,8.,12.]}
        # Timings exclude weight build and language processing, include HIA validation and Python loops.
        fns=dict(sparse=sparse,direct=direct,dense=lambda:model.read(pairs)[0])
        ts={k:[] for k in fns}
        for i in range(3):
            keys=list(fns)
            for key in keys[i:]+keys[:i]:
                t=time.perf_counter_ns()
                pred=fns[key]()
                ts[key].append(time.perf_counter_ns()-t)
                assert np.array_equal(pred,values)
        summary['times_ns']=ts
        summary['calls']=nativ.calls
        return summary
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    summary=main(*[Path(q).resolve() for q in sys.argv[1:]])
    print(json.dumps(summary,sort_keys=True))
