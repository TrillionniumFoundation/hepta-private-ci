"""Uniform separation with a single arbitrary grid fault in the first layer."""
from exact import *
from subprocess import run,PIPE
import tempfile


def build_switch(folder):
    exe=Path(folder)/'all'
    run(['g++','-std=c++17','-O3','-Wall','-Wextra','-Werror',
         str(HERE_I/'switch.cpp'),'-o',str(exe)],check=True)
    return exe


def switches(exe,net,X,bits=36):
    a=joined(net)
    assert max(np.max(abs(v))for v in (a,X))<=1.
    data=[len(X),bits]
    for v in (X,a):data.extend(np.rint(v*2**49).astype(np.int64).ravel())
    z=run([str(exe)],input=(' '.join(map(str,data))+'\n').encode(),stdout=PIPE)
    msg=z.stdout.decode().split()
    if z.returncode:
        assert msg[0]=='collision'
        return dict(proved=False,collision=list(map(int,msg[1:])))
    assert msg[0]=='separated'
    return dict(proved=True,examined=int(msg[1]),refined=int(msg[2]),tol=int(msg[3]))


def cross_row(integer,X,bits):
    n=len(integer)
    table=np.vstack((integer,-integer))
    tol=7
    count=0
    for s in energy_groups(X):
        for triple in combinations(s,3):
            for shifts in product((0,tol+1),repeat=3):
                bins=(table[:,triple]+shifts)//(2*tol+2)
                for i,j in blocks(bins):
                    a,b=i%n,j%n
                    ok=((i<n)!=(j<n))&(a//len(WORDS)!=b//len(WORDS))
                    a,b=a[ok],b[ok]
                    bad=np.flatnonzero((abs(integer[a]+integer[b])>tol).sum(1)<4)
                    if len(bad):
                        return dict(proved=False,pair=[int(a[bad[0]]),int(b[bad[0]])])
                    count+=len(a)
    return dict(proved=True,compared=count,tolerance=tol,bits=bits)


def same_row(T,A,bits):
    # For each pair of alterations on the same row, a measurement shifts by
    # (a+b)(2z+a+b). Take the closest possible 2z of any row at each probe.
    s=44
    q=np.vstack((np.zeros((1,len(T.T)),dtype=np.int64),cells(A,s,D**2)))
    terms=cells(2*T,s,D**2)
    n=len(q)
    identity=[(0,0),*WORDS]
    lookup={p:j for j,p in enumerate(identity)}
    opposite=np.asarray([lookup[k,-m]for k,m in identity])
    active=0
    for start in range(0,n,64):
        rr=np.arange(start,min(n,start+64))
        cc=np.arange(n)
        include=(cc[None,:]>=rr[:,None])&(cc[None,:]!=opposite[rr,None])
        strikes=np.zeros(include.shape,np.int8)
        for j,z in enumerate(terms.T):
            y=q[rr,j,None]+q[None,:,j]
            v=np.sort(z)
            loc=np.searchsorted(v,-y)
            gap=np.minimum(abs(y+v[np.maximum(0,loc-1)]),abs(y+v[np.minimum(len(v)-1,loc)]))
            t=np.maximum(0,abs(y)-1)
            u=np.maximum(0,gap-2)
            strikes+=(u>0)&(t>((1<<(2*s-bits))*6)//np.maximum(u,1))
        bad=np.argwhere(include&(strikes<4))
        if len(bad):
            j,k=bad[0]
            return dict(proved=False,pair=[identity[rr[j]],identity[k]],count=int(strikes[j,k]))
        active+=int(include.sum())
    return dict(proved=True,unordered=active,bits=bits)


def universal(net,X,bits=36):
    t=dyadic(joined(net))
    x=dyadic(X)
    pre=t@x.T
    delta=x[:,KEY].T*MUL[:,None]*(D//32)
    direct=delta[None,:,:]*(2*pre[:,None,:]+delta[None,:,:])
    levels=cells(direct,bits,D**4).reshape(-1,len(X))
    return dict(same=same_row(pre,delta,bits),cross=cross_row(levels,X,bits))


if __name__=='__main__':
    cfg,_=make_parent(0)
    net=cfg['network']
    with tempfile.TemporaryDirectory(dir=HERE_I)as folder:
        exe=build_switch(folder)
        for n in (7,8):
            _,X,_=choose(cfg,n)
            print(n,switches(exe,net,X),flush=True)
        print(universal(net,X),flush=True)
