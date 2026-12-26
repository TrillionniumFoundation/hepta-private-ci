"""Read the pinned network. Cache static attention, without a spatial cutoff."""
from benchmark import *
from scipy.sparse import csr_matrix

def rounded(x,mode):
    if mode=='original':
        return x.copy()
    y=x.astype('<f4')
    if mode=='fp32':
        return y.astype(float)
    assert mode=='bf16'
    u=y.view('<u4')
    v=(u+0x7fff+((u>>16)&1))&np.uint32(0xffff0000)
    return v.view('<f4').astype(float)

def variant(w,mode):
    dtype=mode if mode in ('original','fp32') else 'bf16'
    v={k:rounded(t,dtype) for k,t in w.items()}
    if mode in ('shift','partial'):
        for s,j in [('row',1),('col',2)]:
            coords=np.arange(30,dtype=float)-14.
            v['emb.'+s][:30,j]=rounded(coords,'bf16')
            if mode=='shift':
                v['emb.'+s][:30,3]=rounded(coords**2,'bf16')
    elif mode.startswith('head'):
        v={k:t.copy() for k,t in w.items()}
        j=int(mode[-1])
        v['L0.Wo'][8*j:8*j+8,:]=0.
    elif mode.startswith('adam'):
        from geometry_train import train
        result,_=train(mode)
        for s,j in [('row',1),('col',2)]:
            v['emb.'+s][:30,j]=result[0]
            v['emb.'+s][:30,3]=result[1]
    return v

OFFSETS=((1,0),(0,-1),(0,1),(-1,0))
SYMBOLS='# SGo'

class Cached:
    def __init__(self,w):
        self.w=w
        self.r,self.c=np.divmod(np.arange(900),30)
        self.initial=w['emb.row'][self.r]+w['emb.col'][self.c]
        assert not w['L0.Wo'][:,:4].any() and not w['L0.W2'][:,:4].any()
        assert not w['L0.b2'][:4].any()
        assert not w['L0.Wq'][4:].any() and not w['L0.Wk'][4:].any()
        # Only symbol feature contributing to Q,K is the shared unit.
        assert np.all(w['emb.char'][:4,:4]==w['emb.char'][0,:4])
        h=self.initial+w['emb.char'][0]
        q,k=h@w['L0.Wq'],h@w['L0.Wk']
        self.att=[]
        report=[]
        for i,(dr,dc) in enumerate(OFFSETS):
            block=slice(8*i,8*i+8)
            u=q[:,block]@k[:,block].T/np.sqrt(8.)
            goal=(self.r+dr).clip(0,29)*30+(self.c+dc).clip(0,29)
            own=u[np.arange(900),goal].copy()
            u[np.arange(900),goal]=-np.inf
            margin=own-u.max(1)
            u[np.arange(900),goal]=own
            a=np.exp(u-u.max(1,keepdims=True))
            a/=a.sum(1,keepdims=True)
            self.att.append(csr_matrix(a))
            report.append(dict(unique_correct=int(np.sum(margin>0)),tied_target=int(np.sum(margin==0)),
                   wrong=int(np.sum(margin<0)),ties_any=int(np.sum((u==u.max(1,keepdims=True)).sum(1)>1)),
                   min_margin=float(margin.min()),nonzeros=self.att[-1].nnz))
        self.report=report
    def answer(self,h):
        logits=h@self.w['out.W']+self.w['out.b']
        return ''.join(SYMBOLS[i] for i in logits.argmax(1))
    def solve(self,q,snapshots=()):
        w=self.w
        h=self.initial+w['emb.char'][[SYMBOLS.index(t) for t in q]]
        requested={}
        with np.errstate(over='raise',invalid='raise'):
            for i in range(1,1801):
                v=h@w['L0.Wv']
                attention=np.concatenate([a@v[:,j*8:j*8+8] for j,a in enumerate(self.att)],axis=1)
                u=h+attention@w['L0.Wo']
                nxt=u+np.maximum(u@w['L0.W1']+w['L0.b1'],0.)@w['L0.W2']+w['L0.b2']
                if i in snapshots:
                    requested[i]=self.answer(nxt)
                if np.array_equal(nxt,h):
                    break
                h=nxt
        assert np.isfinite(h).all()
        return self.answer(h),i,requested

def init_variant(root,mode):
    global MODEL,MODE
    _,grid=source(root)
    MODEL=Cached(variant(grid.load(),mode))
    MODE=mode

def solve(q):
    d=distances(q,30)[q.index('S')]
    snapshots=(1,d,2*d) if MODE=='original' else ()
    try:
        a,t,extra=MODEL.solve(q,snapshots)
        return a,t,{k:extra.get(j,a) for k,j in zip(('one','length','twice'),snapshots)},False
    except FloatingPointError:
        return '',0,{},True

def run(root,folder,split,mode,n):
    start=time.perf_counter()
    rows=csv_rows(folder,split)[:24 if split=='train' else 1000]
    _,grid=source(root)
    w=grid.load()
    a=variant(w,mode)
    model=Cached(a)
    bits=lambda w: b''.join(w[k].astype('<f8').tobytes() for k in sorted(w))
    result=dict(n=len(rows),mode=mode,split=split,heads=model.report,weights=digest(bits(a)),
          changed=sum(int(np.count_nonzero(a[k]!=w[k])) for k in a),
          changed_vs_bf16=sum(int(np.count_nonzero(a[k]!=rounded(w[k],'bf16'))) for k in a),
          source=digest(Path(__file__).read_bytes()))
    c=Counter()
    hasher=hashlib.sha256()
    steps=[]
    all_flags=[]
    with ProcessPoolExecutor(n,initializer=init_variant,initargs=(root,mode)) as pool:
        for i,res in enumerate(pool.map(solve,(q for q,_ in rows),chunksize=3)):
            ans,t,extra,error=res
            q,label=rows[i]
            valid,shortest,tie=verify(q,ans,30)[0]
            hasher.update(ans.encode())
            c.update(n=1,valid=int(valid),shortest=int(shortest),tie=int(tie),
                  exact=int(ans==label),numeric_error=int(error),at_cap=int(t==1800))
            all_flags.append(int(shortest))
            for k,u in extra.items():
                c[k]+=int(verify(q,u,30)[0][1])
            steps.append(t)
            if (i+1)%100==0:
                print(split,mode,i+1,dict(c),file=sys.stderr,flush=True)
    result.update(counts=dict(c),output=hasher.hexdigest(),wall=time.perf_counter()-start,
        max_loops=max(steps),avg_loops=sum(steps)/len(steps),shortest_flags=''.join(map(str,all_flags)))
    return result
if __name__=='__main__':
    assert __debug__
    root,folder,split,mode,n=sys.argv[1:]
    print(json.dumps(run(Path(root).resolve(),Path(folder).resolve(),split,mode,int(n)),sort_keys=True))
