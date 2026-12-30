"""Synthetic small-shape audit. Imports source definitions only, never a checkpoint."""
import sys,os,json,math,hashlib,ctypes as ct,types,itertools
from pathlib import Path
from fractions import Fraction as Q
os.environ.update(HCSN_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
import numpy as np
F=np.float32
WIDTH=96
DEPTH=4
SCALE='toy'
J=slice(64,73)
def shab(x):return hashlib.sha256(x).hexdigest()
def seal(x):return shab(x.tobytes())
def load(src):
    global m
    src=Path(src).resolve();sys.path.insert(0,str(src))
    import dense_replay as m
    if Path(m.__file__).resolve()!=src/'dense_replay.py':raise ValueError('source')
    # Substitute private toy dimensions without changing the original core_small module.
    m.c=types.SimpleNamespace(SPECS={SCALE:(WIDTH,DEPTH)},CALL_A=m.c.CALL_A,CALL_U=m.c.CALL_U,CALL_W=m.c.CALL_W)
    return {f.name:shab(f.read_bytes()) for f in (src/'dense_replay.py',src/'world_coords.py',
        src.parents[1]/'mq_synapse.py',src.parents[1]/'core_small.py')}
def fixture(kind):
    g=np.random.default_rng(271922)
    p={}
    def layer(name,n,k,amp):
        p[name+'.weight']=g.uniform(-amp,amp,(n,k)).astype('f4')
        p[name+'.bias']=g.uniform(-amp,amp,n).astype('f4')
    layer('input_projection',WIDTH,32,0)
    p['input_projection.weight'][:32]=np.eye(32,dtype='f4')*F(math.sqrt(WIDTH)/8)
    for i in range(DEPTH):
        for name in ('drive','gate','time','out'):
            layer('blocks.%d.%s'%(i,name),WIDTH,WIDTH,.06)
    # Original first 41 chronological rows in a smaller carrier.
    for k,v in m.rows(WIDTH,DEPTH).items():
        if k!='output':p['blocks.0.'+k][:41]=v
    for k in ('weight','bias'):p['blocks.0.out.'+k][J]=0
    for i in range(7):layer('heads.probe%d'%i,3+i,WIDTH,.2)
    if kind=='bounded':
        p['blocks.1.out.weight'][J]*=F(.003)
        p['blocks.1.out.bias'][J]=1
    elif kind in ('zero','tiny','amplify','empty'):
        for i in range(1,DEPTH):
            p[f'blocks.{i}.out.weight'][J]=0
            p[f'blocks.{i}.out.bias'][J]=0
        if kind=='tiny':p['blocks.1.out.bias'][J]=F(2.**-99)
        if kind=='amplify':
            p['blocks.2.drive.weight'][0]=0
            p['blocks.2.drive.bias'][0]=0
            p['blocks.2.drive.weight'][0,64]=F(2.**100)
        if kind!='empty':
            # One old probe reads the endangered output directly. Its tie is observable.
            h=p['heads.probe0.weight']
            h[:]=0;h[:2,64]=[1,-1];p['heads.probe0.bias'][:]=0
    elif kind!='random':raise ValueError(kind)
    return p
def treatment(old,mode,exp=-100):
    p={k:v.copy()for k,v in old.items()}
    for key in ('input_projection','blocks.0.out'):
        for suffix in ('weight','bias'):assert not p[key+'.'+suffix][J].any()
    raw=p['blocks.0.out.weight'][J]
    raw[:]=0;raw[:,:41]=np.ldexp(m.wc.matrix(DEPTH),exp if mode in ('absorb','empty')else 0)
    if mode=='overwrite':
        for i in range(1,DEPTH):
            for name in ('weight','bias'):p[f'blocks.{i}.out.{name}'][J]=0
    if mode in ('masked','absorb','empty'):
        for i in range(1,DEPTH if mode=='empty'else 2):
            for kind in ('time','gate','drive'):p[f'blocks.{i}.{kind}.weight'][:,J]=0
        if mode=='empty':
            for i in range(1,DEPTH):
                for suffix in ('weight','bias'):assert not p[f'blocks.{i}.out.{suffix}'][J].any()
            for name in p:
                if name.startswith('heads.')and name.endswith('.weight'):p[name][:,J]=0
    return p
def mark(x):return x.view('u4')
def delta(x,y):
    return dict(size=int(x.size),bits=int(np.count_nonzero(mark(x)!=mark(y))),
        changed=int(np.count_nonzero(x!=y)),peak=float(abs(x-y).max()))
def trace(p,x):
    n,l=x.shape[:2]
    def linear(k,u):
        return (u.reshape(-1,u.shape[-1])@p[k+'.weight'].T+p[k+'.bias']).reshape(n,l,-1)
    h=linear('input_projection',x)
    rs=F(DEPTH**-.5)
    records=[]
    for i in range(DEPTH):
        k='blocks.%d.'%i
        norm=np.sqrt((h*h).mean(-1,keepdims=True)+F(1e-6))
        v=h*(1/norm)
        drive,clock,gate=[linear(k+site,v)for site in ('drive','time','gate')]
        gate=m.sigmoid(gate)
        b=r=np.full((n,WIDTH),.5,'f4')
        for j in range(l):
            b,r=m.advance(b,r,drive[:,j],clock[:,j])
            gate[:,j]*=6*(b-.375)
        update=rs*linear(k+'out',gate)
        h+=update
        records.append((h.copy(),norm.copy(),update.copy(),b,r))
    h0,heads,carry=m.forward(p,SCALE,x)
    assert seal(h)==seal(h0)
    assert all(seal(t)==seal(u)for i,state in enumerate(carry)for t,u in zip(state,records[i][3:]))
    return records,heads
def tests(x,goal,kind,mode):
    old=fixture(kind)
    new=treatment(old,mode)
    (s,y),(t,z)=trace(old,x),trace(new,x)
    code=t[0][0][:,:,J]
    gain=100 if mode in ('absorb','empty')else 0
    q=np.ldexp(code[:,-1],gain)
    tr=np.ldexp(t[-1][0][:,-1,J],gain)
    # Exact comparisons use float64 to avoid shrinking the absorption threshold to zero.
    v=t[1][2][:,:,J].astype('f8')
    u=code.astype('f8')
    margin=(abs(u)<2**-25*abs(v)) | (u==0)
    with np.errstate(under='ignore'):
        zero=not np.any(code*code)
    records=dict(kind=kind,treatment=mode,
        first_mismatches=int(np.count_nonzero(np.rint(q)!=goal)),first_err=float(abs(q-goal).max()),
        final_mismatches=int(np.count_nonzero(np.rint(tr)!=goal)),
        code_abs=float(abs(u).max()),residual_min=float(abs(v).min()),not_absorbed_bound=int((~margin).sum()),
        square_zero=zero,protected_slots=delta(s[-1][0][:,:,:64],t[-1][0][:,:,:64]),
        layers=[delta(a[0],b[0])for a,b in zip(s,t)],
        norms=[delta(a[1],b[1])['bits']for a,b in zip(s,t)],
        carry=[sum(delta(a[k],b[k])['bits']for k in (3,4))for a,b in zip(s,t)],
        probes={k:dict(**delta(y[k],z[k]),decision_flips=int((y[k].argmax(-1)!=z[k].argmax(-1)).sum()))
                for k in y})
    assert not records['first_mismatches']
    probes=sum(j['bits'] for j in records['probes'].values())
    if kind in ('bounded','random')and mode=='absorb':
        assert margin.all() and zero
        assert not sum(records['norms']+records['carry'])and not probes
        assert all(not p['bits']for p in records['layers'][1:])
    if mode=='empty':
        assert not probes and not records['final_mismatches']
        assert not sum(records['norms']+records['carry'])
    if kind in ('tiny','zero','amplify')and mode=='absorb':assert probes and not margin.all()
    if kind=='amplify':assert records['carry'][2]>0
    if mode=='masked':assert records['norms'][1]>0
    return records
def round_examples():
    fma=ct.CDLL('libm.so.6').fmaf
    fma.argtypes=[ct.c_float]*3;fma.restype=ct.c_float
    exact=lambda t:Q.from_float(float(t))
    examples=[]
    for depth,t,sign in [(24,1.125,-1),(30,1.25,1),(38,1.5,1)]:
        r=F(depth**-.5);v=F(t);tiny=F(sign*2.**-100)
        old=F(r*v);split=F(old+tiny);fused=F(fma(r,v,tiny))
        assert exact(r)*exact(v)*2==exact(old)+exact(fused)
        assert abs(int(mark(old))-int(mark(fused)))==1
        assert old==split and old!=fused and abs(float(tiny))<abs(float(old))*2**-25
        examples.append(dict(depth=depth,r=float(r),v=float(v),sign=sign,old=float(old),
                    split=float(split),fused=float(fused)))
    x=F(2**25)
    split=F(F(1+x)-x)
    alternate=F(F(x-x)+1)
    assert split==0 and alternate==1
    a=np.full(4,F(2**-75))
    with np.errstate(under='ignore'):
        block=F((a.astype('f8')**2).sum())
        separate=(a*a).sum()
    assert block>0 and separate==0
    return dict(fma=examples,nullspace=dict(base=1,helper=float(x),left=float(split),paired=float(alternate)),
         square_sum=dict(separate=float(separate),wide_then_round=float(block)))
def flush(x):
    return np.where(abs(x)<F(2**-126),np.copysign(F(0),x),x).astype('f4')
def sum_projection(X,W,r,shift,ftz,chunk):
    def cut(v):return flush(v)if ftz else v
    A=cut(np.ldexp(W,-shift))
    X=cut(X)
    out=np.zeros((len(X),len(W)),dtype='f4')
    for j in range(0,X.shape[1],chunk):
        sums=np.zeros_like(out)
        for i in range(j,min(X.shape[1],j+chunk)):
            prod=cut(X[:,i,None]*A[None,:,i])
            sums=cut(sums+prod)
        out=cut(out+sums)
    return cut(out*r)
def stress(words):
    results={}
    truth=m.wc.truth(words)
    for w,d in [(1024,24),(2048,30),(2560,38)]:
        h=m.wc.state(words,w,d)
        coeff=m.wc.matrix(d)
        r=F(d**-.5)
        rows=[]
        for shift in (0,80,100,124,126,132,140,149,156):
            with np.errstate(under='ignore'):
                ordinary=sum_projection(h,coeff,r,shift,False,41)
                ftz=sum_projection(h,coeff,r,shift,True,41)
                tiled=sum_projection(h,coeff,r,shift,False,8)
                unpack=lambda x:np.ldexp(x,shift)
                misses=lambda x:int(np.count_nonzero(np.rint(unpack(x))!=truth))
                code=unpack(ordinary)
                rows.append(dict(shift=shift,normal=misses(ordinary),ftz=misses(ftz),tiled=misses(tiled),
                    changed_ftz=delta(ordinary,ftz)['bits'],changed_tile=delta(ordinary,tiled)['bits'],
                    ftz_peak=float(abs(unpack(ftz)-truth).max()),split_peak=float(abs(code-truth).max()),
                    nonzero_squares=int(np.count_nonzero(ordinary*ordinary))))
        assert rows[2]['normal']==rows[2]['ftz']==rows[2]['tiled']==rows[2]['nonzero_squares']==0
        assert rows[-1]['ftz']>0 and rows[0]['changed_tile']>0
        results[d]=dict(count=int(truth.size),n=len(words),sum_l1=float(abs(coeff.astype('f8')).sum(1).max()*r),rows=rows)
    return results
def transport(p,kind):
    # Signed flips, swap of the same rows, or nine rational 3:4:5 rotations.
    # These coordinates have zero initial input projection.
    a=slice(33,42);b=J
    for key in ('weight','bias'):
        assert not p['input_projection.'+key][33:].any()
    def mix(x):
        out=x.copy()
        if kind=='sign':out[a]=-x[a]
        elif kind=='permute':out[a],out[b]=x[b],x[a]
        elif kind=='rotate':
            out[a]=F(.6)*x[a]-F(.8)*x[b]
            out[b]=F(.8)*x[a]+F(.6)*x[b]
        else:raise ValueError(kind)
        return out
    t={k:v.copy()for k,v in p.items()}
    for k,v in t.items():
        if k.startswith('blocks.'):
            _,i,layer,name=k.split('.')
            if layer=='out':t[k]=mix(v)
            elif int(i)>0 and name=='weight':t[k]=mix(v.T).T.copy()
        if k.startswith('heads.')and k.endswith('.weight'):t[k]=mix(v.T).T.copy()
    return t
def equivariance(x):
    p=fixture('bounded')
    old,heads=trace(p,x)
    record={}
    for kind in ('sign','permute','rotate'):
        trace1,new=trace(transport(p,kind),x)
        diff={k:delta(heads[k],new[k])for k in heads}
        norm_delta=[delta(a[1],b[1])['bits']for a,b in zip(old,trace1)]
        carry_delta=[sum(delta(a[j],b[j])['bits']for j in (3,4))for a,b in zip(old,trace1)]
        changes=sum(v['bits']for v in diff.values())
        if kind=='sign':
            assert not changes and not sum(norm_delta+carry_delta)
        if kind=='permute':
            assert seal(old[0][0][:,:,33:42])==seal(trace1[0][0][:,:,J])
        record[kind]=dict(norms=norm_delta,carry=carry_delta,head_changes=changes,
                          head_peak=max(v['peak']for v in diff.values()),
                          first_row_max=float(abs(trace1[0][0][:,:,J]).max()))
    # Exact extension example. Eight-dimensional ambient space not needed to establish the rank criterion.
    gram=np.array([[25,0],[0,25]],dtype='i8')
    rows=np.array([[3,0]],dtype='i8')
    rest=np.array([[4,0],[0,5]],dtype='i8')
    assert np.array_equal(gram-rows.T@rows,rest.T@rest)
    # If old columns must also be preserved verbatim the slack becomes negative.
    assert (gram-gram-rows.T@rows)[0,0]<0
    return record
def main(src):
    sources=load(src)
    gen=np.random.default_rng(410777)
    u=np.concatenate([np.asarray(list(itertools.product([0,1,511,512,1023],repeat=4)),dtype='i8'),
            gen.integers(0,1024,size=(1024,4),dtype='i8')])
    words=u[-128:].copy()
    x=m.seq(words);goal=m.wc.truth(words)
    trials=[('bounded','overwrite'),('bounded','first_only'),('bounded','masked'),
        ('bounded','absorb'),('random','absorb'),('tiny','absorb'),('zero','absorb'),
        ('amplify','absorb'),('empty','empty')]
    return dict(sources=sources,seed=410777,words=seal(u),toy_width=WIDTH,toy_depth=DEPTH,n=len(x),frames=5,
        trials=[tests(x,goal,*v)for v in trials],rounding=round_examples(),transport=equivariance(x),stress=stress(u))
if __name__=='__main__':print(json.dumps(main(sys.argv[1]),sort_keys=True,indent=1))

