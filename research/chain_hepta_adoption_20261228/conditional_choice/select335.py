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


# Assemble with build.py. The four model operations below use only participant summaries.
ARMS=('F','R','H','P','L','V')
ORIGIN='f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e'
CHECKS=['c7b2b5ee10ec0214de772a67273d55a1c23aa98d797b02f16c3c1a651ea5e8db',
        '9b53c0b9d588eacf09b7d3a4faae4b2a2e194970df6730f7df2a307940e281c9',
        '74dc831eb79370dca086610fe17c444937dde2be021dc359b3cb6ba1cdcf1317',
        '06b53742c7677dcfac0a47a5a1a776ab028f1f00e0da02f1bca8d00a7d9a21fb']
def canonical(a):
    return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def choose(gains):
    need(len(gains)==5 and all(len(row)==4 and all(type(k)is int and -1140<=k<=1140 for k in row)
                              for row in gains),'inner')
    i=max(range(5),key=lambda i:(sum(gains[i])-max(gains[i]),sum(gains[i]),min(gains[i]),-i))
    g=gains[i]
    return i+1,i+1 if sum(g)>max(g) and min(g)>=-57 else 0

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

def train_heads(raw):
    blocks=list(map(decode,raw))
    merged=combine(blocks,pool)
    old,diag=fit(merged)
    params=[old]
    u,v,sd,gram,cross,centers,between,within=moments(merged,blocks)
    identity=np.eye(144)
    losses=[]
    for name in ARMS[1:]:
        lda=name in ('L','V')
        A=(within if lda else gram)+(1.0 if name=='H' else .1)*identity
        if name in ('P','V'):A=A+2*between
        rhs=centers if lda else cross
        coeff=np.linalg.solve(A,rhs)
        err=float(abs(A@coeff-rhs).max()/max(1.,float(abs(rhs).max())))
        need(err<=1e-8,'residual')
        losses.append(err)
        offset=-.5*np.sum(centers*coeff,axis=0) if lda else v
        weights=coeff/sd[:,None]
        bias=offset-u@weights
        params.append(np.vstack([weights,bias]).astype('<f4').tobytes())
    need(all(len(p)==11020 and np.isfinite(np.frombuffer(p,'<f4')).all()for p in params),'bodies')
    return params,losses,diag['residual']

def train(x,y,g,ids,signals):
    head=norm_bytes(combine([parse_raw(signals[p])for p in ids],merge_raw))
    need(len(head)==144,'header')
    packets=[]
    for p in ids:
        mask=g==p
        need(np.bincount(y[mask],minlength=19).tolist()==[60]*19,'balanced')
        packets.append(feature_packet(design(normalize(x[mask],head),'F'),y[mask]))
    params,losses,old=train_heads(packets)
    info=dict(ids=ids,header=h(head),packets=list(map(h,packets)),models=[h(head+a)for a in params],
              relative=losses,f_scalar_residual=old)
    return (head,params),info

def bits(correct):
    need(correct.shape==(1140,),'subject')
    packed=np.packbits(correct.reshape(19,60),axis=1,bitorder='little').tobytes()
    need(len(packed)==152,'packed')
    return base64.b64encode(packed).decode()

def split(fold):
    return ([i for i in range(1,9)if (i-1)//2 not in (fold,(fold+1)%4)],[2*fold+1,2*fold+2])

# P335. Class-direction switches, fitted strictly on internal held-out subjects.
def route(f,r,x):
    if r==x and r!=f: mode,b=0,r
    elif r!=f and x==f: mode,b=1,r
    elif x!=f and r==f: mode,b=2,x
    else: return -1 if f==r==x else -2
    return (mode*19+f)*19+b

def decisions(pred,selected,policy):
    # No labels, group, row number or score calibration at inference time.
    f,r,x=pred[0],pred[1],pred[selected]
    codes=np.fromiter((route(int(a),int(b),int(c))for a,b,c in zip(f,r,x)),dtype=np.int64,count=len(f))
    lookup=np.zeros(1085,dtype=np.bool_)
    lookup[list(policy)]=True
    on=lookup[codes]
    new=np.where(on,codes%19,f)
    return codes,new,on&(codes<722),on&(codes>=722)

def risk(codes,f,y):
    # Per held participant. Counts n, errors corrected, previous hits lost.
    totals={}
    for z,a,t in zip(codes.tolist(),f.tolist(),y.tolist()):
        if z<0:continue
        row=totals.setdefault(z,[0,0,0])
        row[0]+=1;row[1]+=int(z%19==t);row[2]+=int(a==t)
    return dict(same=int((codes==-1).sum()),distinct=int((codes==-2).sum()),
                directions=[[c]+totals[c] for c in sorted(totals)])

def switches(books,correct):
    need(len(books)==len(correct)==4,'four internal panels')
    donors=[sum(a)for a in zip(*correct)]
    people=[sum(a)for a in correct]
    risks={}
    for i,book in enumerate(books):
        for code,n,w,l in book['directions']:
            risks.setdefault(code,[[0,0,0] for _ in range(4)])[i]=[n,w,l]
    choices=[]
    for code,rows in risks.items():
        n,w,l=[sum(a)for a in zip(*rows)]
        g=[win-loss for _,win,loss in rows]
        safe=sum(g)-max(g)
        if n>=8 and sum(v>0 for v in g)>=2 and w>=2*l+1 and safe>0 and min(g)>=-3:
            choices.append((-safe,-sum(g),l,code,g))
    kept=[];charged=[0]*19;net=[0]*4
    for _,_,cost,code,g in sorted(choices):
        a=code//19%19
        added=[v+u for v,u in zip(net,g)]
        if charged[a]+cost>min(12,donors[a]-min(donors)):continue
        if any(t < max(-57,min(people)-base)for t,base in zip(added,people)):continue
        kept.append(code);charged[a]+=cost;net=added
    return dict(policy=sorted(kept),eligible=len(choices),net=net,donor_loss=charged)

def rule_bytes(policy,selected):
    # One model-family byte, followed by a little-endian bitset of all 3*19*19 cells.
    return bytes([selected])+sum(1<<c for c in policy).to_bytes(136,'little')

def score(x,pack):
    head,params=pack
    matrix=design(normalize(x,head),'F')
    result=[];margins=[]
    for blob in params:
        v=np.frombuffer(blob,'<f4').astype(np.float64)
        scores=matrix@v[:-19].reshape(144,19)+v[-19:]
        gap=np.diff(np.partition(scores,-2,axis=1)[:,-2:],axis=1)[:,0]
        need(np.isfinite(scores).all()and gap.min()>0,'score')
        result.append(scores.argmax(1).astype('<i8'))
        margins.append(float(gap.min()))
    return np.asarray(result),min(margins)

def anchors(pred,labels,groups,people):
    a=[]
    for p in pred:
        ok=p==labels
        a.append(dict(pred=h(p.tobytes()),hits=int(ok.sum()),correct=[bits(ok[groups==j])for j in people]))
    return h(canonical(a))

def signature(fit):
    return h(canonical({k:fit[k] for k in ('header','ids','models','packets')}))

def learn(x,y,g,people):
    need(set(map(int,g))==set(people) and len(g)==4560,'fit domain')
    signals={p:raw_packet(x[g==p])for p in people}
    inside=[];cases=[]
    for held in people:
        ids=[p for p in people if p!=held]
        pack,summary=train(x,y,g,ids,signals)
        use=g==held
        pred,margin=score(x[use],pack)
        yy=y[use]
        need(np.array_equal(yy,np.repeat(np.arange(19),60)),'internal order')
        inside.append(dict(held=held,fit=signature(summary),predictions=anchors(pred,yy,g[use],[held]),
             margin=margin,hits=(pred==yy).sum(axis=1).tolist(),max_relative=max(summary['relative']),
             f_scalar_residual=summary['f_scalar_residual'],
             base_classes=(pred[0]==yy).reshape(19,60).sum(axis=1).tolist()))
        cases.append((pred,yy))
    gains=[[a['hits'][j]-a['hits'][0]for a in inside] for j in range(1,6)]
    chosen,gate=choose(gains)
    for row,(pred,yy) in zip(inside,cases):
        codes,_,_,_=decisions(pred,chosen,[])
        row['risk']=risk(codes,pred[0],yy)
    result=switches([c['risk']for c in inside],[c['base_classes']for c in inside])
    deployed,trained=train(x,y,g,people,signals)
    rule=rule_bytes(result['policy'],chosen)
    bundle=deployed[0]+b''.join(deployed[1][j]for j in sorted({0,1,chosen}))+rule
    return dict(people=people,signals=list(map(h,signals.values())),inside=inside,select=chosen,
                gate=gate,decision=result,fit=trained,rule=h(rule),bundle=h(bundle),size=len(bundle)),deployed

def evaluate(x,y,g,people,weights,case):
    # The predictions and all switch bits are fixed before computing the outer label counts.
    use=np.isin(g,people)
    pred,margin=score(x[use],weights)
    codes,q,mr,mx=decisions(pred,case['select'],case['decision']['policy'])
    yy=y[use];groups=g[use]
    rows=[]
    for p in people:
        I=groups==p
        need(np.array_equal(yy[I],np.repeat(np.arange(19),60)),'outer order')
        rows.append(dict(person=p,risk=risk(codes[I],pred[0,I],yy[I]),
                    masks=[bits(a[I]==yy[I])for a in pred],q=bits(q[I]==yy[I]),
                    use_r=bits(mr[I]),use_x=bits(mx[I])))
    return dict(ids=people,rows=rows,margin=margin,predictions=anchors(pred,yy,groups,people),q=h(q.tobytes()))

def study(raw,source):
    x,y,g,k=raw
    need(x.shape==(9120,125,9)and y.shape==g.shape==k.shape==(9120,),'layout')
    t=time.monotonic_ns()
    locked=[];models=[]
    for f in range(4):
        people,_=split(f)
        use=np.isin(g,people)
        case,pack=learn(x[use],y[use],g[use],people)
        locked.append(case);models.append(pack)
    serialized=canonical(locked)
    frozen=h(serialized)
    t1=time.monotonic_ns()
    projection=[h(a.tobytes())for a in raw]
    need(projection==CHECKS,'projection')
    panels=[]
    for f,pack in enumerate(models):
        need([h(pack[0]+p)for p in pack[1]]==locked[f]['fit']['models'],'frozen heads')
        panels.append(evaluate(x,y,g,split(f)[1],pack,locked[f]))
    need(canonical(locked)==serialized,'frozen choices')
    t2=time.monotonic_ns()
    return dict(protocol='P335-v1',stage='complete',origin=ORIGIN,source=source,projection=projection,
                arms=ARMS,locked=locked,commit=frozen,outer=panels,numpy=np.__version__,ns=[t1-t,t2-t1])

def main():
    try:
        if len(sys.argv)==3 and sys.argv[1]=='--windows':
            with np.load(sys.argv[2],allow_pickle=False)as f:
                raw=tuple(f[n].astype('<f4' if n=='x'else'<i8')for n in ('x','y','g','k'))
            result=study(raw,'precomputed-windows')
        else:
            need(len(sys.argv)==1,'usage')
            with urllib.request.urlopen('https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip',timeout=90)as r:
                data=r.read(170800011)
            need(len(data)<=170800010,'size')
            result=study(reconstruct(data),'uci-zip')
        out=base64.b64encode(zlib.compress(canonical(result),9))
        need(len(out)<64000,'receipt bound')
    except Exception as exc:
        result=dict(stage='incomplete',error=type(exc).__name__,line=traceback.extract_tb(exc.__traceback__)[-1].lineno,
                    http=getattr(exc,'code',None))
        out=base64.b64encode(zlib.compress(canonical(result),9))
    with open('select335.b64','xb') as f:f.write(out)

if __name__=='__main__':main()
