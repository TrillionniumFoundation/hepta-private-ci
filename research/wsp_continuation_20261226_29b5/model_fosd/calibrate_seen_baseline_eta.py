"""Choose inference thresholds from the already observed first study.

This uses only baseline E6 learned-law payoff values for calibration. Source
records also contain other arms/laws; those values are not used. No new world,
model call, policy fitting, candidate selection, or adoption occurs.
"""
import argparse,gzip,hashlib,json,time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
PARENT={"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"}
NAMESPACE="hepta-wsp-29b5/e6-safe-stop-three-arm-holdout-v1"

def run(root):
    cpu,wall=time.process_time(),time.perf_counter()
    mixtures={s:defaultdict(F) for s in ("iid","ood","pooled")};pins=[]
    for split in ("iid","ood"):
        for index in range(128):
            p=root/"worlds"/split/(f"{index:04d}.jsonl.gz")
            raw=p.read_bytes();record=json.loads(gzip.decompress(raw))
            assert record['schema']=='hepta.wsp.three-head-world-pmfs.v1'
            assert record['models']['e6']==PARENT
            assert record['split']==split and record['index']==index
            assert record['name']==f'{NAMESPACE}/{split}/{index}'
            pmf={-F(x):F(probability) for x,probability in record['laws']['learned']['e6']['payoff']}
            assert sum(pmf.values(),F())==1 and all(p>=0 for p in pmf.values())
            for loss,mass in pmf.items():
                mixtures[split][loss]+=mass/128;mixtures['pooled'][loss]+=mass/256
            pins.append({'relative_path':str(p.relative_to(root)),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    selected={};diagnostics={}
    for cohort,pmf in mixtures.items():
        assert sum(pmf.values(),F())==1
        cumulative=F();eta=None;before=F()
        for loss,mass in sorted(pmf.items()):
            before=cumulative;cumulative+=mass
            if cumulative>=F(19,20):eta=loss;break
        assert eta is not None and before<F(19,20)<=cumulative
        value=eta+20*sum((max(loss-eta,F())*mass for loss,mass in pmf.items()),F())
        remaining=F(1,20);tail=F()
        for loss,mass in sorted(pmf.items(),reverse=True):
            used=min(remaining,mass);tail+=loss*used;remaining-=used
            if not remaining:break
        assert not remaining and tail*20==value
        selected[cohort]=str(eta)
        diagnostics[cohort]={'support_atoms':len(pmf),'F_eta_left':str(before),'F_eta':str(cumulative),
            'exact_empirical_baseline_CVaR95':str(value),'eta_display':float(eta)}
    manifest=json.dumps(pins,sort_keys=True,separators=(',',':')).encode()
    result={'schema':'hepta.wsp.prefresh-baseline-eta-calibration.v1','complete':True,
        'source_seen_study_namespace':NAMESPACE,'source_worlds':256,'source_pairs':128,
        'model':PARENT,'law_used':'learned','selection':'smallest exact loss with baseline empirical CDF >= 19/20',
        'same_cohort_eta_for_every_third_study_arm_and_evaluation_law':True,
        'eta_by_cohort':selected,'diagnostics':diagnostics,
        'source_file_identity_list_sha256':hashlib.sha256(manifest).hexdigest(),
        'new_model_calls':0,'new_worlds':0,'policy_or_parameters_changed':False,
        'new_third_study_data_read':False,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall,
        'inference_scope':'Frozen reference thresholds for a later independent sample, not population-optimal thresholds or a quality finding.'}
    return result,pins

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--private-input-manifest',type=Path,required=True);a=p.parse_args()
    r,pins=run(a.root);r['source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
    a.private_input_manifest.write_text(json.dumps(pins,indent=2,sort_keys=True)+'\n')
    print(json.dumps(r))
