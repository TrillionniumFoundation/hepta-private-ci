"""Low-precision storage probes. Materialize F32 for the original full forward pass."""
from pathlib import Path
from copy import copy
from itertools import combinations
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import star_load as model
from star_front import codes, OUT, UNIT, h, need, wire, bits, SOURCE
from packet_vm import T,U
act=h.m.act

def pack(x,k,mode):
    if mode=='base':
        return x,x.nbytes
    if mode=='f16':
        return x.astype('<f2').astype('<f4'),x.size*2
    need(mode in ('i8','guard','keys'),'mode')
    if mode in ('guard','keys'):
        if k=='input_projection.weight' or k=='blocks.2.drive.bias':
            return x,x.nbytes
        if k=='blocks.1.out.weight':
            v=x.astype('i1')
            n=v.size
            y=v.astype('<f4')
            y[-7:]=x[-7:]
            need(np.array_equal(y,x),'integer payload')
            return y,n+7*x.shape[1]*3
    top=np.max(abs(x),axis=1,keepdims=True) if x.ndim==2 else np.max(abs(x),keepdims=True)
    q=np.where(top==0,np.float32(1.),top/np.float32(127.))
    v=np.rint(x/q)
    need(float(abs(v).max())<=127,'int8')
    y=v.astype('i1').astype('<f4')*q
    n=x.size+q.nbytes
    if mode in ('guard','keys') and k in ('blocks.1.drive.weight','blocks.1.drive.bias'):
        y[:7]=x[:7]
        n+=3*y[:7].size
    if mode=='keys' and k in ('blocks.1.drive.weight','blocks.1.gate.weight','blocks.0.gate.weight'):
        return x.astype('<f2').astype('<f4') if k!='blocks.1.drive.weight' else np.vstack((x[:7],x[7:].astype('<f2').astype('<f4'))),2*x.size+(2*x[:7].size if k=='blocks.1.drive.weight' else 0)
    return y,n

def child(parent,mode):
    obj=copy(parent)
    obj.w={}
    size=0
    for k,x in parent.w.items():
        y,n=pack(x,k,mode)
        need(np.isfinite(y).all() and y.dtype==np.dtype('<f4'),'weights')
        obj.w[k]=y
        size+=n
    return obj,size

def dense(bank,x):
    return h.m.dense_history(bank.w,bank.cfg,x)

def single(bank,x):
    return np.vstack([dense(bank,x[i:i+128,None])[:,0] for i in range(0,len(x),128)])

def digits(values,expect):
    diff=abs(values-expect)
    z=np.rint(values).astype(np.int64)
    return dict(rows=len(z),width=z.shape[1],max_error=float(diff.max()),
                wrong=int((z!=expect).sum()),failed_rows=int((diff>=.25).any(1).sum()),
                changed_rows=int((z!=expect).any(1).sum()),max_index=list(map(int,np.unravel_index(diff.argmax(),diff.shape))))

def panes(bank,truth,fresh):
    proj=bank.w['input_projection.weight'].astype(float)
    old=h.m.codes(2048).astype('<f4')
    null=np.zeros((33,32),dtype='<f4')
    for i,p in enumerate(list(combinations(range(16,31),2))[72:]):
        null[i,list(p)]=-1/np.sqrt(2.)
    small=codes()
    def read(x,cols,unit,expected):
        latent=single(bank,x)
        values=(latent[:,cols].astype(float)-x.astype(float)@proj[cols].T)/unit
        return digits(values,expected)
    cold=read(old[:1017],bank.out,bank.unit,truth)
    inactive=read(old[1017:],bank.out,bank.unit,0)
    new=read(small,OUT,UNIT,fresh)
    newnull=read(null,OUT,UNIT,0)
    return dict(old=cold,old_null=inactive,front=new,front_null=newnull)

def roles(bank,ref=None):
    events=h.m.c.s.act_inputs()
    x=np.asarray([act.event(*v) for v in events])
    target=np.array([int(act.MATRIX[act.ROLES.index(role),:len(f)]@f) for role,f in events])
    ix=np.asarray([act.ROLES.index(role) for role,f in events])
    got=(single(bank,x)@bank.heads.T)[np.arange(len(ix)),ix]
    if ref is None:
        ref=got
    index=np.searchsorted((act.BOOK[1:]+act.BOOK[:-1])/2,got)
    d=abs(act.BOOK[index]-got)
    wrong=index+act.LOW!=target
    unsafe=d>=.45*act.SEP
    return got,dict(n=len(x),changed=bits(got,ref),wrong=int(wrong.sum()),refused=int(unsafe.sum()),
        wrong_and_accepted=int((wrong&~unsafe).sum()),peak_in_gaps=float(np.max(d)/act.SEP))

def stream(bank,ids):
    def run(seq):
        w=np.asarray(seq)
        b=(w[:,:,None]>>np.arange(5))&1
        x=np.zeros((*w.shape,32),dtype='<f4')
        x[:,:,:5]=(2*b-1)/np.sqrt(5)
        out=[]
        step=max(1,384//w.shape[1])
        for i in range(0,len(w),step):
            y=dense(bank,x[i:i+step])
            head=lambda k:y@bank.w['heads.'+k+'.weight'].T+bank.w['heads.'+k+'.bias']
            out.append(np.concatenate((head('MEM'),head('PRED')[:,:,:2]),axis=2))
        z=np.rint(np.vstack(out).astype(float)*U).astype(np.int64)
        margin=z[:,1:,:5]*(2*b[:,:-1]-1)
        return dict(symbols=int(margin.size//5),wrong_bits=int((margin<=0).sum()),
              weak_symbols=int((margin<T).any(2).sum()),nonpositive=int((z[:,1:,5]<=0).sum()),
              cold_leaks=int((z[:,0,5]>=0).sum()),outside=int((abs(z)>=4*U).sum()),margin=int(margin.min()))
    seq=[wire(i) for i in ids]
    for i,x in enumerate(seq):
        x[(i+1)%5]^=31
    return dict(exhaustive_pairs=run([[a,b] for a in range(32) for b in range(32)]),continuous=run([sum(seq,[])+[31]]))

def test(path,ids):
    np.seterr(invalid='raise',over='raise')
    parent=model.bind(path)
    before=parent.digest()
    truth,_,_=h.read(parent)
    small,_=model.read(parent)
    from star_front import view
    target=view(small)
    ref,_=roles(parent)
    out={}
    for mode in ['base','f16','i8','guard','keys']:
        obj,size=child(parent,mode)
        _,scores=roles(obj,ref)
        row=dict(pin=obj.digest(),storage=size,act=scores,panes=panes(obj,truth,target),history=stream(obj,ids))
        row['pass_all']=(not scores['wrong'] and not scores['refused'] and
           all(not p['failed_rows'] for p in row['panes'].values()) and
           all(all(not u[k] for k in ('weak_symbols','nonpositive','cold_leaks','outside')) for u in row['history'].values()))
        out[mode]=row
        print(mode,scores['wrong'],scores['refused'],[v['failed_rows'] for v in row['panes'].values()],row['pass_all'],file=sys.stderr,flush=True)
        del obj
    need(parent.digest()==before,'parent')
    SOURCE.check()
    return out

if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1]),json.load(sys.stdin)['ids']),sort_keys=True))
