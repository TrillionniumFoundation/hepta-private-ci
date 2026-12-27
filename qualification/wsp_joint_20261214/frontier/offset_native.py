"""Verify six-day controller offsets with the independent aggregate HIA gate."""
import json
import subprocess
from pathlib import Path
import sys
import numpy as np
from scipy.special import softmax
from sweep import load, sha, SCENARIOS
from offset_check import replay


def run(root,binary):
    m=load(root)
    p=m['beta']+m['alpha']*softmax(m['logits'],axis=1)
    trials=json.loads(Path(__file__).with_name('offset_check.json').read_text())['trials']
    known=(m['label']>=0)&np.isfinite(m['pay'][m['ids']]).all((1,2))
    counts=np.bincount(m['ids'][known]//40,minlength=9)[3:]
    records={}
    for name in ['selected','C_midpoint']:
        w=trials[name]['weights']
        # The weight is a control intercept. There is no change to any PRICE F32 word.
        digest=sha(np.asarray(w,'<f8').tobytes())
        data=np.concatenate([replay(m,p,b,w,False)[1] for b in [1,2]],axis=1)
        assert not data[:,:,3].any()
        records[digest]=data
    results=[]
    for j,(lag,fee) in enumerate(SCENARIOS):
        lines=['candidate\twords\tday\ttotal\tknown\tprice\tcash\tndu']
        for key,x in records.items():
            for i,(cash,ndu,_,_) in enumerate(x[j]):
                lines.append(f'{key}\t0\t{i}\t40\t{counts[i]}\t0\t{round(cash*1e6)}\t{round(ndu*1e6)}')
        payload=('\n'.join(lines)+'\n').encode()
        result=json.loads(subprocess.check_output([binary],input=payload))
        assert result['panel_sha256']==sha(payload) and result['offline_pick'] is None
        assert not result['deployment_authorized'] and result['live_writes']==0
        assert len(result['reports'])==2 and result['known']==counts.sum()
        masks=[]
        for item in result['reports']:
            row=records[item['candidate']][j,:,:2]
            assert (row.sum(0)>0).all()
            actual=np.array(item['delete2_lower_half_micro'][1:])*5e-7
            np.testing.assert_allclose(actual,np.sort(row,axis=0)[:4].sum(0),atol=4.1e-6,rtol=0)
            masks.append(item['reject_mask'])
        results.append(dict(lag_ms=[1,250,1000][lag],fee=fee,mask=masks,panel=sha(payload)))
    return dict(price_f32_changes=0,compared_days=6,scheduled=240,paired=int(counts.sum()),
                mode='aggregate_only',eligible=0,scenarios=results)


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
