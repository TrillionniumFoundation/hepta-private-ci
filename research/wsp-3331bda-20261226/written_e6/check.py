"""Source, state, full-table, signed certification and held-out consistency."""
import json
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as F
from statistics import median
ROOT=Path(__file__).resolve().parent


def digest(o):
    return sha256(json.dumps(o,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()


def main():
    t,p,r = (json.loads((ROOT/file).read_bytes()) for file in
             ('training.json','proof.json','results.json'))
    assert not r['deployed'] and not r['smoke']
    micro = json.loads((ROOT/'micro.json').read_bytes())
    assert micro['weights']==r['selected_weights']
    assert micro['source']==sha256((ROOT/'micro.py').read_bytes()).hexdigest()
    rounding = json.loads((ROOT/'rounding.json').read_bytes())
    assert rounding['plan_seal']==r['seal']
    assert rounding['source']==sha256((ROOT/'rounding.py').read_bytes()).hexdigest()
    for name,rec in rounding['panels'].items():
        c = rec['counts']
        assert c['paths']==r['panels'][name]['counts']['paths']
        assert c['paths']==sum(c.get('bp_'+k,0) for k in ('more','less','equal'))
        assert c.get('written_more',0)==0 and rec['max_absolute_rounding']<1.e-13
    for obj in t,r:
        for name,want in obj['sources'].items():
            assert sha256((ROOT/name).read_bytes()).hexdigest()==want
    assert p['source']==sha256((ROOT/'exact.py').read_bytes()).hexdigest()
    assert F(p['max_output_error']) < F(1,128)
    assert t['summary']['rows']==165888 and t['summary']['positives']==90
    rows=[(t['written'],p['proofs']['written'])]
    for row in t['seeds']:
        base = row['results']
        assert base['bp']['saved'][:-1]==base['bp_bias']['saved'][:-1]
        for k,v in base.items():
            rows.append((v,p['proofs'][str(row['seed'])][k]))
    for item,proof in rows:
        assert len(item['saved'])==13 and digest(item['saved'])==item['sha256']
        assert proof['checked']==165888 and item['wrong']==proof['errors']
        assert item['accepted']==(item['wrong']==0)
        assert F(proof['min_abs_exact'])>0
    assert p['verified_models']==len(rows)
    receipts = dict(written=t['written'],**t['seeds'][0]['results'])
    weights = {'rule':None,**{k:v['saved'] for k,v in receipts.items()}}
    assert t['seeds'][0]['seed']==r['weights_seed']
    assert digest(weights)==r['selected_weights']
    assert r['accepted']=={k:v['accepted'] for k,v in receipts.items()}
    panels = {k:{a:x for a,x in y.items() if a!='scores'} for k,y in r['panels'].items()}
    assert digest([r['sources'],weights,r['accepted'],panels])==r['seal']
    n = 0
    for dataset in r['panels'].values():
        for laws in dataset['scores'].values():
            assert laws['rule']==laws['legacy']==laws['written']==laws['bp_bias']==laws['hard_bp']
            assert laws['streaming']==laws['bp_fallback']
            for name,row in laws.items():
                x = row['metrics']
                assert abs(x['J']-x['mean']+.25*x['CVaR95']+.01*x['calls'])<1.e-13
                assert x['accuracy']==laws['e6']['metrics']['accuracy']
                if name!='e6':
                    assert x['calls']==laws['streaming']['metrics']['calls']
                n += 1
    for rec in r['timing']['service'].values():
        assert rec['median_us']==median(rec['round_us'])
    print('Validated',len(rows),'readouts,',n,'held-out metric rows and sealed plans.')


if __name__=='__main__':
    main()
