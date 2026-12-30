"""Frozen Optdigits-to-Semeion transport. No class values enter any weight calculation."""
from balance import *
import io

def identity():
    here=['balance.py','PROTOCOL_ZH.md','EXTERNAL_ZH.md','external.py','DIAGNOSTIC.json']
    return dict(local={k:digest((HERE/k).read_bytes()) for k in here},optical=t.identity(),
         base=digest((ROOT/'optical/RESULTS.json').read_bytes()),
         matched=digest((ROOT/'optical/COMPARE.json').read_bytes()))


def sample(raw):
    x=np.loadtxt(io.BytesIO(raw),usecols=range(256))
    check(x.shape==(1593,256) and np.isin(x,[0,1]).all())
    return x.reshape(-1,16,16)


def truth(raw):
    y=np.loadtxt(io.BytesIO(raw),usecols=range(256,266))
    check(y.shape==(1593,10) and np.isin(y,[0,1]).all() and (y.sum(1)==1).all())
    return y.argmax(1)


def overlap(width):
    edges=np.linspace(4-width/2,4+width/2,17)
    u=np.arange(8)[:,None]
    m=np.maximum(0,np.minimum(u+1,edges[None,1:])-np.maximum(u,edges[None,:-1]))
    check(abs(m.sum()-width)<1e-10 and np.all(m.sum(1)<=1))
    return m


def adapt(fit,q,centers,ids):
    solve=splu(t.graph(fit))
    b,old,v,report=fitted(fit,centers,ids,solve)
    scores=t.scores(q,centers,ids)
    nbr=neighbors(q,fit)
    return predict(nbr,scores,0,old),predict(nbr,scores,b,v),report


def run(folder,weights):
    check(identity()==json.loads((HERE/'LOCK.json').read_text()))
    d=json.loads((HERE/'DIAGNOSTIC.json').read_text())['arms']
    raw=(folder/'semeion.data').read_bytes()
    img=sample(raw)
    fit=t.sensor((folder/"optdigits.tra").read_bytes(),3823)
    check(digest((folder/"optdigits.tra").read_bytes())==json.loads(
        (ROOT/"optical/RESULTS.json").read_text())['data_sha256'][0])
    halves=np.array_split(sorted(range(len(img)),key=lambda i:digest(f"semeion-half-v1/{i}".encode())),2)
    imgs={k:16*(overlap(8)@img@overlap(k).T) for k in (5,8)}
    seen=set(z.astype('<f8').tobytes() for z in fit)
    overlap_count={k:sum(z.astype('<f8').tobytes() in seen for z in a) for k,a in imgs.items()}
    sources={k:templates(weights,k) for k in ("literal","inherited")}
    out={}
    for arm in t.ARMS:
        x=t.embed(fit,arm)
        q=t.embed(imgs[5],arm)
        x8=t.embed(imgs[8],arm)
        code,ids=sources["inherited"]
        c=t.embed(code,arm)
        src,bal,diag=adapt(x,np.concatenate([q,x8]),c,ids)
        check({**diag,**{k:d['inherited_'+arm][k] for k in ('graph','class_8_only','seed')}}==d['inherited_'+arm])
        entry=dict(source=tuple(v[:len(q)] for v in (src,bal)),
                   wide=tuple(v[len(q):] for v in (src,bal)))
        if arm=="clock":
            p,i=sources["literal"]
            orig,adjust,diag=adapt(x,q,t.embed(p,arm),i)
            check({**diag,**{k:d['literal_clock'][k] for k in ('graph','class_8_only','seed')}}==d['literal_clock'])
            entry["literal"]=(orig,adjust)
        ada=np.zeros_like(bal[:len(q)])
        other=ada.copy()
        reports=[]
        for i,j in (halves,halves[::-1]):
            other[i],ada[i],spec=adapt(q[j],q[i],c,ids)
            reports.append(spec)
        entry["cross"]=(other,ada)
        out[arm]=(entry,reports)
    # First interpretation of label columns in this run.
    y=truth(raw)
    values={}
    for arm,(e,rep) in out.items():
        v={k:compare(y,a,b) for k,(a,b) in e.items()}
        v['support_stats']=rep
        v['half_results']=[{k:compare(y[i],a[i],b[i]) for k,(a,b) in e.items()} for i in halves]
        values[arm]=v
    main=values['clock']
    n=main['source']['after']
    passed=n>main['source']['before']
    controls=n>max([values[k]['source']['after'] for k in t.ARMS[1:]]+[main['literal']['after']])
    crossed=all(a['cross']['after']>max(a['source']['after'],a['cross']['before']) for a in main['half_results'])
    dup={}
    for v,label in zip(img,y):
        dup.setdefault(v.astype("u1").tobytes(),set()).add(int(label))
    return dict(source_digest=digest(raw),n=len(img),duplicates=len(img)-len(dup),
            ambiguous_duplicates=sum(len(k)>1 for k in dup.values()),overlap=overlap_count,
            counts=np.bincount(y).tolist(),balance_pass=passed,controls_pass=controls,
            crossfit_pass=crossed,models=values)

if __name__=='__main__':
    out=identity() if sys.argv[1:]==["identity"] else run(*map(Path,sys.argv[1:]))
    print(json.dumps(out,sort_keys=True,indent=1,allow_nan=False))
