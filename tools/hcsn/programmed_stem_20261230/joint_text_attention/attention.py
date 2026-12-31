from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

from books import np,require,sha
import math,base64
F=np.float32
def author():
    q=np.zeros((11,8,3),"<f4")
    k=np.zeros((11,3),"<f4")
    v=np.zeros((11,8),"<f4")
    q[0,:,0]=-2*np.arange(8)
    q[1,:,0]=2
    q[0,:,1]=-1
    q[3:,:,2]=1/128
    k[1,0]=1
    k[2,1]=1
    k[3:,2]=1/8
    v[3:]=np.eye(8)
    return q,k,v

def write():
    q,k,v=author()
    blob=q.tobytes()+k.tobytes()+v.tobytes()
    with (D/"QKV.f32.base64").open("xb") as f:f.write(base64.b64encode(blob)+b"\n")

def read():
    a=np.frombuffer(base64.b64decode((D/"QKV.f32.base64").read_bytes().strip(),validate=True),"<f4")
    result=a[:264].reshape(11,8,3),a[264:297].reshape(11,3),a[297:].reshape(11,8)
    require(all(np.array_equal(v,w) for v,w in zip(result,author())))
    return result

def expand(words):
    rows,T=words.shape
    out=np.zeros((8,rows,T),dtype="<u8")
    for j in range(8):out[j,:,j:]=words[:,j:]&np.uint64((1<<(8+8*j))-1)
    return out.reshape(8,-1)

def qkv(x,weights,*,offset=0,window=None,dtype=F,content=1/16,keep=32):
    # Literal projection and batched matrix attention. No use of labels.
    r,T=x.shape;require(x.dtype==np.uint8 and 8<=T<=64)
    p=np.arange(T,dtype=dtype)+dtype(offset)
    Q,K,V=[a.astype(dtype) for a in weights]
    Q[3:,:,2]*=dtype(16*content)
    target=np.arange(T)[:,None]-np.arange(8)
    past=np.arange(T)[:,None]-np.arange(T)[None,:]
    invalid=(past<0)
    if window is not None:
        require(window>=8)
        invalid|=past>=window
    pos=np.arange(8)
    valid=target>=0
    output=np.empty((r,T),dtype="<u8")
    smallest=1.;worst=1.;peak=0
    for lo in range(0,r,keep):
        batch=x[lo:lo+keep]
        a=np.empty((len(batch),T,11),dtype=dtype)
        a[:,:,0]=1
        a[:,:,1]=p
        a[:,:,2]=p*p
        a[:,:,3:]=2*np.unpackbits(batch[:,:,None],axis=2,bitorder="little").astype(dtype)-1
        q=(a@Q.reshape(11,24)).reshape(len(batch),T,8,3).transpose(0,2,1,3)
        k=a@K; v=a@V
        logits=q@k[:,None].transpose(0,1,3,2)
        logits[:,:,invalid]=-np.inf
        logits-=logits.max(axis=-1,keepdims=True)
        np.exp(logits,out=logits)
        logits/=logits.sum(axis=-1,keepdims=True)
        out=(logits@v[:,None]).transpose(0,2,1,3)
        require(np.isfinite(out).all())
        # Only diagnostics inspect the target address. out is already fixed.
        masses=logits[:,pos[None,:],np.arange(T)[:,None],np.maximum(target,0)]
        smallest=min(smallest,float(masses[:,valid].min()))
        expected=v[:,np.maximum(target,0),:]
        worst=min(worst,float((out*expected)[:,valid].min()))
        peak=max(peak,logits.nbytes)
        byte=np.packbits(out>0,axis=-1,bitorder="little")[...,0]
        byte[:,~valid]=0
        output[lo:lo+len(batch)]=np.ascontiguousarray(byte).view("<u8")[:,:,0]
    return expand(output),dict(min_mass=smallest,min_signed_value=worst,score_tensor_bytes=peak)

def counter(weights):
    # F32 absolute cancellation, amplitude dominance, finite window boundaries.
    cases={}
    for shift in (0,64,512,2048,4096,8192,16384,65536):
        x=np.zeros((64,64),"u1");np.fill_diagonal(x,255)
        # ground truth produced by an independent integer shift
        from radix import direct
        ref=direct(x)
        for dtype in (np.float32,np.float64):
            p,rec=qkv(x,weights,offset=shift,dtype=dtype)
            cases[str(shift)+"_"+np.dtype(dtype).name]=dict(**rec,wrong=int(np.count_nonzero(p!=ref)))
    for gamma in (0.,1/16,.125,.25):
        for win in (8,64):
            x=np.zeros((2,64),"u1");x[0,56]=255;x[1,59]=255
            ref=direct(x)
            p,c=qkv(x,weights,content=gamma,window=win)
            cases[str(gamma)+"_"+str(win)]=dict(**c,wrong=int(np.count_nonzero(ref!=p)))
    bound={}
    for win in (8,64):
        z=[sum(math.exp(-(d-j)**2) for d in range(win) if d!=j) for j in range(8)]
        largest=max(z)
        mass=1/(1+math.exp(.125)*largest)
        bound[str(win)]=dict(worst_head_exact=3 if win==8 else 7,interference=largest,
            critical_content=-.5*math.log(largest),mass_lower=mass,signed_lower=2*mass-1)
    return dict(cases=cases,bounds=bound)
