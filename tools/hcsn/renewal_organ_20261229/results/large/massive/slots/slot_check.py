"""Check the binary-composition certificate using unpacked scalar products, no label data."""
from slot_canonical import *
CAN='7d0e6d234b8d70c6c1848f86a5f2c00a695367eeb6a3898be0a8f3174f7422fe'
SEAL='675a8c566e23841d80b7d8634eda8796109298354db2cca86d538d437fdfb667'
def scalar(H,V,C,r):
    n,d=H.shape
    a,b=r['a'],r['b']
    k=a+b
    def pack(t,i):
        p,q=float(t).as_integer_ratio()
        need((1<<i)%q==0,'exact')
        return p*((1<<i)//q)
    X=[[pack(t,a)for t in row]for row in H]
    Y=[[pack(t,b)for t in row]for row in V]
    guard=n*d*max(abs(v)for row in X for v in row)*max(abs(v)for row in Y for v in row)
    need(guard<2**(k+50)and 4<=k<=900,'range')
    q=1<<(k-4)
    maxerr=0;best=0;witness=None
    for j,y in enumerate(Y):
        E=[sum(u*v for u,v in zip(x,y))-int(z)*q for x,z in zip(X,C[:,j])]
        P=sum(t for t in E if t>0)
        N=-sum(t for t in E if t<0)
        need(P==r['positive'][j]and N==r['negative'][j],'envelope')
        if max(P,N)>best:
            best=max(P,N)
            witness=(j,[int(t>0 if P>N else t<0)for t in E])
        maxerr=max(maxerr,max(abs(t)for t in E))
    bound=F(best,1<<k)+F(guard*(n+d+2),(1<<k)*(2**53-(n+d+2)))
    need(bound==F(r['numerator'],r['denominator'])<F(1,32),'certificate')
    j,bits=witness
    z=np.array(bits)
    actual=abs(float((z@H.astype(float))@V[j].astype(float))-float(z@C[:,j])/16)
    need(actual<=bound,'empirical')
    return dict(checked=n*len(Y),largest=float(F(maxerr,1<<k)),sum_max=float(F(best,1<<k)),
        attained=actual,active=sum(bits),column=j,bound=float(bound))
def examine(A,H,W,V,C,seal,size):
    n=len(A)
    rng=np.random.default_rng(687750912)
    inputs=np.vstack([A,np.eye(512,dtype='i4'),1-np.eye(512,dtype='i4'),
                      np.array([np.zeros(512),np.ones(512)],'i4'),rng.integers(2,size=(8192,512),dtype='i4')])
    truth=inputs@C.astype('i4')
    ref=np.argmax(truth,axis=1)
    m=truth.max(1)
    tied=(truth==m[:,None]).sum(1)>1
    report={}
    for label,B,t in [('old64',W,float),('new64',V,float),('new32',V,np.float32)]:
        y=np.empty(truth.shape,dtype=t)
        for i in range(0,len(inputs),256):
            y[i:i+256]=(inputs[i:i+256].astype(t)@H.astype(t))@B.astype(t).T
        pred=y.argmax(1)
        observed=np.rint(16*y).astype('i4')
        q=observed.argmax(1)
        shape={}
        for name,idx in [('sealed',slice(0,n)),('stress',slice(n,None))]:
            f=pred[idx]!=ref[idx]
            shape[name]=dict(n=len(f),ties=int(tied[idx].sum()),
                raw_change=int(f.sum()),non_tie=int((f&~tied[idx]).sum()),
                changes_below_max=int((truth[idx][np.arange(len(f)),pred[idx]]!=m[idx]).sum()),
                rounded_change=int((q[idx]!=ref[idx]).sum()),logits=int((observed[idx]!=truth[idx]).sum()),
                peak=float(abs(y[idx]-truth[idx]/16).max()))
        if label=='old64':
            need(sha(pred[:n].astype('u1').tobytes())==seal['arms']['dense_'+size],'prior')
        elif label=='new64':need(np.array_equal(observed,truth),'rounding')
        report[label]=shape
    need(sha(ref[:n].astype('u1').tobytes())==seal['arms']['both'],'sealed')
    return report
def run(d,bankdir,storage,patch,child,source_dir,pred):
    info=pinned(child/'slot_canonical.json',CAN)
    seal=pinned(pred/'slot_seal.json',SEAL)
    need(seal['source']==sha((source_dir/'slot_source.json').read_bytes()),'source')
    A,_,_,_=bank(get(source_dir,'x'),'hcsn',storage/'intent_1B.npz')
    need(((A==0)|(A==1)).all() and len(A)==23028,'binary')
    report={}
    for size in SIZES:
        r=info['records'][size]
        H,W,C=original(bankdir,storage,patch,size)
        f=child/r['file']
        need(sha(f.read_bytes())==r['sha256'],'child')
        V=np.load(f,allow_pickle=False)
        need(V.dtype==np.dtype('<f4') and V.shape==W.shape and digest(V)==r['saved'],'loaded')
        cert=scalar(H,V,C,r['certificate'])
        test=examine(A,H,W,V,C,seal,size)
        report[size]=dict(certificate=cert,comparison=test)
        print(size,cert['bound'],test['new64']['sealed']['logits'],flush=True)
    save(d,'slot_check.json',dict(seal=SEAL,pin=CAN,results=report))
