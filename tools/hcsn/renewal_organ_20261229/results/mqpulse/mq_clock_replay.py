"""Synthetic-only reference check. Pass the directory containing the two locked
scripts. This never loads checkpoints, transcripts, masks or private examples.
"""
from pathlib import Path
import os,sys,json,hashlib
from fractions import Fraction as F
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from mq_clock_cert import require,gamma,COST,SPECS
from mq_clock_precision import design

PINS={"mq_synapse.py":"0fdc9e515acfd043ab09ac510059df23e4ae96313dab3024bc6594626d32ff41","core_small.py":"571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1"}

def locked(directory):
    for k,pin in PINS.items():
        require(hashlib.sha256((directory/k).read_bytes()).hexdigest()==pin,'script hash')
    sys.path.insert(0,str(directory))
    global np,syn
    import numpy as np
    import mq_synapse as syn
    require(syn.COST==COST and syn.AMP==32 and syn.BEGIN==368 and syn.END==409,'spec')

def fq(x):return F(float(x))

def grouped(mask):
    # The 10 bits within each event are independent columns in the four clocks.
    return np.stack([sum(((mask[:,j]>>k)&1)<<j for j in range(4)) for k in range(10)],1)

def join(words):
    return [sum(((u>>j)&1)<<k for k,u in enumerate(words)) for j in range(4)]

def read(masks,width,layers,wide):
    p=syn.rows(width,layers)
    seq=syn.seq(masks)
    n=len(seq);w=width if wide else 32
    x=np.zeros((n,5,w),dtype='f4')
    x[:,:,:32]=seq*np.float32(width**.5/8)
    x=x/np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
    drive=x@p['drive.weight'][:,:w].T+p['drive.bias']
    gate=x@p['gate.weight'][:,:w].T+p['gate.bias']
    require((gate>120).all(),'gate')
    b=r=np.full((n,41),.5,dtype='f4')
    for j in range(5):b,r=syn.step(b,r,drive[:,j])
    return np.float32(6)*(b-np.float32(.375))

def bf16(x):
    # Bit-exact round-to-nearest ties-to-even applied once to output weights.
    z=x.astype('<f4').view('<u4')
    return ((z+np.uint32(32767)+((z>>16)&1))&np.uint32(0xffff0000)).view('<f4')

def bounds(response,w,a):
    # Exact rational endpoints conditional on the per-column response table.
    positive=negative=fq(w[-1])*fq(response[0,-1])*fq(a)
    l1=abs(positive);lo=[];hi=[]
    for k,c in enumerate(COST):
        choices=[];absolute=[]
        for s in range(16):
            v=[fq(a)*fq(response[s,k+10*j])*fq(w[k+10*j]) for j in range(4)]
            choices.append(sum(v)-c*s.bit_count())
            absolute.append(sum(map(abs,v)))
        positive+=max(choices);negative+=min(choices)
        hi.append(choices.index(max(choices)));lo.append(choices.index(min(choices)))
        l1+=max(absolute)
    bound=max(abs(positive),abs(negative))+gamma(42)*l1+F(1,10**28)
    return dict(min_exact=str(negative),max_exact=str(positive),range=[float(negative),float(positive)],
                max_abs_terms=float(l1),with_dot=float(bound),low_mask=join(lo),high_mask=join(hi))

def independent(R,w,a,width):
    prod=(R*w).astype('<f4')
    left=np.zeros(len(R),dtype='f4');right=left.copy()
    for j in range(41):
        left+=prod[:,j]
        right+=prod[:,-1-j]
    long=np.zeros((len(R),width),dtype='f4');v=np.zeros(width,dtype='f4')
    long[:,368:409]=R;v[368:409]=w
    return {'left':left*a,'right':right*a,'short':(R@w)*a,'wide':(long@v)*a}

def experiment(width,layers):
    sync=np.array([join([s]*10) for s in range(16)],dtype='i8')
    R=read(sync,width,layers,True)
    require(np.all(R[:,-1]==R[0,-1]),'reference')
    raw=syn.rows(width,layers)['output']
    a=np.float32(layers**-.5)
    versions={'fp32':raw,'bf16_weight':bf16(raw),'fp16_weight':raw.astype('f2').astype('f4')}
    spec=design(width,layers)
    require(spec['scale']==float(a),'scale comparison')
    versions['direct_9bit']=np.array(spec['weights'],dtype='f4')
    taps=syn.pulses()
    for h0 in range(16):
        require(R[h0,-1]==taps[-1],'calibration')
        for j in range(4):
            expected=taps[j] if (h0>>j)&1 else taps[-1]
            require(np.all(R[h0,j*10:j*10+10]==expected),'fixed pulse')
    cert={k:bounds(R,w,a) for k,w in versions.items()}
    require(cert['fp32']['with_dot']<.5,'nominal margin')
    witnesses=[rec[k] for rec in cert.values() for k in ('low_mask','high_mask')]
    random=np.random.default_rng(15487).integers(0,1024,(256,4))
    masks=np.concatenate((sync,np.asarray(witnesses,dtype='i8'),random))
    target=syn.ideal(masks)
    R0=read(masks,width,layers,False);R1=read(masks,width,layers,True)
    h=grouped(masks)
    table=np.stack([R[h[:,j%10],j] for j in range(40)]+[np.full(len(h),R[0,40],dtype='f4')],1)
    out=dict(count=len(masks),table_verified=True,table_disagreements=int((table!=R1).sum()),
             compact_disagreements=int((R0!=R1).sum()),response_classes=np.unique(R1).tolist(),
             scaled_weight_l1=float(abs(raw).sum(dtype='f8')*float(a)))
    for i,(tag,w) in enumerate(versions.items()):
        b=cert[tag]
        mats=independent(R1,w,a,width)
        if tag=='fp32':mats['original_fast']=syn.fast(masks,width,layers)
        b['rounding_errors']={k:int((np.rint(v)!=target).sum()) for k,v in mats.items()}
        b['max_residual']={k:float(abs(v-target).max()) for k,v in mats.items()}
        b['left_right_different']=int((mats['left']!=mats['right']).sum())
        b['left_right_peak']=float(abs(mats['left']-mats['right']).max())
        b['witnesses']=[]
        for ix in (16+2*i,17+2*i):
            words=h[ix]
            val=sum(fq(w[j])*fq(R[words[j%10],j]) for j in range(40))+fq(w[-1])*fq(R[0,40])
            exact=val*fq(a)-int(target[ix])
            key='min_exact' if ix%2==0 else 'max_exact'
            require(exact==F(b[key]),'attainable')
            b['witnesses'].append(dict(mask=masks[ix].tolist(),score=int(target[ix]),values={k:float(v[ix]) for k,v in mats.items()}))
    require(not any(cert['fp32']['rounding_errors'].values()),'fp32 test')
    out['bounds']=cert
    for tag in ('fp16_weight','direct_9bit'):
        require(cert[tag]['with_dot']<.5 and not any(cert[tag]['rounding_errors'].values()),'precision')
    return out

def main(directory):
    locked(directory)
    return dict(source=PINS,platform=np.__version__,table_masks=16,
                results={str(w):experiment(w,l) for w,l in SPECS})
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
