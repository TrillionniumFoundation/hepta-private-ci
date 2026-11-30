"""Cross-check donor/sweep disjointness, the endpoint masks, causality, inference and exact paired tests."""
from pathlib import Path
import json
import numpy as np
from scipy.special import expit
from endpoint import ROOT, EXTERNAL, REF, ARMS, Kernel, features, history, risk, design, sha

def independent_test(delta):
    totals=np.zeros(1)
    for d in delta:totals=np.concatenate((totals+d,totals-d))
    return float(np.mean(abs(totals)>=abs(sum(delta))-1e-13))

def main():
    original=json.loads((EXTERNAL/'sources.json').read_text())['records']
    novel=json.loads((ROOT/'additional_sources.json').read_text())['records']
    assert [(r['donor'],r['specimen']) for r in original]==[(r['donor'],r['specimen']) for r in novel]
    assert len({r['donor'] for r in novel})==15
    for a,b in zip(original,novel):
        assert a['nwb_sha256']==b['nwb_sha256']
        assert not {s['sweep'] for s in a['sweeps']}&{s['sweep'] for s in b['sweeps']}
        assert b['excluded_original_sweeps']==sorted(s['sweep'] for s in a['sweeps'])
    w=dict(np.load(ROOT/'weights.npz'));base=dict(np.load(REF/'weights.npz'));kernel=Kernel()
    rng=np.random.default_rng(106);cur=rng.normal(122,50,160);events=rng.binomial(1,.05,160)
    alt=cur.copy();alt[69:]+=rng.normal(100,140,len(alt)-69);ev=events.copy();ev[69:]=1-ev[69:]
    end={}
    for arm in ARMS:
        pred=[]
        for xx,yy in ((cur,events),(alt,ev)):
            r,y=features(xx,yy);z=np.clip((r-base['mean'])/base['scale'],-8,8)
            added=history(r) if arm=='history' else None if arm=='glm' else kernel(z,arm)
            raw=z if added is None else np.column_stack((z,added))
            d=design(raw,w[arm+'_mean'],w[arm+'_sd'])[0];pred.append(expit(d@w[arm+'_beta']))
        e=float(np.max(abs(pred[0][:70]-pred[1][:70])));assert e==0;end[arm]=e
    event_law=0.
    for _ in range(1000):
        y=rng.binomial(1,.09,40);p=rng.uniform(.001,.28,40)
        hits=np.flatnonzero(y);j=hits[0] if len(hits) else 40
        exact=np.prod(1-p[:j])*(p[j] if j<40 else 1)
        mask=risk(y);ber=np.prod(np.where(y[mask]>0,p[mask],1-p[mask]))
        event_law=max(event_law,abs(ber-exact))
    assert event_law<2e-15
    counts={};max_diff=0
    for name in ('previous','new'):
        r=json.loads((ROOT/(name+'_sweeps.json')).read_text());rows=r['per_donor']
        assert all(len(x)==r['donors'] for x in rows.values())
        for arm in ARMS:
            for m in ('nll','cdf_mse'):
                avg=np.mean([ex[m] for ex in rows[arm].values()]);assert abs(avg-r['summary'][arm][m])<1e-14
                if arm!='american_put':
                    d=[r1[m]-rows[arm][i][m] for i,r1 in rows['american_put'].items()]
                    value=independent_test(d);diff=abs(value-r['physical_minus_control'][arm][m]['exact_two_sided_signflip']);max_diff=max(max_diff,diff)
        counts[name]=[r['donors'],r['windows'],r['first_events']]
    assert max_diff==0
    out=dict(panels=counts,new_sweeps=sum(len(r['sweeps']) for r in novel),new_bins=sum(s['bins'] for r in novel for s in r['sweeps']),new_spikes=sum(s['spikes'] for r in novel for s in r['sweeps']),source_nwb_bytes=sum(r['nwb_bytes'] for r in novel),overlapping_sweeps=0,changed_current_and_future_prefix_difference=end,first_event_probability_max_difference=event_law,paired_pvalue_max_difference=max_diff)
    (ROOT/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
