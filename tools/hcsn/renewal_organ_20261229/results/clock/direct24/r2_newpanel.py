"""Registered evaluation including displacement of formerly correct predictions."""
import hashlib,math,time,json
from pathlib import Path
import numpy as np
from r2_assign import m,open_fields,save,sha,draw,initial,trace,need,families
from r2_cubic import load
import r2_panel as stat
N=262144
TESTS=36
SEED=76123360295
CHUNK=4096

def comparison(pred,orig,goal):
    # Keep the individual pair members until harm and net gain have been computed.
    x=pred.sum(axis=1,dtype='i1');y=orig.sum(axis=1,dtype='i1')
    bad=(orig&~pred).sum(axis=1,dtype='i1')
    z=stat.compare(x,y,goal)
    w=stat.compare(np.zeros_like(x),bad,-.02)
    fix=int((pred&~orig).sum())
    loss=int(bad.sum())
    need(fix-loss==int(x.sum())-int(y.sum()),'decomposition')
    return dict(net=z,negative_harm=w,repairs=fix,damage=loss,original_correct=int(y.sum()),
            damage_over_original=loss/int(y.sum()),passes=z['passed']and w['passed'])

def run(d,src,cubic):
    stat.LIMIT=20*TESTS
    f=open_fields(src);g=load(cubic)
    bank,decays=initial()
    trials=(('hcsn','shape'),('ewma','shape'),('ewma','scaled'))
    results={};obs=hashlib.sha256();rng=np.random.default_rng(SEED)
    start=time.process_time()
    for law in families:
        streams={};err=0.;smallest=1.
        for j in range(N//CHUNK):
            x,y=draw(rng,CHUNK,law)
            obs.update(x.tobytes());obs.update(y.tobytes())
            h,e=trace(x,bank,decays)
            for rep,u in (('hcsn',h),('ewma',e)):
                design=m.features(np.concatenate([u,-u]))
                truth=np.concatenate([y,-y])
                for key,w in [('prior',f['prior_'+rep]),('old',f['coupled']),*g.items()]:
                    z=m.score(w,design)
                    need(np.array_equal(z[:CHUNK],-z[CHUNK:]),'symmetry')
                    out=((z>0)==(truth>0)).reshape(2,CHUNK).T.copy()
                    streams.setdefault(rep+'_'+key,[]).append(out)
                    if rep=='hcsn' and key=='shape':
                        f0,r,s,t=u.T
                        factored=f0*(1+8192*(f0+r)**2)-(5/16)*s-(3/4)*t
                        err=max(err,float(np.abs(factored-z[:CHUNK]).max()))
                        smallest=min(smallest,float(np.abs(z).min()))
                        need(np.array_equal(factored>0,z[:CHUNK]>0),'factorization decision drift')
        a={k:np.concatenate(v)for k,v in streams.items()}
        target=.05 if law.kind=='static'else -.02
        tests={rep+'_'+k:comparison(a[rep+'_'+k],a[rep+'_prior'],target)for rep,k in trials}
        change={}
        chosen=a['hcsn_shape']
        for tag in ('hcsn_old','hcsn_flat','ewma_shape','ewma_scaled'):
            prev=a[tag]
            change[tag]=dict(repair=int((chosen&~prev).sum()),loss=int((prev&~chosen).sum()))
        results[law.name]=dict(tests=tests,correct={k:int(v.sum())for k,v in a.items()},
          hashes={k:sha(np.packbits(v).tobytes())for k,v in a.items()},
          max_rounding=err,minimum_magnitude=smallest,hcsn_shape_vs=change)
        print('finished',law.name,flush=True)
    save(d,'cubic_results.json',dict(results=results,n=N,chunk=CHUNK,seed=SEED,family_tests=TESTS,
        limit=stat.LIMIT,sample=obs.hexdigest(),program=sha(Path(__file__).read_bytes()),
        admitted={t:all(v['tests'][t]['passes']for v in results.values()) for t in tests}))
    print('cpu',time.process_time()-start)
