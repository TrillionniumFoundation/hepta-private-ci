"""Directly assigned one-event delay using all 28 raw readouts. No digital register in model."""
from pathlib import Path
import numpy as np
import sys,json
from hashlib import sha256
from tools.hcsn.grounded_stem_20261230 import scale_replay as r, massive_cell as m
from tools.hcsn.grounded_stem_20261230.scale_cold import load_manifest
from tools.hcsn.grounded_stem_20261230.scale_visit_dense import dense_history
need=r.require
heads=['MEM','CTRL','PERC','PRED','ACT','LEARN','VERIFY']
regions=['AF','AS','EU','NA','OC','SA']

def model(root,scheme):
    p=r.program_for('0.1B')
    cfg=p.config
    manifest=json.loads(Path(__file__).with_name('scale_results.json').read_bytes())['scales']['0.1B']
    orig,_=load_manifest(root/'0.1B',manifest,p)
    w={k:np.zeros_like(a,subok=False) for k,a in orig.items()}
    need(set(heads)==set(cfg.heads),'heads')
    i=np.arange(28)
    rms=np.sqrt(28/1024+cfg.rms_eps)
    w['input_projection.weight'][i,i]=1
    k='blocks.0.'
    if scheme=='single':
        slope,offset,coef,bias,threshold=.28,.52,.074,.122,.002
    elif scheme=='mirror':
        slope,offset,coef,bias,threshold=2.,0.,.26,0.,.01
    else:
        raise ValueError('scheme')
    # Gate is 0.5. The current-time linear term cancels the direct contribution.
    for j,sign in enumerate(([1] if scheme=='single' else [1,-1])):
        pos=i+28*j
        w[k+'drive.weight'][pos,i]=sign*slope*rms
        w[k+'drive.bias'][pos]=offset
        w[k+'time.bias'][pos]=10.
        w[k+'out.weight'][i+28,pos]=sign/(3*cfg.effective_residual_scale)
    for j,name in enumerate(heads):
        a=np.arange(4)
        b=4*j+a
        w['heads.'+name+'.weight'][a,b]=-coef
        w['heads.'+name+'.weight'][a,b+28]=1.
        w['heads.'+name+'.bias'][:]=-bias
    return p,w,threshold

def apply(p,w,theta,signs):
    n,t,d=signs.shape
    need(d==28 and np.all(np.abs(signs)==1),'binary')
    events=np.zeros((n,t,32),dtype='<f4')
    events[:,:,:28]=signs
    out=[]
    for start in range(0,n,8):
        h=dense_history(w,p.config,events[start:start+8])
        y=np.concatenate([h@w['heads.'+s+'.weight'].T+w['heads.'+s+'.bias'] for s in heads],axis=2)
        out.append(y)
    y=np.concatenate(out)
    need(np.isfinite(y).all(),'finite')
    pred=np.where(abs(y)<=theta,0,np.sign(y)).astype(int)
    expected=np.zeros_like(pred)
    expected[:,1:]=signs[:,:-1]
    report=dict(traces=n,frames=t,known=int(n*(t-1)*d),cold=int(n*d),
        wrong=int((pred[:,1:]!=expected[:,1:]).sum()),cold_errors=int((pred[:,0]!=0).sum()),
        max_initial=float(abs(y[:,0]).max()),min_aligned=float((y[:,1:]*expected[:,1:]).min()),
        raw=sha256(y.tobytes()).hexdigest())
    return pred,report

def pack(rows):
    values=[]
    for _,country,area,money in rows:
        need(len(country)==2 and len(money)==3,'text')
        v=regions.index(area)
        for c in country+money:
            a=ord(c)-65
            need(0<=a<26,'letter')
            v=32*v+a
        values.append(v)
    return 2*((np.array(values,np.int64)[:,None]>>np.arange(28))&1)-1

def unpack(pred):
    need(np.all(abs(pred)==1),'incomplete')
    vals=(pred>0).astype(np.int64)@(1<<np.arange(28))
    out=[]
    for n in vals:
        letters=''.join(chr(65+((int(n)>>s)&31)) for s in (20,15,10,5,0))
        out.append([letters[:2],regions[int(n)>>25],letters[2:]])
    return out

def report(root,doc):
    need(doc['source']==json.loads(Path(__file__).with_name('joint_physical.json').read_bytes())['full'],'origin')
    # All 4096 bit sequences across lanes. Final 20 padding lanes duplicate earlier ones.
    z=2*((np.arange(4116)[:,None]>>np.arange(12))&1)-1
    x=z.reshape(147,28,12).transpose(0,2,1)
    a=pack(doc['rows'])
    packet=np.vstack((a,a[:1]))[None,:,:]
    rng=np.random.default_rng(703)
    live=2*rng.integers(0,2,(3,513,28))-1
    live[0]=1
    live[1,0::2]=1
    live[1,1::2]=-1
    summary={}
    for name in ['single','mirror']:
        p,w,theta=model(root,name)
        pin=m.act.digest(w,p)
        pred,full=apply(p,w,theta,x)
        _,stream=apply(p,w,theta,live)
        q,cards=apply(p,w,theta,packet)
        ok=sum(a==b[1:] for a,b in zip(unpack(q[0,1:]),doc['rows'],strict=True))
        need(ok==23,'card')
        # Resetting each time erases history. A stateless predictor based on the entire
        # present word may exploit cross-lane correlations; compare also identical-current pairs.
        twins=np.ones((2,2,28),int)
        twins[0,0]=-1
        twin_result,_=apply(p,w,theta,twins)
        need(np.array_equal(twin_result[:,1],twins[:,0]),'history')
        words=np.concatenate((twins,twins[:,1:]),axis=1)
        # Only first two frames inspected in this control. Frame 2 is replayed as a first frame.
        blank,_=apply(p,w,theta,words[:,1:])
        need(np.all(blank[:,0]==0),'cold')
        k='blocks.0.drive.weight'
        old=w[k].copy()
        w[k][:]=0
        inactive,control=apply(p,w,theta,twins)
        w[k][:]=old
        need(np.array_equal(inactive[0,1],inactive[1,1]) and m.act.digest(w,p)==pin,'restore')
        summary[name]=dict(pin=pin,nonzero=sum(int(np.count_nonzero(v)) for v in w.values()),
             threshold=theta,all12=full,stream=stream,records=cards,exact_records=ok,
             twins_changed=int((twin_result[0,1]!=twin_result[1,1]).sum()),
             reset_refusal=int((blank[:,0]==0).sum()),ablated=control,restored=True)
        del w
    return summary

if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True))
