"""Evaluate both ex-ante harmonic and conditional-utility averages on all original groups."""
from pathlib import Path
import hashlib
import json
import sys
from fractions import Fraction as F
import math


def main(root,out):
    load=lambda p:json.loads(p.read_bytes())
    src=root/'joint-head-control-v1/all-public-560-transfer-v1/actual'
    end=load(src/'RESULT.json')
    source=[src/f'group-{i:03d}.json' for i in range(560)]
    rows=[load(p) for p in source]
    assert len(set(r['group'] for r in rows))==560 and sum(r['calibration'] for r in rows)==1
    def agg(rs):
        mass=[F(int(r['prior'][0]),int(r['prior'][1])) for r in rs];tot=sum(mass)
        weights=[float(q/tot) for q in mass];result={}
        for arm in ('original','trained'):
            result[arm]={}
            for k in ('R_U','R_RB','text_NLL','U_plugin','U_RB_plugin'):
                x=[r['scores'][arm][k] for r in rs]
                result[arm][k]=math.fsum(w*y for w,y in zip(weights,x))
                if k.startswith('U'):
                    result[arm]['ex_ante_'+k]=1/math.fsum(w/y for w,y in zip(weights,x))
        result['difference']={k:result['trained'][k]-v for k,v in result['original'].items()}
        result['probability_mass']=str(tot)
        return result
    data={'all':agg(rows),'outside_calibration':agg([r for r in rows if not r['calibration']]),
          'masks':{str(m):agg([r for r in rows if r['mask']==m]) for m in range(1,16)},
          'group_sha256':[hashlib.sha256(x.read_bytes()).hexdigest() for x in source]}
    for k in ('all','outside_calibration'):
        assert abs(data[k]['difference']['R_RB']-end[k]['weighted_trained_minus_original']['R_RB'])<1e-12
    out.write_text(json.dumps(data,indent=2)+'\n')
    print(data['outside_calibration']['difference'],flush=True)


if __name__=='__main__':main(*(Path(p) for p in sys.argv[1:]))
