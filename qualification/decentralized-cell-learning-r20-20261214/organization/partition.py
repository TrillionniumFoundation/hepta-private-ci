"""Independent tree/owner replay and exhaustive simultaneous disjoint collapses."""
import os,sys,json,csv,itertools,re,hashlib
from collections import Counter,defaultdict
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
import numpy as np
HERE=Path(__file__).resolve().parent
root=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
if not root.exists():root=HERE.parent/'r13'
p=root/'wsp'/'cases.npz'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
with np.load(p) as data:
    flags=data['X']
    y,owner,source,fold,prefix=data['Z'].T
X=np.column_stack([flags,np.ones(len(y))])
Y=np.eye(27)[y]
alias=np.unique(flags,axis=0,return_inverse=True)[1]

def parse(txt):
    def descend(i):
        if txt[i]=='.':return None,i+1
        j=txt.index('(',i)
        n=int(txt[i:j])
        a,q=descend(j+1)
        assert txt[q]==' '
        b,s=descend(q+1)
        assert txt[s]==')'
        return (n,a,b),s+1
    tree,k=descend(0)
    assert k==len(txt)
    return tree

def main():
    stats=Counter()
    traces=defaultdict(list)
    details={(int(r['fold']),int(r['seed']),r['path']):r for r in csv.DictReader((HERE/'collapse.csv').open())}
    digest=hashlib.sha256()
    for row in csv.DictReader((HERE/'folds.csv').open()):
        f,s=int(row['fold']),int(row['seed'])
        t,k=divmod(f,5)
        mask=(source==t)&(fold==k)
        te=np.flatnonzero(mask)
        tr=np.flatnonzero((source!=t)&(fold!=k)&~np.isin(alias,alias[mask])&~np.isin(prefix,prefix[mask]))
        assert len(tr)==int(row['train']) and len(te)==int(row['test'])
        for v in [source,alias,owner,prefix]:assert not set(v[tr])&set(v[te])
        tree=parse(row['learned'])
        # Every node is independently trained on the rows reaching it.
        split,answer,leaves={},{},{}
        def train(path,node,ids):
            x=X[ids]
            w=np.linalg.solve(x.T@x+4*np.eye(62),x.T@Y[ids])
            answer[path]=X[te]@w
            if node is None:
                leaves[path]=len(leaves)
                return
            j,l,r=node
            split[path]=j
            train(path+'0',l,ids[flags[ids,j]==0])
            train(path+'1',r,ids[flags[ids,j]==1])
        train('',tree,tr)
        def predict(cuts):
            route=np.empty(len(te),int)
            out=np.empty((len(te),27))
            def visit(path,rows):
                if path in leaves or path in cuts:
                    route[rows]=leaves.get(path,-1)
                    out[rows]=answer[path][rows]
                    return
                bit=flags[te[rows],split[path]]
                for state in (0,1):visit(path+str(state),rows[bit==state])
            visit('',np.arange(len(te)))
            chosen=out.argmax(1)
            arr=np.column_stack((chosen==y[te],(chosen!=0)&(y[te]==0),((out-Y[te])**2).sum(1)))
            return chosen,route,arr
        a,b,base=predict(set())
        digest.update(a.astype('u1').tobytes())
        digest.update(b.astype('u1').tobytes())
        traces[s].append(base)
        effects={}
        for branch in split:
            delta=predict({branch})[-1]-base
            ht,err,sq=delta.sum(0)
            stored=details[f,s,branch or 'root']
            assert int(ht)==-int(stored['hit']) and int(err)==-int(stored['false'])
            assert abs(sq+float(stored['sq']))<1e-5
            effects[branch]=delta
        for r in range(2,len(split)+1):
            for cuts in itertools.combinations(split,r):
                if any(a.startswith(b) or b.startswith(a) for a,b in itertools.combinations(cuts,2)):continue
                delta=predict(set(cuts))[-1]-base
                assert np.max(np.abs(delta-sum(effects[k] for k in cuts)))<1e-10
                stats['subsets_'+str(r)]+=1
                stats['rows']+=len(te)
        stats['nodes']+=len(split)
        stats['fits']+=1
    report=json.loads((HERE/'results.json').read_text())
    for i,s in enumerate(sorted(traces)):
        ht,err,sq=np.vstack(traces[s]).sum(0)
        main=report['metrics']['learned']['seed'][i]
        assert ht==main[0] and err==main[2] and abs(sq/len(y)-main[4])<1e-6
    assert digest.hexdigest()==report['prediction_digest']
    assert stats['nodes']==len(details) and stats['fits']==100
    return stats

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(main(),sort_keys=True,indent=2))
