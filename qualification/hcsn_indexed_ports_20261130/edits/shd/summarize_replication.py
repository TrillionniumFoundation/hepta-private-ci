"""Summarize group-held results, preserving each true independent subject and original proof output."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
from scipy.stats import binomtest

root=Path(sys.argv[1]);rep=root/'replication'
subject=[0,1,2,3,6,7,8,9,10,11];rows=[];preds={}
for held in subject:
    records={}
    for arm in ('prices','moments'):
        base=f'tprof_{arm}_forward_{held}';v=json.loads((rep/(base+'.json')).read_text())
        r=v['rows']['8'];records[arm]={'ridge':r['ridge']['held'],'oas':r['oas']['held'],'fit_seconds':r['fit_seconds']}
        with np.load(rep/(base+'_pred.npz')) as f:
            for k in f.files:preds[base+'/'+k]=f[k]
    rows.append({'held_speaker':held,**records,'raw_oas':r['raw_oas']['held'],'count':v['number_held']})
n=np.array([x['count'] for x in rows]);scores={a:np.array([r[a]['oas'] for r in rows]) for a in ('prices','moments')}
scores['raw']=np.array([r['raw_oas'] for r in rows])
agg={k:{'macro':v.mean(),'micro':np.average(v,weights=n)} for k,v in scores.items()}
comparisons={}
for a,b in [('prices','raw'),('moments','raw'),('prices','moments')]:
    d=scores[a]-scores[b];pos=int((d>0).sum());neg=int((d<0).sum())
    draws=np.random.default_rng(81306).choice(d,(20000,len(d))).mean(axis=1)
    comparisons[a+'_'+b]={'mean_difference':d.mean(),'positive':pos,'negative':neg,'zero':len(d)-pos-neg,
      'one_sided_exact_sign_p':binomtest(pos,pos+neg,.5,alternative='greater').pvalue,
      'paired_speaker_bootstrap_95':np.quantile(draws,[.025,.975]).tolist()}
out={'official_gradient_equivalence':json.loads((rep/'official_profile_summary.json').read_text()),
     'ten_source_speakers_LOSO':rows,'macro_micro':agg,'per_speaker_comparisons':comparisons}
(root/'profile_replication_summary.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
np.savez_compressed(root/'profile_replication_predictions.npz',**preds)
for a in ('prices','moments'):
    with ZipFile(root/('profile_replication_'+a+'.zip'),'w',ZIP_DEFLATED) as z:
        for p in sorted(rep.glob('tprof_'+a+'*')):
            if p.name.endswith('_weights.zip') and 'official' not in p.name:
                with ZipFile(p) as w:z.writestr(p.name.replace('_weights.zip','_8.npz'),w.read('8.npz'))
            else:z.write(p,p.name)
with ZipFile(root/'reduced_coupon_evidence.zip','w',ZIP_DEFLATED) as z:
    for p in sorted(root.glob('reduced_*')):
        if p.name!='reduced_coupon_evidence.zip' and p.is_file():z.write(p,p.name)
(root/'reduced_coupon_summary.json').write_text(json.dumps({k:json.loads((root/('reduced_'+k+'.json')).read_text()) for k in ('native','geometry','price_only','wall_only')},indent=2)+'\n')
