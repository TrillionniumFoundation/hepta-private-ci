"""Refine the entire four-extra-coordinate frontier using only the old training archive."""
from quartet import initialize
from scan import sep
from exact import *
from replay import propose
from rounding import rounding
import time
MASK='97114559d4cb60225d6eeb8e286dbf511a8c406f8fb29d277a59620760deca90'
M=1<<52
def ints(arr):
    den=max(x.denominator for row in arr for x in row)
    assert not den&(den-1)
    return np.asarray([[x.numerator*(den//x.denominator) for x in row] for row in arr],object),den
class ExactBatch:
    def __init__(self,f):
        self.hu,self.hd=ints(f.h)
        self.end=np.zeros_like(f.L,dtype=object)
        self.end[:]=0
        self.high=self.end.copy()
        for i,(x,d) in enumerate(f.terms):
            lo,hi=enclosure(x[3]+d[3])
            self.end[i,4:]=[math.floor(-hi*M),math.floor(lo*M)]
            self.high[i,4:]=[math.ceil(-lo*M),math.ceil(hi*M)]
        self.I,self.C=np.where(f.L&(np.arange(6)!=f.A[:,None]))
        self.T=f.A[self.I]
        self.f=f
        self.terminal=head(f.b)[3]
    def certify(self,model,indices):
        f=self.f
        h=head(model)
        assert h[3]==self.terminal
        qq=h[:3]
        diff=[x-y for x,y in zip(sum([list(r) for r in qq],[]),sum([list(r) for r in f.W[:3]],[]),strict=True)]
        norm=f.squares[1]+sum(v*v for v in diff)
        active=set(j for j,x in enumerate(diff) if x)
        assert active<=set(map(int,indices))
        if norm>1:return
        q,den=ints(qq)
        scale=den*self.hd
        assert scale>=M
        shift=scale.bit_length()-M.bit_length()
        # Python integers only, arithmetic shifts round down, including negatives.
        z=(self.hu@q.T)
        lo=self.end.copy()
        hi=self.high.copy()
        lo[:,1:4]=z>>shift
        hi[:,1:4]=-((-z)>>shift)
        gaps=lo[self.I,self.T]-hi[self.I,self.C]
        floor=int(min(gaps))
        if floor<=(M>>36):return
        assert f.e.norm2(f.parent,model)==norm
        return floor,len(active),float(norm)
def unit(f,b,A,r,loc,mask,new,cert,key):
    S=np.r_[mask,new[list(key)]]
    L=1-b@b
    try:
        v,d=sep(A,r,S,L)
    except (ValueError,AssertionError):return 'retry',None,None
    if v is not None:
        for margin in [2.**-22,2.**-26,2.**-30]:
            try:w,_=sep(A,r,S,L,margin)
            except (ValueError,AssertionError):continue
            if w is not None:
                record=cert.certify(propose(f,w,f.b),S)
                if record:return 'witness',w,record
        return 'retry',None,None
    left={int(i):round(float(d[i])*2**54) for i in np.flatnonzero(d>0)}
    cut=exact_upper(f,left,mask.tolist(),loc,F(1,2**36))
    if cut is None:return 'retry',None,None
    threshold,coeff=cut
    q=[coeff[i] for i in new]
    if sum(q[j] for j in key)>=threshold:return 'retry',None,None
    return 'cut',left,(q,threshold)
def main(base,root,out):
    out.mkdir(mode=0o700)
    start=time.process_time()
    f=Frozen(base)
    world=WorldBank(f)
    rounding(f)
    engine,rows=initialize(f,world,root)
    b,A,r,t,loc,mask,new=costs(f)
    plan=engine.prepare(rows)
    assert plan.certify()['mask_sha256']==MASK
    todo=list(plan.survivors())
    assert len(todo)==8763
    ref=set(todo)
    cert=ExactBatch(f)
    solved=[]
    undecided=[]
    kept=[]
    extra=[]
    # Shuffle deterministically for separation diversity. No outcome beyond TRAIN.
    import random
    random.Random(27122026).shuffle(todo)
    source=sha(Path(__file__).read_bytes())
    step=0
    with (out/'events.jsonl').open('xb') as journal:
        while todo:
            step+=1
            key=todo.pop()
            k,v,x=unit(f,b,A,r,loc,mask,new,cert,key)
            n=0
            if k=='cut':
                q,h=x
                extra.append(x)
                i,j,u,a=key
                assert q[i]+q[j]+q[u]+q[a]<h
                ok=lambda item:sum(q[j] for j in item)>=h
                n=len(todo)+len(undecided)+1
                todo=list(filter(ok,todo))
                undecided=list(filter(ok,undecided))
                n-=len(todo)+len(undecided)
            elif k=='witness':
                solved.append(key)
                kept.append((len(v),*x))
                v=v.tolist()
            else:undecided.append(key)
            journal.write(pack((k,key,v,n)))
            if step%25==0:
                journal.flush()
                print(step,'separators',len(extra),'feasible',len(solved),'pending',len(todo),'retry',len(undecided),'cpu',round(time.process_time()-start,1),flush=True)
    # Independent closing check of each bucket, without the dynamic filtering order.
    for q,h in extra:ref={key for key in ref if sum(q[j] for j in key)>=h}
    assert ref==set(solved)|set(undecided) and len(ref)==len(solved)+len(undecided)
    met=[]
    active=plan
    for i in range(0,len(extra),500):
        chunk=extra[i:i+500]
        if active.certify()['rows']+len(chunk)>1000:
            # Investigate each additional panel independently and intersect.
            break
        active=active.extend(chunk)
        receipt=active.certify()
        receipt.pop('example')
        met.append(receipt)
    if active.certify()['rows']==len(rows)+len(extra):assert set(active.survivors())==ref
    arrival=sorted(len({j for k in solved for j in k}) for _ in [0])
    assert len(kept)>0
    raw=(out/'events.jsonl').read_bytes()
    obj=dict(source=source,original_mask=MASK,records=sha(raw),native=met,primary_rows=len(rows),
       extra_rows=len(extra),confirmed=len(solved),unresolved=len(undecided),reference=math.comb(101,4),
       rejected=math.comb(101,4)-len(ref),scans=step,minimum_gap_units_52=min(x[1] for x in kept),
       actual_q=Counter(x[2] for x in kept),q_positions_available=arrival[0],
       norm_squared_range=[min(x[3] for x in kept),max(x[3] for x in kept)],
       cpu_s=time.process_time()-start,active=False)
    print(dump(out/'supports.json',obj),len(solved),len(undecided),len(extra))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
