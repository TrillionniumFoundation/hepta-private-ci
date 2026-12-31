"""Directly write a final 60-value bias so raw binary64 argmax obeys the integer tie policy."""
from slot_check import *
def run(d,bankdir,storage,patch,child,source_dir,pred):
    fixed=pinned(child/'slot_canonical.json',CAN)
    seal=pinned(pred/'slot_seal.json',SEAL)
    need(seal['source']==sha((source_dir/'slot_source.json').read_bytes()),'inputs')
    A,_,_,_=bank(get(source_dir,'x'),'hcsn',storage/'intent_1B.npz')
    n=len(A)
    need(n==23028,'size')
    rng=np.random.default_rng(687750912)
    X=np.vstack((A,np.eye(512),1-np.eye(512),np.zeros(512),np.ones(512),rng.integers(2,size=(8192,512),dtype='i4')))
    need(((X==0)|(X==1)).all(),'bit')
    f=d/'slot_bias.npy'
    with f.open('xb')as out:np.save(out,np.array([(59-2*j)/2048 for j in range(60)],'<f4'),allow_pickle=False)
    b=np.load(f,allow_pickle=False)
    need(np.array_equal(b*2048,59-2*np.arange(60)),'dyadic')
    reports={}
    for size in SIZES:
        r=fixed['records'][size]
        H,W,C=original(bankdir,storage,patch,size)
        fp=child/r['file']
        need(sha(fp.read_bytes())==r['sha256'],'child')
        V=np.load(fp,allow_pickle=False)
        cert=r['certificate']
        p=cert['a']+cert['b']
        D=cert['d']
        need(cert['n']==512 and V.shape==(60,D)and 11<=p<=900,'proof')
        err=F(cert['numerator'],cert['denominator'])
        # |x @ C /16| <= 512*2048, 1 covers previous error plus bias.
        total=err+F(512*2048+1,2**53)
        need(total<F(1,2048),'tie')
        logits=X.astype('i4')@C.astype('i4')
        z=logits.argmax(1)
        need(sha(z[:n].astype('u1').tobytes())==seal['arms']['both'],'ref')
        reports[size]=dict(error=float(total),min_gap=float(F(1,1024)-2*total))
        for name,t,M in [('old64',float,W),('stable64',float,V),('trial32',np.float32,V)]:
            y=np.empty(logits.shape,dtype=t)
            for i in range(0,len(X),256):
                y[i:i+256]=(X[i:i+256].astype(t)@H.astype(t))@M.astype(t).T+b.astype(t)
            v=y.argmax(1)
            s=np.partition(y,-2,axis=1)
            gap=s[:,-1]-s[:,-2]
            hits=np.rint(16*y)==logits
            if name=='stable64':need(np.array_equal(z,v)and hits.all()and gap.min()>=float(F(1,1024)-2*total),'raw')
            reports[size][name]={
                key:dict(n=len(gap[idx]),different=int((z[idx]!=v[idx]).sum()),ties=int((gap[idx]==0).sum()),
                        logits=int((~hits[idx]).sum()),min_gap=float(gap[idx].min()))
                for key,idx in [('sealed',slice(n)),('stress',slice(n,None))]}
        print(size,reports[size]['stable64']['sealed'],flush=True)
    save(d,'slot_bias.json',dict(sha256=sha(f.read_bytes()),canonical=CAN,seal=SEAL,results=reports))
