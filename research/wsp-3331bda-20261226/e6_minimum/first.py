"""The first qualifying new case, selected before seeing any model score."""
from core import *
from certify_lower import (verify_states,STATES,rays,maxsum,omitted,math,tempfile,subprocess)
from fresh import panels_new,hash_all
from search import beam,tune
from upper import public_witness,gradient


def first():
    report=json.loads((HERE/'fresh.json').read_bytes())
    assert report['source']==hash_all()
    index=report['results']['near']['first']
    assert index==next(x['index'] for x in report['results']['near']['cases'] if x['same'])
    p=panels_new()['near'][index]
    t=plan(p)[0]['reduced'][0][1]
    c=features(p,t)
    verify_states(p,t,c)
    return index,p,t,c


def prove(c,exe,far,K):
    X=c.features[STATES]
    Z=c.pre[STATES]
    y,rhs,caps=rays(far)
    V=y.T@c.hidden[STATES]
    root=R**2+np.sum(V*(V+2*O))-2*rhs
    upper=maxsum(caps)+root
    assert upper[K]<-1.e-4
    S=((V+O)**2).sum(0)[:48]
    varying=np.flatnonzero(np.ptp(X,axis=0)>0)
    tasks=[]
    for k in range(1,K+1):
        prior=np.zeros(48) if k==1 else caps[:,k-2]
        cap=caps[:,k-1]
        omit=omitted(X,Z,y,k)*(S+cap+R*R)[:,None]<(cap-prior-1.e-5)[:,None]
        for i in range(48):
            ids=[int(j) for j in varying if not omit[i,j]]
            tasks.append((i,k,cap[i],ids))
    lines=[' '.join(' '.join(map(str,a.ravel())) for a in (X,Z,O[:,:48],y))]
    for i,k,cap,ids in tasks:
        lines.append(f'{i} {k} {cap} {len(ids)} '+' '.join(map(str,ids)))
    out=subprocess.run([str(exe)],input='\n'.join(lines)+'\n',text=True,capture_output=True,check=True)
    cert=[]
    checked=0
    for line,(i,k,cap,ids) in zip(out.stdout.splitlines(),tasks,strict=True):
        if line.startswith(('failed','violation')):
            break
        a,b,passed,supports,calls,peak,depth=map(int,line.split())
        assert (a,b,passed)==(i,k,1)
        assert supports==sum(math.comb(len(ids),j) for j in range(k+1))
        cert.append((i,k,supports,calls,peak,depth))
        if i==47: checked=k
    return dict(excluded=checked,bound=upper.tolist(),supported=sum(x[2] for x in cert),
                boxes=sum(x[3] for x in cert),seal=tag(cert))


def run():
    index,p,t,c=first()
    rows={}
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        exe=HERE/folder/'bound'
        subprocess.run(['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off',
                        str(HERE/'bound.cpp'),'-o',str(exe)],check=True)
        for name,far in [('large',True),('small',False)]:
            rows[name]=prove(c,exe,far,3)
    levels=beam(c)
    info=[]
    for level in levels[3:]:
        choices=[]
        for positions,(cost,values) in level:
            x,vals,_=tune(c,positions,values)
            choices.append((float(x@x),x,positions,vals))
        value,x,positions,vals=min(choices,key=lambda z:z[0])
        proof=public_witness(p,t,x)
        g=gradient(p,t,c,[divmod(j,86) for j in positions])
        info.append(dict(n=len(positions),cost=float(np.sqrt(value)),direct=proof,
                         gradient=g,values=vals.tolist()))
        if proof:
            break
    return dict(index=index,certificate=rows,construct=info,source={
        f:digest(HERE/f) for f in ('first.py','fresh.json','upper.py','bound.cpp')})


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
