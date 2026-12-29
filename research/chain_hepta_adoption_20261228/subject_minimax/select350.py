"""Public DSADS, two logical exchanges for the existing F readout."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import itertools,struct,io,hashlib,json,re,sys,zipfile,time,urllib.request,statistics,traceback,zlib,base64
import numpy as np

def need(x,k):
    if not x:raise ValueError(k)
def h(data):
    return hashlib.sha256(data).hexdigest()


def reconstruct(archive):
    origin=h(archive)
    if origin!='f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e':
        raise ValueError('archive')
    start=time.monotonic()
    with zipfile.ZipFile(io.BytesIO(archive))as z:
        paths={}
        for item in z.namelist():
            m=re.search(r'(a[0-9]{2}/p[1-8]/s[0-9]{2}\.txt)$',item)
            if m:
                if m[1] in paths:raise ValueError('duplicate')
                paths[m[1]]=item
        if len(paths)!=9120:raise ValueError('segments')
        x=np.empty((9120,125,9),dtype='<f4')
        rows=[]
        for activity in range(1,20):
            for person in range(1,9):
                for segment in range(1,61):
                    key=f'a{activity:02d}/p{person}/s{segment:02d}.txt'
                    block=np.array([[float(v)for v in line.split(b',')[:6]]for line in z.open(paths[key])],dtype=np.float64)
                    if block.shape!=(125,6):raise ValueError('shape')
                    data=x[len(rows)]
                    data[:,:3]=block[:,:3]-block[:,:3].mean(0)
                    data[:,3:6]=block[:,3:]
                    data[:,6:]=block[:,:3]
                    rows.append([activity-1,person,segment])
    y,g,k=np.asarray(rows,dtype='<i8').T
    return x,y,g,k

def compact_view(z,layout):
    a=np.ascontiguousarray(z.transpose(0,2,1),dtype=np.float64)
    n=len(a)
    u=a.mean(2)
    b=a-u[:,:,None]
    cov=b@b.transpose(0,2,1)/125
    rms=np.sqrt(np.diagonal(cov,axis1=1,axis2=2))
    freq=np.fft.rfft(b,axis=2)
    energy=freq.real**2+freq.imag**2
    bands=np.sqrt(2*np.add.reduceat(energy,[1,2,4,8,16,32],axis=2))/125
    block=bands.transpose(0,2,1).reshape(n,54)
    i,j=np.triu_indices(9,1)
    upper=cov[:,i,j]
    if layout=='F':
        delta=np.diff(a,axis=2)
        grad=np.sqrt(np.einsum('ijt,ijt->ij',delta,delta)/124)
        lag=np.einsum('ijt,ijt->ij',b[:,:,1:],b[:,:,:-1])/124
        out=np.column_stack([u,rms,a.min(2),a.max(2),grad,lag,block,upper])
    elif layout=='C':
        out=np.column_stack([u,rms,block,upper])
    else:
        s=np.maximum(rms,1e-4)
        out=np.column_stack([u,np.log(rms+1e-4),np.log(block+1e-4),upper/(s[:,i]*s[:,j])])
    need(out.shape==(n,144 if layout=='F' else 108)and np.isfinite(out).all(),'layout')
    return out

def design(z,key):
    return np.concatenate([compact_view(z[j:j+128],key)for j in range(0,len(z),128)])

def wire(n,*arr):
    return struct.pack('<Q',n)+b''.join(np.asarray(x,dtype='<f8').tobytes() for x in arr)

def raw_packet(x):
    t=x.astype('float64').reshape(-1,9)
    mean=t.mean(0)
    return wire(len(t),mean,((t-mean)**2).sum(0))

def parse_raw(packet):
    need(len(packet)==152,'raw size')
    n=struct.unpack('<Q',packet[:8])[0]
    t=np.frombuffer(packet[8:],dtype='<f8')
    return n,t[:9],t[9:]

def merge_raw(a,b):
    n,u,s=a
    m,v,t=b
    d=v-u
    return n+m,u+(m/(m+n))*d,s+t+(m*n/(m+n))*d*d

def normalize(x,header):
    u,s=np.frombuffer(header,dtype='<f8').reshape(2,9)
    return (np.clip((x.astype('float64')-u)/s,-5,5)/5).astype('<f4')

def norm_bytes(stat):
    n,u,s=stat
    return np.array([u,np.sqrt(s/n)],dtype='<f8').tobytes()

def feature_packet(f,y):
    t=np.eye(19)[y]
    u=f.mean(0);v=t.mean(0)
    gram=(f-u).T@(f-u)
    cross=(f-u).T@(t-v)
    return wire(len(f),u,v,gram[np.triu_indices(144)],cross)

def parse_feature(packet):
    need(len(packet)==106720,'feature size')
    n=struct.unpack('<Q',packet[:8])[0]
    t=np.frombuffer(packet[8:],dtype='<f8')
    gram=np.empty((144,144))
    i,j=np.triu_indices(144)
    gram[i,j]=gram[j,i]=t[163:10603]
    return n,t[:144],t[144:163],gram,t[10603:].reshape(144,19)

def merge_feature(a,b):
    n,u,v,g,c=a
    m,w,z,h,d=b
    l=w-u;r=z-v
    f=m/(n+m)
    return n+m,u+f*l,v+f*r,g+h+(m*n/(m+n))*np.outer(l,l),c+d+(m*n/(m+n))*np.outer(l,r)

def combine(v,op):
    out=v[0]
    for x in v[1:]:out=op(out,x)
    return out

"""Pool three centered feature summaries and emit a compact affine reader."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct

D = 144
K = 19
PARTICIPANTS = (2, 3, 4)
PACKET_BYTES = 106720


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def decode(blob):
    if len(blob) != PACKET_BYTES:
        raise ValueError("expected a 106720-byte feature summary")
    n, = struct.unpack_from("<Q", blob)
    data = struct.unpack_from("<13339d", blob, 8)
    if not n or not all(map(math.isfinite, data)):
        raise ValueError("expected a populated finite summary")
    gram = [[0.0] * D for _ in range(D)]
    at = D + K
    for i in range(D):
        for j in range(i, D):
            gram[i][j] = gram[j][i] = data[at]
            at += 1
    cross = [data[j:j+K] for j in range(at, len(data), K)]
    return n, data[:D], data[D:D+K], gram, cross


def pool(left, right):
    n, u, v, g, c = left
    m, w, y, h, e = right
    dx = [b-a for a, b in zip(u, w)]
    dy = [b-a for a, b in zip(v, y)]
    ratio = m / (n+m)
    factor = (m*n) / (m+n)

    def shift(a, b, delta):
        # Round the two-factor outer product before multiplying by the count.
        return [[(p+q) + factor*(x*z) for p, q, z in zip(row, other, delta)]
                for row, other, x in zip(a, b, dx)]

    return (n+m, [a+ratio*b for a, b in zip(u, dx)],
            [a+ratio*b for a, b in zip(v, dy)], shift(g, h, dx), shift(c, e, dy))


def solve_spd(matrix, targets):
    """Cholesky factorization with all right hand sides sharing one factor."""
    dim = len(matrix)
    lower = [[0.0] * dim for _ in range(dim)]
    for i in range(dim):
        row = lower[i]
        for j in range(i+1):
            pivot = matrix[i][j] - math.fsum(row[t]*lower[j][t] for t in range(j))
            row[j] = math.sqrt(pivot) if i == j else pivot/lower[j][j]
    output = []
    for column in zip(*targets):
        values = list(column)
        for i in range(dim):
            acc = math.fsum(lower[i][j]*values[j] for j in range(i))
            values[i] = (values[i]-acc)/lower[i][i]
        for i in reversed(range(dim)):
            acc = math.fsum(lower[j][i]*values[j] for j in range(i+1, dim))
            values[i] = (values[i]-acc)/lower[i][i]
        output.append(values)
    return list(zip(*output))


def fit(summary):
    n, mean, prior, gram, cross = summary
    scale = [math.sqrt(max(0.0, gram[i][i])/n) for i in range(D)]
    scale = [1.0 if x < 1e-6 else x for x in scale]
    a = [[g/(scale[i]*scale[j]) + (n*0.01 if j == i else 0.0)
          for j, g in enumerate(row)] for i, row in enumerate(gram)]
    rhs = [[item/s for item in row] for s, row in zip(scale, cross)]
    z = solve_spd(a, rhs)
    weights = [[coef/s for coef in row] for s, row in zip(scale, z)]
    intercept = [p - math.fsum(x*t for x, t in zip(mean, column))
                 for p, column in zip(prior, zip(*weights))]
    values = [coef for row in weights for coef in row] + intercept
    if not all(map(math.isfinite, values)):
        raise ArithmeticError("expected finite model")
    packed = struct.pack("<2755f", *values)
    rounded = struct.unpack("<2755f", packed)
    reconstructed = [[rounded[i*K+j]*scale[i] for j in range(K)] for i in range(D)]

    def residual(coeff):
        cols = list(zip(*coeff))
        return max(abs(math.fsum(x*y for x, y in zip(row, col))-b)
                   for row, target in zip(a, rhs) for col, b in zip(cols, target))

    return packed, dict(residual=residual(z), packed_residual=residual(reconstructed),
                        max_rounding=max(abs(x-y) for x, y in zip(values, rounded)))


# P350. Training uses only the previously defined participant summaries.
ARMS=('F','R','M')
ORIGIN='f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e'
CHECKS=['c7b2b5ee10ec0214de772a67273d55a1c23aa98d797b02f16c3c1a651ea5e8db',
        '9b53c0b9d588eacf09b7d3a4faae4b2a2e194970df6730f7df2a307940e281c9',
        '74dc831eb79370dca086610fe17c444937dde2be021dc359b3cb6ba1cdcf1317',
        '06b53742c7677dcfac0a47a5a1a776ab028f1f00e0da02f1bca8d00a7d9a21fb']
def canonical(a):
    return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def moments(pooled,blocks,classes=19,each=60):
    n,u,v,g,c=pooled
    need(n==len(blocks)*classes*each and all(s[0]==classes*each for s in blocks),'balanced count')
    need(all(np.allclose(s[2],1/classes,rtol=0,atol=1e-14)for s in blocks),'balanced prior')
    u=np.asarray(u);v=np.asarray(v)
    scale=np.sqrt(np.maximum(np.diag(g),0.0)/n)
    scale[scale<1e-6]=1
    gram=np.asarray(g)/np.outer(scale,scale)/n
    cross=np.asarray(c)/scale[:,None]/n
    individual=np.stack([((np.asarray(s[1])-u)[:,None]+np.asarray(s[4])/each)/scale[:,None] for s in blocks])
    centers=individual.mean(axis=0)
    dev=individual-centers
    between=np.einsum('pdc,pec->de',dev,dev)/(len(blocks)*classes)
    within=gram-(centers@centers.T)/classes
    need(np.max(abs(centers-classes*cross))<1e-8,'centroids')
    return u,v,scale,gram,cross,centers,between,within

def bits(correct):
    need(correct.shape==(1140,),'subject')
    packed=np.packbits(correct.reshape(19,60),axis=1,bitorder='little').tobytes()
    need(len(packed)==152,'packed')
    return base64.b64encode(packed).decode()

def evaluate(x,y,g,ids,models):
    # This function never calls the selector.
    head,params=models
    loc=np.isin(g,ids)
    xx=x[loc];yy=y[loc];group=g[loc]
    need(len(yy)==1140*len(ids),'eval size')
    design_matrix=design(normalize(xx,head),'F')
    records=[]
    for blob in params:
        v=np.frombuffer(blob,'<f4').astype(np.float64)
        scores=design_matrix@v[:-19].reshape(144,19)+v[-19:]
        gap=np.diff(np.partition(scores,-2,axis=1)[:,-2:],axis=1)[:,0]
        need(np.isfinite(scores).all() and gap.min()>0,'score')
        pred=scores.argmax(1).astype('<i8')
        ok=pred==yy
        records.append(dict(pred=h(pred.tobytes()),margin=float(gap.min()),hits=int(ok.sum()),
                            correct=[bits(ok[group==i])for i in ids]))
    return records

def split(fold):
    return ([i for i in range(1,9)if (i-1)//2 not in (fold,(fold+1)%4)],[2*fold+1,2*fold+2])

# One deterministic head. Uniform and worst source squared losses have equal weights.
RIDGE=math.sqrt(.01*.1)
TOL=1e-7
LIMIT=48
TRIALS=12
def views(blocks,u,sd,q=19):
    d=len(sd)
    matrices=[];vectors=[]
    for m,center,prob,g,c in blocks:
        need(np.allclose(prob,1./q,atol=1e-14,rtol=0),'balanced indicators')
        delta=(np.asarray(center)-u)/sd
        M=np.outer(np.r_[delta,1.],np.r_[delta,1.])
        M[:-1,:-1]+=np.asarray(g)/np.outer(sd,sd)/m
        B=np.zeros((d+1,q))
        B[:-1]=np.asarray(c)/sd[:,None]/m
        matrices.append(M);vectors.append(B)
    return np.asarray(matrices),np.asarray(vectors)

def solve_column(G,b,c):
    p,d=b.shape
    need(p==len(G) and d==G.shape[1]==G.shape[2],'matrix shape')
    penalty=np.diag(np.r_[np.full(d-1,RIDGE),0.])
    nsolve=0;high=0.
    def trial(alpha):
        nonlocal nsolve,high
        weight=.5*(alpha+1/p)
        A=np.einsum('p,pij->ij',weight,G)+penalty
        rhs=weight@b
        theta=np.linalg.solve(A,rhs);nsolve+=1
        res=A@theta-rhs
        high=max(high,float(abs(res).max()))
        err=(G@theta-b)
        loss=(err-b)@theta+c
        cost=RIDGE*(theta[:-1]@theta[:-1])
        primal=.5*(loss.max()+loss.mean())+cost
        dual=weight@loss+cost
        lower=dual-(res@res)/RIDGE
        need(np.isfinite([primal,lower]).all() and high<=1e-8 and loss.min()>-1e-8,'solution')
        return theta,loss,err,A,primal,dual,lower
    alpha=np.full(p,1./p)
    state=trial(alpha)
    initial=float(state[4])
    best=math.inf;floor=-math.inf
    reason='limit'
    for k in range(LIMIT+1):
        theta,loss,err,A,primal,dual,lower=state
        if primal<best:
            best=primal
            retained=theta.copy()
        if lower>floor:
            floor=lower
            witness=alpha.copy()
        if best-floor<=TOL:
            reason='gap';break
        if k==LIMIT:break
        i=int(np.argmax(loss))
        j=int(np.argmin(np.where(alpha>0,loss,np.inf)))
        diff=err[i]-err[j]
        spread=loss[i]-loss[j]
        curvature=diff@np.linalg.solve(A,diff);nsolve+=1
        need(spread>0,'direction')
        step=min(alpha[j],spread/curvature) if curvature>0 else alpha[j]
        for _ in range(TRIALS):
            moved=alpha.copy()
            moved[j]-=step;moved[i]+=step
            moved/=moved.sum()
            proposal=trial(moved)
            if proposal[5]>=dual+step*spread/8:
                alpha,state=moved,proposal
                break
            step*=.5
        else:
            reason='stalled';break
    need(-1e-10<=best-floor and best<=initial and np.min(witness)>=0,'duality')
    return retained,dict(start=initial,primal=float(best),lower=float(floor),dual_mix=witness.tolist(),
                         gap=float(best-floor),steps=k,solves=nsolve,max_abs_residual=high,stop=reason)

def objective(G,B,theta,c):
    loss=np.einsum('ic,pic->pc',theta,G@theta-2*B)+c
    return .5*(loss.mean(axis=0)+loss.max(axis=0))+RIDGE*np.sum(theta[:-1]**2,axis=0)

def robust(G,B):
    q=B.shape[2]
    c=(q-1)/(q*q)
    table=[solve_column(G,B[:,:,j],c)for j in range(q)]
    coeff=np.stack([item[0]for item in table],axis=1)
    return coeff,[item[1]for item in table]

def body(weights,bias):
    packed=np.vstack([weights,bias])
    need(packed.shape==(145,19) and np.isfinite(packed).all(),'affine')
    return packed.astype('<f4').tobytes()

def train_heads(packets):
    blocks=list(map(decode,packets));merged=combine(blocks,pool)
    start=time.monotonic_ns()
    old,diag=fit(merged)
    t1=time.monotonic_ns()
    u,v,sd,gram,cross,_,_,_=moments(merged,blocks)
    A=gram+.1*np.eye(144)
    r=np.linalg.solve(A,cross)
    residual=float(abs(A@r-cross).max()/max(1.,float(abs(cross).max())))
    need(residual<=1e-8,'R')
    wr=r/sd[:,None]
    control=body(wr,v-u@wr)
    t2=time.monotonic_ns()
    G,B=views(blocks,u,sd)
    need(abs(G.mean(0)[:-1,:-1]-gram).max()<1e-8 and abs(B.mean(0)[:-1]-cross).max()<1e-8,'summary')
    theta,records=robust(G,B)
    wm=theta[:-1]/sd[:,None]
    variant=body(wm,theta[-1]+1/19-u@wm)
    t3=time.monotonic_ns()
    heads=[old,control,variant]
    for i,blob in enumerate(heads):
        beta=np.frombuffer(blob,'<f4').reshape(145,19).astype(float)
        need(np.isfinite(beta).all(),'rounded')
        rounded=np.vstack([sd[:,None]*beta[:-1],beta[-1]+u@beta[:-1]-1/19])
        values=objective(G,B,rounded,18/361)
        for rec,z in zip(records,values):
            rec[ARMS[i]]=float(z)
    return heads,dict(columns=records,solve_ns=[t1-start,t2-t1,t3-t2],F_residual=diag['residual'],R_residual=residual)

def learn(x,y,g,ids):
    need(set(map(int,g))==set(ids)and len(g)==4560,'domain')
    signals=[raw_packet(x[g==p])for p in ids]
    head=norm_bytes(combine(list(map(parse_raw,signals)),merge_raw))
    packets=[]
    for p in ids:
        use=g==p
        need(np.bincount(y[use],minlength=19).tolist()==[60]*19,'support')
        packets.append(feature_packet(design(normalize(x[use],head),'F'),y[use]))
    bodies,info=train_heads(packets)
    need(len(head)==144 and all(len(b)==11020 for b in bodies),'bytes')
    ns=info.pop('solve_ns')
    return (head,bodies),dict(ids=ids,signals=list(map(h,signals)),header=h(head),packets=list(map(h,packets)),
        models=[h(head+b)for b in bodies],model_bytes=[len(head+b)for b in bodies],
        exchange=sum(map(len,signals))+len(ids)*len(head)+sum(map(len,packets)),**info),ns

def study(raw,source,heads_dir=None):
    x,y,g,k=raw
    need(x.shape==(9120,125,9)and y.shape==g.shape==k.shape==(9120,),'layout')
    t=time.monotonic_ns()
    locked=[];models=[];cost=[]
    for f in range(4):
        who,_=split(f)
        use=np.isin(g,who)
        pack,case,ns=learn(x[use],y[use],g[use],who)
        models.append(pack);locked.append(case);cost.append(ns)
    serialized=canonical(locked)
    frozen=h(serialized)
    t1=time.monotonic_ns()
    projection=[h(a.tobytes())for a in raw]
    need(projection==CHECKS,'projection')
    assessments=[]
    for f,w in enumerate(models):
        ids=split(f)[1]
        need([h(w[0]+a)for a in w[1]]==locked[f]['models'],'frozen models')
        assessments.append(dict(ids=ids,arms=evaluate(x,y,g,ids,w)))
    need(canonical(locked)==serialized,'frozen choices')
    t2=time.monotonic_ns()
    if heads_dir is not None:
        folder=Path(heads_dir)
        folder.mkdir(mode=0o700)
        for f,(header,bodies) in enumerate(models):
            path=folder/f'M{f}.bin'
            with path.open('xb')as file:file.write(header+bodies[2])
            need(h(path.read_bytes())==locked[f]['models'][2],'readback')
    return dict(protocol='P350-v1',stage='complete',origin=ORIGIN,source=source,projection=projection,
        arms=ARMS,locked=locked,commit=frozen,outer=assessments,numpy=np.__version__,ns=[t1-t,t2-t1],solve_ns=cost,
        settings=[RIDGE,TOL,LIMIT,TRIALS])

def windows(path):
    with np.load(path,allow_pickle=False)as f:
        return tuple(f[n].astype('<f4' if n=='x'else'<i8')for n in ('x','y','g','k'))

def fixed_uci():
    with urllib.request.urlopen('https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip',timeout=90)as r:
        data=r.read(170800011)
    need(len(data)<=170800010,'size')
    return reconstruct(data)

def run(read,source,output,heads_dir):
    try:
        result=study(read(),source,heads_dir)
        out=base64.b64encode(zlib.compress(canonical(result),9))
        need(len(out)<=65536,'receipt bound')
    except Exception as exc:
        result=dict(stage='incomplete',error=type(exc).__name__,line=traceback.extract_tb(exc.__traceback__)[-1].lineno,
                    http=getattr(exc,'code',None))
        out=base64.b64encode(zlib.compress(canonical(result),9))
    with open(output,'xb')as f:f.write(out)
    return result['stage']

def local(windows_path,output='select350.b64',heads_dir=None):
    return run(lambda:windows(windows_path),'precomputed-windows',output,heads_dir)

def main():
    return run(fixed_uci,'uci-zip','select350.b64',None)

if __name__=='__main__':main()
