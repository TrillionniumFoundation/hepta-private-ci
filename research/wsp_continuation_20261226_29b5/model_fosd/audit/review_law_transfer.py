"""Post-execution descriptive law-transfer check on retained finite-world PMFs.
No inference, policy fitting, model loading, native execution, or new sampling.
Per-world CVaR diagnostics here are not pooled-mixture CVaR estimates.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter,defaultdict
import argparse,gzip,hashlib,json,time
from review_fosd_raw_evidence_v2 import distribution,cdf_review,moments,marginal

def risk(j):
    mass=F(1,20);left=mass;total=F()
    for x,p in sorted(marginal(j).items()):
        use=min(left,p);total-=x*use;left-=use
        if not left:break
    assert left==0
    return total/mass

def run(root):
    cpu,wall=time.process_time(),time.monotonic()
    result=json.loads((root/'RESULT.private.json').read_bytes())
    assert hashlib.sha256((root/'RESULT.private.json').read_bytes()).hexdigest()=='0850c2aee3b792f0003978b2348e5bfa30f16308ab70991ad0057727fda51603'
    agg={}
    for split in ('iid','ood'):
        for index in range(512):
            p=root/'worlds'/split/(f'{index:04d}'+'.jsonl.gz')
            rows=[json.loads(x) for x in gzip.decompress(p.read_bytes()).splitlines() if x]
            assert len(rows)==1
            w=rows[0];assert w['split']==split and w['index']==index
            for law in ('learned','independent'):
                b=distribution(w['laws'][law]['e6']);bm,bn=moments(b);br=risk(b)
                for label in ('fosd_direct','fosd_adam'):
                    c=distribution(w['laws'][law][label]);cm,cn=moments(c);cr=risk(c)
                    margin,gain,cdf=cdf_review(b,c)
                    ds={'mean':cm-bm,'risk_reduction':br-cr,'task_call_reduction':bn-cn}
                    ds['J']=ds['mean']+ds['risk_reduction']/4+ds['task_call_reduction']/100
                    for cohort in (split,'pooled'):
                        key=(law,cohort,label)
                        if key not in agg:agg[key]={'counts':Counter(),'minimum':{},'maximum':{},'first_FOSD_violation':None}
                        a=agg[key];a['counts']['worlds']+=1;a['counts']['FOSD_pass' if margin>=0 else 'FOSD_fail']+=1
                        a['counts']['identical_payoff_distribution' if marginal(b)==marginal(c) else 'changed_payoff_distribution']+=1
                        a['counts']['per_world_joint_pass']+=ds['J']>0 and all(ds[k]>=0 for k in ('mean','risk_reduction','task_call_reduction'))
                        for k,v in ds.items():
                            a['counts'][k+('_positive' if v>0 else '_zero' if v==0 else '_negative')]+=1
                            a['minimum'][k]=min(a['minimum'].get(k,v),v);a['maximum'][k]=max(a['maximum'].get(k,v),v)
                        if margin<0 and a['first_FOSD_violation'] is None:
                            bad=next(x for x in cdf if F(x[3])<0)
                            a['first_FOSD_violation']={'split':split,'index':index,'cdf_threshold':bad[0],'parent_CDF':bad[1],'guarded_CDF':bad[2],'parent_minus_guarded_CDF':bad[3],'mean_gain':str(ds['mean'])}
                        if law=='learned':assert margin>=0 and all(ds[k]>=0 for k in ds)
    rows=[]
    for (law,cohort,label),a in sorted(agg.items()):
        rows.append({'law':law,'cohort':cohort,'candidate':label,'parent':'e6','counts':dict(a['counts']),
        'minimum_improvements':{k:str(v) for k,v in a['minimum'].items()},
        'maximum_improvements':{k:str(v) for k,v in a['maximum'].items()},
        'minimum_display':{k:float(v) for k,v in a['minimum'].items()},
        'maximum_display':{k:float(v) for k,v in a['maximum'].items()},'first_FOSD_violation':a['first_FOSD_violation']})
    return {'schema':'hepta.wsp.posthoc-retained-law-transfer-descriptive-review.v1','passed':True,
    'scope':'Descriptive finite-world distribution audit; no additional population confidence claim; per-world CVaR is not pooled-mixture CVaR.',
    'rows':rows,'root_distribution_comparisons':4096,'input_worlds':1024,'input_pairs':512,
    'result_sha256':hashlib.sha256((root/'RESULT.private.json').read_bytes()).hexdigest(),
    'new_model_calls':0,'new_native_calls':0,'new_worlds':0,'policy_updates':0,
    'posthoc_diagnostic':True,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,
    'review_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=run(a.root);a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'path':str(a.output),'bytes':a.output.stat().st_size,'sha256':hashlib.sha256(a.output.read_bytes()).hexdigest(),'CPU_seconds':out['CPU_seconds'],'pooled':[r for r in out['rows'] if r['cohort']=='pooled']}))
