"""Exact top-1 reduction over two bounded partitions with a common scale."""
from native import *
import channel
sys.path.insert(0,str(D.parent/'sequence'))
sys.path.insert(0,str(D.parent/'telecom'))
from train import features,np,endpoints,isolate,Corpus,converge,reg,d,invmul,json,Counter
import wire
M=16*Q

def pack(b,j):
    if not (0<=b<=M and 16<=j<=26):raise ValueError('unrepresentable')
    return 0 if b==0 else 1+(b-1)*11+(j-16)

def unpack(code):
    if not 0<=code<=M*11:raise ValueError('unknown code')
    if not code:return 0,16
    b,j=divmod(code-1,11)
    return b+1,j+16

def exchange(a,b,i,j,t):
    # First t bits of b in its 29-bit representation, then a 2-bit response.
    shift=29-t
    low=(b>>shift)<<shift
    high=min(M,low+(1<<shift)-1)
    if high<=a:return i,t+2,0
    if low>a:return j,t+2+4,0
    return (i if a>=b else j),t+2+shift+4,1

def rescale(weight):
    # All 318 intercept/state columns are in [0,1], words in [0,2].
    box=np.r_[np.ones(318,dtype=int),np.full(512,2,dtype=int)]
    for factor in range(1,1000):
        w=np.rint(weight*Q/factor).astype(np.int64)
        lo=box@np.minimum(w,0)
        hi=box@np.maximum(w,0)
        if lo.min()>=-8*Q and hi.max()<=8*Q:
            return factor,w,int(lo.min()),int(hi.max())
    raise ArithmeticError('scale')

def apply(x,w):
    # Unscaled worst accumulator magnitude < 830 * 2Q * 8Q < 2^63.
    assert x.min()>=0 and x.max()<=2*Q and x[:,:318].max()<=Q
    raw=x@w
    return np.sign(raw)*(np.abs(raw)//Q)

def receipt(x,w,scores):
    assert x[61]==Q
    # Bias at column 61 is moved to the wire bias field.
    inp=np.delete(x,61).tolist()
    for start,end in [(0,16),(16,27)]:
        block=w[:,start:end]
        ww=np.delete(block,61,0).T.tolist()+[[0]*len(inp)]*2
        bias=block[61].tolist()+[0,0]
        ident=hashlib.sha256(b'r20-numerical-identity-test').digest()
        raw=wire.evaluate('r20-view-'+str(start),1,ident,inp,ww,bias)
        assert raw['logits_q24']==scores[start:end].tolist() and not raw['abstain']

def check():
    for b in (0,1,2,8*Q,M-1,M):
        for j in range(16,27):
            assert unpack(pack(b,j))==(b,j if b else 16)
    for bad in (-1,M*11+1,2**32-1):
        try:unpack(bad)
        except ValueError:pass
        else:raise AssertionError()
    for t in range(1,30):
        for b in [0,1,(1<<(29-t))-1,8*Q,M-1,M]:
            for a in [0,max(0,b-1),b,min(M,b+1),M]:
                assert exchange(a,b,15,16,t)[0]==(15 if a>=b else 16)
    assert 2**31<1+11*M<2**32

def run(tau,repo,tmp):
    check()
    fn,meta=native(repo,tmp)
    starts=endpoints(tau)
    corpus=Corpus(tau)
    row_count=Counter()
    panels=[]
    traffic=[]
    channel.tests()
    widths=(2,4,6,8,10,12,16,20)
    costs={t:Counter() for t in widths}
    digest=hashlib.sha256()
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr,_,b=converge(corpus,starts,isolate(corpus,starts,tr,te),te)
        for bit in (0,1):
            r=tr[d.X[tr,47]==bit]
            q=te[d.X[te,47]==bit]
            _,feat,test=list(features(r,q,b))[-1]
            w=invmul(reg(feat.T@feat),feat.T@d.Y[r])
            scalar,wi,low,high=rescale(w)
            assert np.max(abs(wi))<=8*Q
            x=np.rint(test*Q).astype(np.int64)
            s=apply(x,wi)
            receipt(x[0],wi,s[0])
            fp=test@w
            assert np.all((test[:,:318]==0)|(test[:,:318]==1))
            assert np.all((test[:,318:]>=0)&(test[:,318:]<=2))
            assert np.max(abs(w-wi*(scalar/Q)))<=0.500001*scalar/Q
            assert abs(wi[318:]).sum(axis=0).max()<=8*Q
            # The tiny extra slack dominates the summation error of the
            # positive feature sum and a double-precision dot product.
            local=(.500001*test.sum(axis=1)+5.001)*(scalar/Q)
            margin=np.diff(np.sort(fp,axis=1)[:,-2:],axis=1).ravel()
            assert np.all(margin>2*local)
            row_count['provable_on_sample']+=int(sum(margin>2*local))
            row_count['uniform_bound']+=int(sum(margin>376*scalar/Q))
            pred=fp.argmax(1)
            quant=s.argmax(1)
            split=[rescale(w[:,:16]),rescale(w[:,16:])]
            wrong=apply(x,np.column_stack([p[1] for p in split])).argmax(1)
            # Computed numerical discrepancy, not a proof on untested inputs.
            diff=float(abs(s*scalar/Q-fp).max())
            row_count['mismatched_units']+=int(sum(wrong!=quant))
            row_count['rounding_changes']+=int(sum(pred!=quant))
            row_count['verified_rows']+=len(q)
            row_count['float_correct']+=int(sum(pred==d.y[q]))
            row_count['correct']+=int(sum(quant==d.y[q]))
            row_count['first_block_only']+=int(sum(s[:,:16].argmax(1)==d.y[q]))
            panels.append(dict(fold=f,branch=bit,scale=scalar,lo=low,hi=high,rows=len(q),
                               min_margin=round(float(margin.min()),12),min_slack=round(float((margin-2*local).min()),12),
                               local_scales=[p[0] for p in split],scaled_error=round(diff,10),
                               weights=hashlib.sha256(wi.astype('<i8').tobytes()).hexdigest()))
            stamp=hashlib.sha256(wi.astype('<i8').tobytes()+x.astype('<i8').tobytes()).digest()
            packets=[]
            traffic.append((stamp,packets))
            for row,ref in zip(s,quant):
                i=int(row[:16].argmax())
                j=int(row[16:].argmax())+16
                a,bj=int(row[i])+8*Q,int(row[j])+8*Q
                packets.append((a,bj,i,j))
                code=pack(bj,j)
                rb,rj=unpack(code)
                action=fn(a,rb,i,rj)
                assert action==ref
                digest.update(code.to_bytes(4,'big'))
                row_count['second_block']+=int(j==ref)
                row_count['ties']+=int(a==bj)
                for t in widths:
                    action,payload,more=exchange(a,bj,i,j,t)
                    assert action==ref
                    coarse=i if (a>>(29-t))>=(bj>>(29-t)) else j
                    costs[t].update(bits=payload,expanded=more,coarse_changes=int(coarse!=ref))
        print(f,file=sys.stderr,flush=True)
    assert row_count['float_correct']==11298 and row_count['verified_rows']==15607
    measured=channel.exchange_all(traffic,fn)
    assert all(z["bits"]==costs[10]["bits"] for z in measured.values())
    return dict(local_processes=measured,native=meta,totals=row_count,panels=panels,widths=costs,packed_hash=digest.hexdigest(),
        fixed_bits=32*row_count['verified_rows'],all_logits_bits=29*11*row_count['verified_rows'])

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as name:
        print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),Path(name)),sort_keys=True,indent=1))
