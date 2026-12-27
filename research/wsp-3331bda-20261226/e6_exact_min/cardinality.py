"""Integer total-word bounds using a per-word charge and a latent span relaxation."""
from source import *
from prepare import pack,flatten,head,tempfile,subprocess
from math import comb


def modified_cpp():
    src=(HERE/'integer.cpp').read_text()
    edits=[
      ('I target;','I target,penalty,dense;'),
      ('(8<<A)','(32<<A)'),('v<=8*U','v<=32*U'),
      ('row[j]=bounded(-U,U)','row[j]=bounded(-7*U,7*U)'),
      ('initial)v=bounded(0,200*U)','initial)v=bounded(-200*U,200*U)'),
      ('int cases=int(bounded(1,8192));','''penalty=bounded(1,U);
        dense=bounded(0,1);
        int cases=int(bounded(1,8192));'''),
      ('Z squared=0;','Z squared=0,variation[C]={};'),
      ('+80;', '+160;\n            variation[a]+=prod(bound,rad[j]);'),
      ('+10000;','+30000;'),
      ('Z slack=prod(target,U)-current;', '''for(int a=0;a<C;a++){
        I lower=max(I(0),mag(h[a]-old[a][neuron])-193-up(variation[a]));
        current-=min(prod(penalty,U),sq(lower));
    }
    Z slack=prod(target,U)-current;'''),
      ('if(!expand(0,0))return 3;','''if(dense){
                insist(degree==5&&nallow==0);
                for(int j=0;j<5;j++)idx[j]=j;
            }
            if(!expand(dense?5:0,0))return 3;''')]
    for a,b in edits:
        assert src.count(a)==1,a
        src=src.replace(a,b)
    return src


def build_total(d):
    src=Path(d)/'total.cpp'
    src.write_text(modified_cpp())
    binary=Path(d)/'total'
    subprocess.run(['g++','-std=c++17','-O3','-Wall','-Wextra','-Werror',str(src),
                    '-o',str(binary)],check=True)
    return binary


def header(n):
    table=[]
    for k in range((32<<A)+1):
        lo,hi=tanh_bounds(F(k,1<<A),1<<125,32)
        v=round((lo+hi)*U/2)
        assert v-1<=lo*U<=hi*U<=v+1
        table.append(v)
    return ' '.join(map(str,table+[ceilroot(k<<(2*S-14)) for k in range(6401)]+[n]))+'\n'


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def dense_coordinates(X):
    # Orthogonalize five exact rows. The other rows have zero multiplier.
    basis=[]
    for j in (0,7,3,5,1):
        r=X[j].copy()
        for v in basis:
            g=dot(v,r)/dot(v,v)
            r=[a-g*b for a,b in zip(r,v,strict=True)]
        assert dot(r,r)>0
        basis.append(r)
    columns=[]
    for v in basis:
        sq=dot(v,v)
        length=F(isqrt(floor(sq*(1<<176))),1<<88)
        assert 0<length and length**2<=sq
        columns.append([dot(row,v)/length for row in X])
    for j in (0,1,3,5,7):
        assert sum(dot(X[j],v)**2/dot(v,v) for v in basis)==dot(X[j],X[j])
    return [[*r]+[F()]*81 for r in zip(*columns,strict=True)]


def y_for(far):
    if far:
        y,b,_=rays(True)
    else:
        m=np.array([.85,5.,0.,.58,0.,5.07,0.,.32,0.,0.])
        basis=np.array([[0.,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,-.5],[0,0,0,.5]])
        z=basis[TARGET]-basis[RIVAL]
        z[0,3]=-.489
        y,b=m[:,None]*z,0.
    Y=array(y)
    audit['witness_check'](Y,F(b))
    assert np.all(y[:,:2]==0.) and np.all(y[[2,4,6,8,9]]==0)
    assert all(a==0 or q!=0 for a,q in zip(flatten(Y),pack(flatten(Y)),strict=True))
    return Y,F(b)


def vzero(Y,Z,i):
    lo=[F()for _ in range(4)]
    hi=lo.copy()
    for row,z in zip(Y,Z,strict=True):
        l,r=tanh_bounds(z[i]) if i<48 else (F(1),F(1))
        for j,w in enumerate(row):
            lo[j]+=min(w*l,w*r)
            hi[j]+=max(w*l,w*r)
    return list(zip(lo,hi))


def baseline(Y,Z,price):
    seed=[]
    zero=[]
    for i in range(49):
        a=b=extra=F()
        for w,(v,u) in zip(O[:,i],vzero(Y,Z,i),strict=True):
            w=F(w)
            a+=w*w+2*min(w*v,w*u)
            b+=w*w+2*max(w*v,w*u)
            extra+=max(0,v*v-price,u*u-price)
        seed.append((a,b))
        zero.append(extra)
    return seed,zero


def group(X,Z,Y,seed,price,tasks,dense):
    if dense:X=dense_coordinates(X)
    extra=[ceilroot(k*U*U)for k in range(1,6)]
    block=[]
    for row in X:block+=pack(row)+extra
    block+=pack(flatten(Z))+pack(O[:,:48].flat)+[floor(a*U) for a,b in seed[:48]]+pack(flatten(Y))
    block+=[floor(price*U),int(dense),len(tasks)]
    for i,k,cap,ids in tasks:
        block.extend([i,k,floor(cap*U),len(ids)]+ids)
    return ' '.join(map(str,block))+'\n'


def control(key,far):
    if far:
        return 4,F(2,100),{6:1,14:4,31:19,35:9,42:2}
    if key=='627':
        return 5,F(18,1000),{6:6,31:38,34:2,35:6,45:1}
    return 5,F(17,1000),{6:5,31:35,34:1,35:7,45:2}


def prune(X,Z,Y,k,price,seed,beta):
    # Rigorous derivative envelopes, recomputed in integer units.
    varying=[j for j,col in enumerate(zip(*X)) if max(col)>min(col)]
    pairs=[(1,5),(0,3)]
    norms=[audit['norm_cap']([(a-b)**2 for a,b in zip(X[t],X[r],strict=True)],k)for t,r in pairs]
    coeff={}
    for j in varying:
        for q in (2,3):
            values=[w[q]*x[j] for x,w in zip(X,Y,strict=True)]
            coeff[j,q]=[floor(v*U)for v in values],[ceil(v*U)for v in values]
    def A(j,dist):
        total=0
        for q in (2,3):
            lo,hi=coeff[j,q]
            a=min(lo[7],0);b=max(hi[7],0)
            for (t,r),wid in zip(pairs,dist,strict=True):
                w=min(max(-lo[t],hi[t]),max(-lo[r],hi[r]))
                slack=(w*wid+U-1)//U
                a+=max(min(0,lo[t])+min(0,lo[r]),min(0,lo[t]+lo[r])-slack)
                b+=min(max(0,hi[t])+max(0,hi[r]),max(0,hi[t]+hi[r])+slack)
            total+=max(-a,b)**2
        return F(total,U*U)

    rt=F(ceilroot(ceil(price*U*U)),U)
    tasks=[]
    for i in range(48):
        t=beta[i]+price*k
        extra=sum(max(price,2*abs(F(w))*rt)for w in O[2:,i])
        den=seed[i][1]+t+extra+RAD**2
        assert den>price
        dist=[min(U,ceil(U*F(77,100)*(abs(Z[r][i]-Z[s][i])+RAD*v)))
              for (r,s),v in zip(pairs,norms,strict=True)]
        ids=[j for j in varying if A(j,dist)*den>=price]
        tasks.append((i,k,t,ids))
    return tasks


def create(key,far):
    X,Z,hs=reference(key)
    Y,b=y_for(far)
    cutoff,price,offsets=control(key,far)
    seed,zero=baseline(Y,Z,price)
    beta=[max(F(offsets.get(i,0),1000),zero[i])for i in range(48)]
    root=RAD**2-2*b+sum(u for a,u in seed)-sum(F(q)**2 for q in O.flat)
    intercept=root+sum(beta)+zero[-1]
    minimum=ceil(-intercept/price)
    assert minimum>0
    result=dict(price=str(price),offsets=[ceil(v*10**9) for v in beta],
                ideal_zero=float(root),bound=float(intercept+price*(minimum-1)),
                minimum=minimum,cutoff=cutoff)
    one=[(i,5,beta[i]+cutoff*price,[])for i in range(48)]
    small=[]
    for k in range(1,cutoff):small+=prune(X,Z,Y,k,price,seed,beta)
    panels=[]
    for mode,tasks in [(True,one),(False,small)]:
        panels.append((mode,tasks,group(X,Z,Y,seed,price,tasks,mode)))
    return result,panels
