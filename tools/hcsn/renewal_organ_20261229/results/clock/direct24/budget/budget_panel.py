"""Fixed intent. Paired trials include damage relative to previously correct cases."""
from pathlib import Path
import numpy as np
import hashlib,json
from r2_assign import m,open_fields,save,sha,draw,initial,trace,need,families
import r2_panel as stat
from r2_newpanel import comparison

SEED=631717038607
N=262144
CHUNK=4096
PIN='7aba17a40792b90f1f9430d3d7b92a750a76b450c545ebf4d6871cbed063d933'
TESTS=36

def fixed(path):
    raw=path.read_bytes()
    need(sha(raw)==PIN,'budget')
    v=json.loads(raw)['results']
    out={}
    for rep in ('hcsn','ewma'):
        item=v[rep]
        best=item['best']
        need(not item['unknown']and best['cost']==min(z['cost']for z in item['feasible']),'selection')
        need(best['keys']==[12010051,12010054,12010055,12010057],'match training intent')
        w=m.frozen_field(np.array(best['field']))
        need(np.array_equal(w[0],-w[1]),'center')
        out[rep]=w
    return out

def guarded(pred,prior,target):
    d=comparison(pred,prior,target)
    # Y = 0.02 * original_correct - lost. E[Y] > 0 gives conditional loss < 2%.
    n=prior.sum(axis=1,dtype='i1')
    a=(prior&~pred).sum(axis=1,dtype='i1')
    counts=np.bincount(3*n+a,minlength=9)
    support=np.arange(9)
    values=(.02*(support//3)-(support%3))*.5
    log=stat.evidence(values,counts,0.)
    d['conditional']=dict(counts=counts.tolist(),log_e=log,passed=bool(log>=np.log(stat.LIMIT)))
    d['all_pass']=d['passes'] and d['conditional']['passed']
    return d

def run(out,base,book):
    chosen=fixed(book)
    root=open_fields(base)
    state,decays=initial()
    rng=np.random.default_rng(SEED)
    record={}
    h=hashlib.sha256()
    stat.LIMIT=TESTS*20
    for law in families:
        seq={};ties={}
        for _ in range(N//CHUNK):
            x,y=draw(rng,CHUNK,law)
            h.update(x.tobytes());h.update(y.tobytes())
            a,b=trace(x,state,decays)
            t=np.concatenate([y,-y])
            for key,u in [('hcsn',a),('ewma',b)]:
                f=m.features(np.concatenate([u,-u]))
                for kind,w in [('edit',chosen[key]),('prior',root['prior_'+key])]:
                    tag=key+'_'+kind
                    z=m.score(w,f)
                    need(np.array_equal(z[:CHUNK],-z[CHUNK:]),'symmetry')
                    hit=((z>0)==(t>0)).reshape(2,CHUNK).T.copy()
                    seq.setdefault(tag,[]).append(hit)
                    ties[tag]=ties.get(tag,0)+int((z==0).sum())
        v={k:np.concatenate(q)for k,q in seq.items()}
        tests={k:guarded(v[k+'_edit'],v[k+'_prior'],.05 if law.kind=='static'else -.02)
               for k in chosen}
        record[law.name]=dict(tests=tests,ties=ties,correct={k:int(z.sum())for k,z in v.items()},
            hashes={k:sha(np.packbits(z).tobytes())for k,z in v.items()})
        print(law.name,flush=True)
    save(out,'budget_panel.json',dict(n=N,seed=SEED,chunk=CHUNK,program=sha(Path(__file__).read_bytes()),
        sample=h.hexdigest(),limit=stat.LIMIT,book=PIN,results=record,
        pass_all={k:all(z['tests'][k]['all_pass']for z in record.values())for k in chosen}))
