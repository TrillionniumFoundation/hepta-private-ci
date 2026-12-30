"""Synthetic prefix tests only, with exact finite-state overlap and native checks."""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median
import sys,time,random,itertools,platform
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_runtime import *

def response(b,thresholds):
    hi,lo=thresholds
    h=6*(b-np.float32(.375))
    return np.where(h>np.float32(6*(hi-F(3,8))),1,np.where(h<np.float32(6*(lo-F(3,8))),2,0))
def advance(core,b,r,v=-32,k=1):
    pre=np.asarray(v,dtype='f4')+np.zeros_like(b)
    for _ in range(k):b,r=core.step(b,r,pre)
    return b,r
def masked(core,b,r,k,v=-32):
    for j in range(int(k.max())):
        u,t=advance(core,b,r,v)
        b,r=np.where(j<k,u,b),np.where(j<k,t,r)
    return b,r
def start(core,n):
    b=r=np.full(n,.5,dtype='f4')
    return advance(core,b,r,k=DELAY)
def op(core,b,r,tag):
    k=np.array(PULSES)[tag]
    v=np.array([-32,32,-1,-32],dtype='f4')[tag]
    return masked(core,b,r,k,v)
def endpoints(core,tests,cut,cap=LIMIT):
    a,n,g,v,neg=np.array(tests,dtype='u8').T
    b,r=start(core,len(a))
    b,r=op(core,b,r,a)
    b,r=masked(core,b,r,n)
    b,r=masked(core,b,r,np.minimum(g,cap))
    b,r=op(core,b,r,np.where(neg,0,v))
    return b,r,response(b,cut)

def gate12(event):
    d,v,n=event
    return (1<<11)|(min(d,127)<<4)|(n<<3)|((1<<(v-1))if v else 0)
def fixed(x):
    # Constant threshold -1, current positive +2, denied -2.
    scores=[2*((x>>i)&1)-2*((x>>3)&1)-1 for i in range(2)]
    return 1 if scores[0]>0 else 2 if scores[1]>0 else 0
def max_hits(g):return sum(max(v.values())for v in g.values())
def stream(a,events,width=2048):
    return np.vstack([a.apply(events[k:k+width])for k in range(0,len(events),width)])
def compare(device,w,events):
    device.reset()
    b0=device.state
    ref=list(integer(events,*w,start=b0))
    matrix=np.array(events,dtype='<u8')
    actual=stream(device,matrix)
    assert np.array_equal(actual,np.array(ref,dtype='<u8'))
    assert np.array_equal(actual[:,2],list(direct(events)))
    device.reset()
    assert np.array_equal(stream(device,matrix,773),actual)
    return actual

def full(core,device,w,cut):
    # Every minimal semantic state, every op and negation, every clipped and several longer gaps.
    states=[(3,0)]+[(o,k)for o in (1,2)for k in range(H+1)]
    gaps=(*range(33),33,63,255,2**64-1)
    tests=[(a,n,g,v,neg)for (a,n),g,v,neg in itertools.product(states,gaps,range(4),range(2))]
    def seq(a,n,g,v,neg):return [RESET,(0,a,0),(n,0,0),(g,v,neg)]
    events=[e for t in tests for e in seq(*t)]
    expected=compare(device,w,events)[3::4,:]
    b,r,y=endpoints(core,tests,cut)
    long=endpoints(core,tests,cut,120)
    assert np.array_equal(y,long[2])and np.array_equal(y,expected[:,2])
    old=[fixed(gate12(t[-3:]))for t in tests]
    cols=defaultdict(Counter)
    for t,z in zip(tests,y):cols[gate12(t[-3:])][int(z)]+=1
    # Minimality independent of head values: wait queries distinguish every age.
    suffix=set()
    for a,n in states:
        seq=[(0,a,0),(n,0,0)]+[(1,0,0)]*(H+1)
        signature=tuple(direct(seq))[1:]
        suffix.add(signature)
    assert len(suffix)==len(states)==35
    return dict(states=len(states),gaps=len(gaps),tested=len(tests),f32_hits=len(tests),q_hits=len(tests),
       max_b_diff=float(np.max(abs(b.astype(float)-expected[:,0]/Q))),
       max_r_diff=float(np.max(abs(r.astype(float)-expected[:,1]/Q))),
       exact_discrete_bits=6,addresses=len(cols),fixed_hits=int((np.array(old)==y).sum()),
       any_current_table=max_hits(cols),past_horizon=float(np.max(abs(b-long[0]))))

def common(core,mq,device,w,cut):
    tests=[];events=[];suffix=defaultdict(Counter)
    for d in range(12):
        for a in (1,2,3):
            seq=[RESET,(0,a,0),(d,0,0),(1,1,1),(1,2,1),(1,3,1),(1,0,0),(1,0,0)]
            # Last five microsteps are idle, last four event masks visible to the 41 rows.
            query=tuple(gate12(e)&1023 for e in seq[-5:-1])
            answer=tuple(direct(seq))[-1]
            suffix[query][answer]+=1
            tests.append((a,d,query,answer))
            events.extend(seq)
    assert len(suffix)==1 and max_hits(suffix)==12
    v=compare(device,w,events)[7::8,2]
    masks=np.array([t[2]for t in tests],dtype='i8')
    labels=np.array([t[3]for t in tests])
    assert np.array_equal(v,labels)
    # At the read boundary initialize original 41 rows exactly as frozen,
    # append the prior response as row 42, then share five real HCSN clocks.
    b,r=start(core,len(tests))
    b,r=op(core,b,r,np.array([t[0]for t in tests]))
    b,r=masked(core,b,r,np.array([t[1]for t in tests]))
    result={}
    for width,layers in ((1024,24),(2048,30),(2560,38)):
        base=mq.rows(width,layers)
        z=mq.seq(masks)
        x=z*np.float32(math.sqrt(width)/8)
        x=x/np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
        drive=x@base['drive.weight'][:,:32].T+base['drive.bias']
        drive=np.concatenate([drive,np.full((*drive.shape[:2],1),-32,dtype='f4')],axis=-1)
        u=np.full((len(b),42),.5,dtype='f4')
        t=u.copy()
        u[:,-1]=b;t[:,-1]=r
        for j in range(5):u,t=core.step(u,t,drive[:,j])
        orig=6*(u[:,:41]-.375)@base['output']*np.float32(layers**-.5)
        check=mq.fast(masks,width,layers)
        assert np.array_equal(np.rint(orig).astype(int),mq.ideal(masks))
        pred=response(u[:,-1],cut)
        assert np.array_equal(pred,labels)
        result[str(width)]=dict(original_shift=float(abs(check-orig).max()),preserved_rounded=len(check),
                                  appended_hits=int((pred==labels).sum()))
    return dict(probes=len(tests),suffix_cap=max_hits(suffix),by_width=result)
def perturb(core,hold,ops,cut):
    # Deliberate changes, no fitted choices.
    cases=[]
    for a,v,k,name in ((1,32,6,'A'),(2,-1,16,'B')):
        for prior in (1,2,3):
            for delay in (0,16,17):
                cases.append((a,v,k,name,prior,delay))
    def bad(amp=0,offset=0,short=0):
        b,r=start(core,len(cases))
        b,r=op(core,b,r,np.array([t[4]for t in cases]))
        k=np.array([max(t[2]-short,1)for t in cases])
        v=np.array([t[1]+amp if t[0]==2 else t[1]for t in cases],dtype='f4')
        b,r=masked(core,b,r,k,v)
        b,r=masked(core,b,r,np.array([t[5]for t in cases]))
        pred=response(b+np.float32(offset),cut)
        errs=[]
        for j,(a,v,k,name,prior,d) in enumerate(cases):
            tgt=a if d<=H else 0
            if pred[j]!=tgt:
                errs.append(dict(before=prior,write=name,delay=d,got=int(pred[j]),target=tgt))
        return dict(errors=len(errs),first=errs[:1])
    changes={str(z):bad(amp=z)for z in (-.25,-.1,-.01,0,.01,.1,.25,.5,1)}
    shift={str(z):bad(offset=z)for z in (-.0001,-.00001,-.000001,0,.000001,.00001,.0001)}
    short={str(z):bad(short=z)for z in (0,1,2,4,8,12,15)}
    assert changes['0']['errors']==0 and changes['1']['errors'] and shift['0.0001']['errors'] and short['15']['errors']
    # Compare quantizations with the same dyadic thresholds and coefficient bank.
    quant={}
    rows=profiles(hold,ops)
    gap=list(range(21))
    samples=[e for a,b,d in itertools.product((1,2,3),(1,2),gap)
               for e in (RESET,(0,a,0),(0,b,0),(d,0,0))]
    gold=list(direct(samples))
    for bits,kbits in ((12,12),(15,15),(16,16),(18,18),(20,20),(24,24),(38,24)):
        S,T=1<<bits,1<<kbits
        coeff=quantize(rows,T)
        hdr=tuple(int(x*S)for x in cut)
        obs=list(integer(samples,hdr,coeff,S,T))
        fail=[i for i,(_,_,p) in enumerate(obs)if p!=gold[i]]
        i=fail[0]if fail else -1
        quant[str(bits)+'_'+str(kbits)]=dict(failed=len(fail),first=(
            dict(ops=samples[i-i%4:i+1],got=obs[i][2],expected=gold[i])if fail else None))
    assert quant['15_15']['failed']>0 and not quant['38_24']['failed']
    return dict(attempts_per_shift=len(cases),drive=changes,offset=shift,shorter=short,
            quant_probes=len(samples),quantized=quant)

def simulation(device,w):
    rng=random.Random(715093)
    g=[0,1,2,3,7,8,12,15,16,17,18,31,32,34,65537,2**64-1]
    rows=[(rng.choice(g),rng.randrange(4),rng.randrange(2))for i in range(65536)]
    obs=compare(device,w,rows)
    a=device.state
    try:device.apply(np.array(((1,1,0),(3,1,2)),dtype='<u8'))
    except ValueError:pass
    else:raise AssertionError('accepted malformed polarity')
    assert device.state==a
    device.reset()
    assert device.query('0 at A\n16 not at B')==1
    assert device.query('1 not clear')==0
    assert device.query('0 at B\n0 clear')==0
    return dict(events=len(rows),sha=sha(obs.tobytes()),bad_rejected=True,seams=[773,2048])

def test(root,so):
    assert __debug__
    core,mq=attach(root)
    hold,pos,neg,ops=init(core)
    cut=cutoffs(hold,ops)
    w=stream_weights(hold,ops)
    cert=proof(root)
    assert cert==json.loads((ROOT/'span_cert.json').read_bytes())
    assert sha(so.read_bytes())==json.loads((ROOT/'span_build.json').read_bytes())['elf']
    device=Span(so,*w)
    counts=full(core,device,w,cut)
    extra=common(core,mq,device,w,cut)
    failures=perturb(core,hold,ops,cut)
    stress=simulation(device,w)
    return dict(exhaustive=counts,extra=extra,failures=failures,stress=stress,
       files={n:sha((ROOT/n).read_bytes())for n in ('span_runtime.py','span_test.py','span_cert.json','span_build.json')})
if __name__=='__main__':
    print(json.dumps(test(*(Path(a).resolve()for a in sys.argv[1:])),sort_keys=True,separators=(',',':')))
