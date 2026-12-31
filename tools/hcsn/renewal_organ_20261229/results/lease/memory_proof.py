"""Verify finite feature hull certificates without a solver, including materialized readout error."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from memory_field import BASE,BASE_ID,parent,copy_host,child,event,sha,np,json
from fractions import Fraction as Q

def exact(X,t,pr):
    ix=pr['columns'];mix={int(k):Q(v)for k,v in pr.get('mix',pr.get('intersection')).items()}
    assert all(0<=k<len(t)and v>=0 for k,v in mix.items())
    assert sum(mix.values())==1 and sum(int(t[k])*v for k,v in mix.items())==0
    def term(row,col):return Q(float(X[row,col]))*int(t[row])
    hi=max(abs(sum(term(k,j)*v for k,v in mix.items()))for j in ix)
    assert hi==Q(pr['upper'])
    if hi==0:
        assert 'intersection'in pr
        return {'intersection':True,'support':len(mix)}
    w=np.asarray(pr['weights'],dtype='<f4')
    assert w.tolist()==pr['weights']and all(j in ix or j==70 for j in np.flatnonzero(w))
    wt={j:Q(float(w[j]))for j in np.flatnonzero(w)}
    norm=sum(abs(v)for j,v in wt.items()if j!=70)
    signs=[sum(term(k,j)*v for j,v in wt.items())for k in range(len(t))]
    # Conservative 142 rounded operations, no underflow effect beyond the additive bound.
    gamma=Q(142,2**53-142)
    max_mass=max(sum(abs(term(k,j)*v)for j,v in wt.items())for k in range(len(t)))
    safety=(gamma*max_mass+Q(1000,2**1022))/norm
    lo=min(signs)/norm
    assert lo==Q(pr['lower'])and safety<lo<=hi
    return dict(certified=float(lo-safety),upper=float(hi),rounding_allowance=float(safety),
        support=len(mix),ratio=float((lo-safety)/hi))
def walk(m,native,h):
    states={():m.initial()};J=[];bits=[];out=[]
    for n in range(1,h+1):
        for k in range(1<<n):
            seq=tuple(map(int,format(k,'0%db'%n)))
            state=states[seq[:-1]]
            _,s,_=m.step(event(seq[-1]),state,elapsed=1.,native=native)
            y,s,x=m.step(event(None),s,elapsed=1.,native=native)
            assert s.cursor==2*n and s.physical_time==2*n and s.receipt==0 and s.receipt_cursor==-1
            states[seq]=s;J.append(x);out.append(y)
            bits.append([2*seq[-1]-1,2*(seq[-2]if n>1 else 0)-1])
    return np.array(J),np.array(bits),np.array(out)
def run(src,folder):
    m=parent(src)
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    h=NativeAffineStep(folder)
    doc=json.loads((BASE/'memory_weights.json').read_bytes())
    assert doc['parent']==BASE_ID and doc['core']==m.core_id
    P=doc['projections']
    assert all(v['columns']==list(range(x,y))for k,x,y in [('joint',0,68),('hidden',0,64),('theta',64,68)]for v in P[k])
    row=child(m,P['joint'])
    col=child(m,P['joint'],(0,))
    old=child(m,P['joint'],(1,))
    assert doc['versions']=={k:v.identity for k,v in [('row',row),('column',col),('older',old)]}
    row2=type(row).loads(row.dumps())
    assert row2.identity==row.identity
    a,t,z=walk(row2,h,8)
    b,v,y=walk(m,h,8)
    cols=[j for j in range(28)if j not in(4,5)]
    assert np.array_equal(a,b)and np.array_equal(t,v)and np.array_equal(y[:,cols],z[:,cols])
    assert sha(a.astype('<f8').tobytes())==doc['features']and sha(t.astype('<i2').tobytes())==doc['spec']
    assert (z[:,4:6]*t>0).all()
    proof={k:[exact(a,t[:,j],p)for j,p in enumerate(proj)]for k,proj in P.items()}
    w=row.readout[4:6].astype('<f8')
    def errors(Y,T=t):return (Y*T<=0).sum(0).tolist()
    zero=a.copy();zero[:,64:68]=0.
    base=walk(copy_host(row),None,10)
    assert np.array_equal(base[0][:len(a)],a)
    long={str(j):errors(base[2][2**j-2:2**(j+1)-2,4:6],base[1][2**j-2:2**(j+1)-2])for j in range(9,11)}
    timing={}
    from memory_field import graph
    for dt in (0.,.5,.99,.999,1.,1.001,1.01,2.,10.):
        x,u,g=graph(copy_host(row),8,elapsed=dt)
        assert np.array_equal(t,u)
        timing[str(dt)]=errors(g[:,4:6])
    ratios=[proof['joint'][k]['certified']/proof['hidden'][k]['upper'] for k in range(2)]
    empty=errors(np.broadcast_to(row.step(event(None),native=h)[0][4:6],t.shape))
    return dict(hia_calls=h.calls,library=h.receipt['build']['artifact_sha256'],verified=proof,lower_ratio=ratios,
      no_register=True,prefixes=len(t),timestamps=timing,errors=errors(z[:,4:6]),old_errors=errors(y[:,4:6]),
      preserved_scalars=len(t)*len(cols),retained_features=a.size,off_theta_errors=errors(zero@w.T),
      empty_probe_errors=empty,
      beyond_contract=long,child_identity=row2.identity,readout=sha(row2.readout.tobytes()))
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
