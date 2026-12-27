"""Targeted inversion partitions at observational resolution frontiers."""
from resolution import (np,F,g,S,TEST,TEST_SEED,FIT,FIT_SEED,LAWS,worlds,json,HERE,digest,
                        sys,compiled,direct_observe,quotient,BASE,quantized,schedule,
                        meta,sha256,event,rounded,witness)
from core import plan
assert digest(HERE/'resolution.json')=='c86896a06410c435b2e598619e7f605e124bc743ce6c21ae1a0a3ad4488661af'


def identify(name):
    row=json.loads((HERE/'resolution.json').read_bytes())['votes'][name]
    seed=TEST_SEED if row['panel']=='seen' else FIT_SEED
    level=.5 if row['panel']=='half' else 1.
    p=worlds(seed,row['world']+1,level)[-1]
    tree=plan(p,g.BASE)
    k=next(k for k in tree if sha256(k.encode()).hexdigest()==row['digest'])
    assert tree[k]==row['old']
    return schedule(p),json.loads(k),9-2*tree[k]


def deepen(lib,case,root):
    recipe=[0,1,2]*3+[3,0,1,2,3,0,1,2]
    stats=dict(checked=0,leaves=0,max_depth=0,minimum=S)
    def visit(cell,depth):
        a,b=event(lib,rounded(cell.tobytes()),case)
        stats['checked']+=1
        stats['max_depth']=max(stats['max_depth'],depth)
        if a>0:
            stats['leaves']+=1
            stats['minimum']=min(stats['minimum'],a)
            return True
        if depth>=len(recipe) or stats['checked']>=5000:
            return False
        k=recipe[depth]
        l,h=cell[k]
        m=(l+h)/2
        assert m-l==h-m and l<m<h
        left=cell.copy()
        right=cell.copy()
        left[k,1]=right[k,0]=m
        return visit(left,depth+1) and visit(right,depth+1)
    stats['proved']=visit(root,0)
    return stats


def probes():
    prior=json.loads((HERE/'resolution.json').read_bytes())
    y=[direct_observe(quotient(raw)) for raw in
       (BASE['core']['raw'],g.codec.decode(g.E6)['nominal_raw'])]
    desired={'normal':7,'seen':10,'half':13}
    out={}
    with compiled() as lib:
        for label in ('half','normal','seen'):
            b=desired[label]
            unknown=[]
            reports={}
            ids=[name for name,r in prior['votes'].items() if r['panel']==label]
            for name in ids:
                for i,law in enumerate(LAWS):
                    previous=[int(k) for k,entry in prior['detailed'].items()
                              if int(k)<=b and entry[law][name]['status']=='proved']
                    if previous:
                        continue
                    case=identify(name)
                    cell=quantized(y[i],b)
                    info=deepen(lib,case,cell)
                    if not info['proved']:
                        unknown.append(name)
                    print(name,law,b,info,file=sys.stderr,flush=True)
                    reports[name,law]=info
            entry=dict(votes=len(ids),bits=b,unknown=unknown,
                       details=[dict(name=k[0],law=k[1],**v) for k,v in reports.items()])
            if label=='normal' and not unknown:
                opposition={}
                for k,law in enumerate(LAWS):
                    candidates={n:identify(n) for n in ids}
                    cell=quantized(y[k],b-1)
                    opposition[law]=witness(lib,cell,candidates)
                entry['one_less']=opposition
            out[label]=entry
    return dict(**meta('FOCUS.md','focus.py','resolution.json','resolution.py'),panels=out,unit=1/S)


if __name__=='__main__':
    print(json.dumps(probes(),indent=2,sort_keys=True,allow_nan=False))
