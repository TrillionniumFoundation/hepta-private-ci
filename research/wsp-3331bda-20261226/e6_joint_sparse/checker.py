"""Generate and run the exact hidden-row bounds with a word charge."""
from problem import *
from cardinality import modified_cpp,pack,dot,flatten,baseline,header
import tempfile,subprocess

ORDER=(0,7,3,5,1,6,2,8)


def kernel():
    src=modified_cpp()
    inject=(ROOT/'planes.cpp').read_text()
    edits=[
      ('L=5','L=8'),('bounded(1,5)','bounded(1,L)'),('(9*U)/4','3*U'),
      ('degree==5','degree==L'),('j<5;j++)idx','j<L;j++)idx'),('dense?5:0','dense?L:0'),
      ('level>75','level>112'),
      ('// Bound |sum c(t)',inject+'\n// Bound |sum c(t)'),
      ('Z squared=0,variation[C]={};','''Z center_fee=current;
    I bounds[C][L]={};
    Z squared=0,variation[C]={};'''),
      ('variation[a]+=prod(bound,rad[j]);','variation[a]+=prod(bound,rad[j]);bounds[a][j]=bound;'),
      ('upper_g[j]=p;','upper_g[j]=p;\n        midgrad[j]=down(grad)+mid[j];bounderr[j]=up(residual)+30001;'),
      ('current-=min(prod(penalty,U),sq(lower));','''Z correction=min(prod(penalty,U),sq(lower));
        current-=correction;
        center_fee-=correction;'''),
      ('if(slack>=0){','''if(slack<0&&dense){
        Z var2=0;
        for(int a=0;a<C;a++)var2+=sq(up(variation[a]));
        Z origin=center_fee+charge-prod(target,U)+var2;
        I proposal[L]={};
        if(cut(mid,rad,origin,level,proposal))slack=0;
        else{
            best=-1;
            for(int j=0;j<L;j++){
                I t=mag(midgrad[j]-proposal[j])+bounderr[j];
                for(int a=0;a<C;a++)t+=mul(bounds[a][j],up(variation[a]));
                Z v=prod(rad[j],t+priority[j]/10);
                if(box.hi[j]-box.lo[j]>1&&v>best){best=v;split=j;}
            }
        }
    }
    if(slack>=0){'''),
      ('int cases=int(bounded(1,8192));','''k0=bounded(1,6);
        for(auto &c:basis)for(auto& v:c)v=bounded(-U,U);
        int cases=int(bounded(1,8192));''')]
    for a,b in edits:
        assert src.count(a)==1,a
        src=src.replace(a,b)
    return src


def build(d):
    folder=Path(d)
    (folder/'whole.cpp').write_text(kernel())
    exe=folder/'whole'
    subprocess.run(['g++','-O3','-std=c++17','-Wall','-Wextra','-Werror',
                    str(folder/'whole.cpp'),'-o',str(exe)],check=True)
    return exe


@lru_cache(maxsize=2)
def compress(key):
    X=reference(key)[0]
    vs=[]
    for l in ORDER:
        v=X[l].copy()
        for z in vs:
            s=dot(v,z)/dot(z,z)
            v=[v0-s*z0 for v0,z0 in zip(v,z,strict=True)]
        assert dot(v,v)>0
        vs.append(v)
    L=[];b=[]
    for v in vs:
        sq=dot(v,v)
        radius=F(isqrt(floor(sq*(1<<176))),1<<88)
        assert 0<radius and radius**2<=sq
        L.append([dot(row,v)/radius for row in X])
        b.append([a*radius/sq for a in v])
    L=[list(col) for col in zip(*L,strict=True)]
    for i in ORDER:
        for j in range(86):
            assert sum(L[i][l]*b[l][j]for l in range(len(vs)))==X[i][j]
    assert all(dot(z,z)<=1 for z in b)
    assert all(not dot(z,w) for i,z in enumerate(b)for w in b[:i])
    return [r+[F()]*(86-len(vs)) for r in L],b


def content(key,Y,l,k0,beta,dense=True,subset=range(48)):
    X,Z,hs=reference(key)
    compressed,B=compress(key)
    assert all(not any(row)or t in ORDER for t,row in enumerate(Y))
    assert sum(map(abs,flatten(Y)))<=10
    assert all(a==0 or v for a,v in zip(flatten(Y),pack(flatten(Y)),strict=True))
    if dense:X=compressed
    seed,zero=baseline(Y,Z,l)
    data=[]
    for r in X:
        data+=pack(r)+[ceilroot(i*U*U)for i in range(1,9)]
    data+=pack(flatten(Z))+pack(O[:,:48].flat)+[floor(a*U)for a,b in seed[:48]]+pack(flatten(Y))
    data+=[floor(l*U),int(dense),k0]+pack(flatten(B))
    tasks=[]
    if dense:
        for i in subset:
            tasks.append((i,8,[],beta[i]+k0*l))
    else:
        varying=[j for j,row in enumerate(zip(*X)) if len(set(row))>1]
        assert all(abs(v)<=1 for v in flatten(X))
        for k in range(1,k0):
            for i in subset:
                tasks.append((i,k,varying,beta[i]+k*l))
    data+=[len(tasks)]
    for i,k,ids,value in tasks:
        data +=[i,k,floor(value*U),len(ids)]+ids
    return ' '.join(map(str,data))+'\n',tasks
