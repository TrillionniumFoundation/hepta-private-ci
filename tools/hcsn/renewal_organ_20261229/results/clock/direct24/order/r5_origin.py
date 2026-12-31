"""Check both frozen sign paths, three direct fields, and nominal new cursor on synthetic trajectories."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_origin as o
import r5_live as v
import r5_ewma as e
from r2_assign import m,open_fields
from r2_vec import trace,initial
from r5_check import direct,group
def run():
    seeds=(840695014,)
    fields=open_fields(o.ROOT)
    w=v.load()
    ew=json.loads((HERE/'r5_ewma_weights.json').read_bytes())
    ewma=bytes.fromhex(ew['u8_hex'])
    assert hashlib.sha256(ewma).hexdigest()=='01f4ac5a64993df00023eeb99b487240cd6025d8bb2e994d621cd559b428c7e0'
    table,decays=initial()
    cells=o.load_cells()
    assert np.array_equal(o.table()[:,:,:,:2],table)
    assert decays[0]==0.6872892789255282
    count=0;calls=0;gap=0.;minimum=1.;changes=[0,0,0]
    rng=np.random.default_rng(seeds[0])
    for n in (64,96,128):
        for batch in range(2):
            X=rng.choice(np.array([-1,1],'i1'),(12,n))
            X=np.vstack([X,-X])
            a,b=trace(X,table,decays)
            for j,x in enumerate(X):
                bank=m.ObservationBank(cells)
                y=0
                for u in x:
                    inp=rng.uniform(-1,1,size=32);inp[0]=u
                    bank.observe(inp);y=v.feed(y,int(u))
                m0=bank.terminal()
                calls+=m0['core_calls']
                signs=[]
                for name,z in [('hcsn',a[j]),('ewma',b[j])]:
                    delta=float(np.max(abs(m0[name]-m.features(z))))
                    gap=max(gap,delta)
                    score=m.score(fields['prior_'+name],m0[name])
                    minimum=min(minimum,float(abs(score)))
                    assert delta<1.e-13 and (score>0)==(z[0]>0)==(m0['baselines'][name+'_fast']>0)
                    signs.append(1 if score>0 else -1)
                s=x.tolist()
                c=s[:48].count(1);d=sum(u!=q for u,q in zip(s[:47],s[1:48]))
                q=s[-16:].count(1);k=sum((u==1)<<i for i,u in enumerate(s[-1:-5:-1]))
                for i,(prior,field) in enumerate(((signs[0],w),(signs[1],w),(signs[1],ewma))):
                    direct(y,n,c,group(c,d),q,k,prior,field)
                    changes[i]+=int(v.act(y,prior,field)!=prior)
                count+=1
    return dict(samples=count,cell_invocations=calls,decay=decays[0],vote_checks=count*2,changes=changes,
            edited_checks=count*3,max_feature_gap=gap,minimum_abs_prior=minimum,seed=seeds[0],origins=o.PINS)
if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True))
