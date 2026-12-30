"""Numerical certification only. No device calls, imports from archived projects, or actions."""
from pathlib import Path
import hashlib,argparse,json,struct,math,itertools
import numpy as np

def check(ok):
    if not ok:raise ValueError('archive or arithmetic')

def fetch(ids,root,k):
    oid=ids[k];f=root/oid
    check(len(oid)==40 and set(oid)<=set('0123456789abcdef') and not f.is_symlink() and f.is_file() and f.stat().st_size<1000000)
    buf=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==oid)
    return buf


HEADER=struct.pack('<8s14I',b'HCSNRZR1',1,16909060,64,4092,32,32,28,64,1,1,1,1,0,0)
def unpack(data):
    check(len(data)==16432 and data[:64]==HEADER)
    w=np.frombuffer(data,dtype='<f4',offset=64).astype(float)
    check(np.isfinite(w).all() and np.abs(w).max()<=16)
    return w

def fixtures():
    # Public authored port values converted from the archived fixture descriptions.
    x=np.zeros((5,32),np.float32)
    ports=[[0,1,5,8,9,10,14,15,16,17,22,29,31],[0,2,5,8,9,11,14,15,16,21,29,31],
           [0,3,6,15,16,20,29,31],[0,1,7,15,16,18,19,23,29,31],[20,24,28,30,31]]
    for i,p in enumerate(ports):x[i,p]=1
    x[:4,25:28]=[.9,.8,.05];x[2,24]=.3;x[4,25:27]=[.2,.1]
    return x.astype(float)

def coeff(w,x):
    x=np.asarray(x,np.float32).astype(float)
    check(x.shape==(32,)and x[31]==1 and 0<=min(x)<=max(x)<=1)
    r=w[:3168].reshape(3,33,32)
    q=r[:,-1].copy()
    for i,xi in enumerate(x):q+=r[:,:32,i]*xi
    # Published closed-form transition of the 32 independent channels.
    d,t,v=q;u=.825-d
    y=np.maximum(u,0);z=np.exp(-y);h=-np.expm1(-y)
    c=np.clip(h*h*((2+z)*(469/2474)+(3+2*z+z*z)*(2944/11133))+(640/3711)*(y*z**4-h),0,1)
    p=np.clip((1+3*y)*np.exp(-3*y),0,1)
    f=np.clip(np.where(u>=0,(.625+.5*y)*np.exp(-2*y),1-.375*np.exp(2*u)),0,1)
    dtime=.05+.95/(1+np.exp(-t));l=.5+f
    db=np.exp(-.75*dtime);da=np.exp(-l*dtime);gap=(l-.75)*dtime
    blend=np.divide(-np.expm1(-gap),gap,out=np.ones_like(gap),where=np.abs(gap)>=1e-4)
    blend=np.where(abs(gap)<1e-4,1+gap*(-.5+gap*(1/6-gap/24)),blend)
    g=.1875*f*dtime*db*blend
    rb=(1-db)*(3*c+9*p+2*f/l)/16-g*.5/l
    ra=(1-da)*.5/l
    return db,da,g,rb,ra,6/(1+np.exp(-v))

COLD=np.full((1,64),.5)
def advance(prepared,states=COLD):
    db,da,g,rb,ra,scale=prepared
    a=states[:,32:]
    result=np.hstack([db*states[:,:32]+g*a+rb,da*a+ra]).astype(np.float32).astype(float)
    check(np.all((result>=0)&(result<=1)))
    z=((result[:,:32]-.375)*scale).astype(np.float32).astype(float)
    return result,np.column_stack([z,np.ones(len(z))])

def heads(w):
    return np.column_stack([w[3168:4064].reshape(28,32),w[4064:]])

def score(w,keys):
    row=heads(w)[23]
    y=np.full(len(keys),row[32],float)
    for i in range(32):y+=row[i]*keys[:,i]
    return y.astype(np.float32).astype(float)

def binary_grid():
    for bits in itertools.product([0,1],repeat=3):
        x=fixtures()[3];x[[18,19,23]]=bits
        yield bits,x

def write_residual():
    # A second ABI-compatible cell used from a constant initial state on every preview.
    # Freeze its drive and time. Only the three gates see the three input bits.
    r=np.zeros(4092,dtype='<f4')
    r[1024:1027]=1.25
    for j in range(3):
        r[2112+32*j+np.array([18,19,23])]=4
        r[3136+j]=-2-4*j
    basis=np.empty((4,4))
    for bits,x in binary_grid():basis[sum(bits)]=advance(coeff(r.astype(float),x))[1][0,[0,1,2,32]]
    theta=np.linalg.solve(basis,[0,0,0,.25])
    r[3904:3907]=theta[:3];r[4087]=theta[3]
    body=HEADER+r.tobytes()
    return body,basis

def residual(w,x):
    return float(score(w,advance(coeff(w,x))[1])[0])
def run(ids,cache,write=None):
    before,after=[fetch(ids,cache,k)for k in ('P478','P479')]
    check(fetch(ids,cache,'P250')==bytes(range(256))*32)
    w,h=map(unpack,(before,after))
    changed=np.flatnonzero(w!=h).tolist()
    check(changed==list(range(3904,3936))+[4087])
    layers=w[:3168].reshape(3,33,32)
    for j in (0,2):
        m=layers[j,:32];check(np.all(m==np.diag(np.diag(m))))
    check(np.count_nonzero(layers[1,:32])==np.count_nonzero(layers[1,:32,25]))
    xs=fixtures();ops=[coeff(w,x)for x in xs]
    cold=np.vstack([advance(c)[1]for c in ops])
    cold_delta=score(h,cold)-score(w,cold)
    goal=np.array([0,0,0,.25,0])
    check(max(abs(cold_delta[:4]-goal[:4]))<2e-6)
    mat=cold[:4]
    delta=mat.T@np.linalg.solve(mat@mat.T,goal[:4])
    physical=(heads(w)[23]+delta).astype(np.float32).astype(float)
    recon=float(max(abs(physical-heads(h)[23])))
    body,basis=write_residual();fresh=unpack(body)
    if write:
        with write.open('xb')as f:f.write(body)
    res=np.array([residual(fresh,x)for x in xs])
    by_depth=[]
    states=COLD
    for depth in range(6):
        probes=[advance(op,states)[1]for op in ops]
        parent=np.column_stack([score(w,z)for z in probes])
        edited=np.column_stack([score(h,z)for z in probes])
        diff=edited-parent
        corrected=(parent+res).astype(np.float32).astype(float)-parent
        # Ablation. Carry the residual cell state across the whole prefix instead.
        other=np.full((1,64),.5)
        for _ in range(depth):other=advance(coeff(fresh,xs[0]),other)[0]
        carry=[float(score(fresh,advance(coeff(fresh,x),other)[1])[0])for x in xs]
        err=abs(diff-goal)
        by_depth.append(dict(prefix_depth=depth,prefixes=len(states),
           archived_protected_failures=int((err[:,:3]>2e-6).sum()),
           archived_protected_max_abs=float(err[:,:3].max()),
           archived_target_failures=int((err[:,3]>2e-6).sum()),
           archived_target_min_max=[float(diff[:,3].min()),float(diff[:,3].max())],
           new_cell_max_abs=float(abs(corrected-goal).max()),
           carrier_ablation_max_abs=float(max(abs(carry-goal)))))
        if depth<5:states=np.vstack([advance(op,states)[0]for op in ops])
    grid=[]
    for bits,x in binary_grid():
        key=advance(coeff(w,x))[1];d=residual(fresh,x)
        grid.append([sum(bits),float(score(h,key)[0]-score(w,key)[0]),d])
    check(max(abs(new-.25*(n==3)) for n,old,new in grid)<1e-6)
    check(max(y['new_cell_max_abs']for y in by_depth)<2e-6)
    row=heads(w)[23]
    rawbound=float(3.75*abs(row[:-1]).sum()+abs(row[-1]))
    check(rawbound+max(abs(x[2])for x in grid)<32)
    x=xs[3].copy();x[[18,19,23]]=.9
    return dict(source_artifacts_sha256=[hashlib.sha256(z).hexdigest()for z in (before,after)],
        edited_coefficients=len(changed),unchanged_body_scalars=3168,other_heads_unchanged=27,
        minimum_norm_rewrite_max_float32_difference=recon,archived_cold_delta=cold_delta.tolist(),
        residual_sha256=hashlib.sha256(body).hexdigest(),residual_nonzeros=int(np.count_nonzero(fresh)),
        interpolation_determinant=float(np.linalg.det(basis)),gate_readout_and_bias=fresh[[3904,3905,3906,4087]].tolist(),
        parent_abs_bound=rawbound,grid_counts_original_delta_new_delta=grid,
        soft_09_counterexample_raw_score=residual(fresh,x),history_test=by_depth,
        total_cases=sum(z['prefixes']for z in by_depth)*5,synthetic_only=True,executions=0)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('map',type=Path);parser.add_argument('cache',type=Path)
    parser.add_argument('--write-cell',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(json.loads(args.map.read_text()),args.cache,args.write_cell),sort_keys=True,indent=1))
