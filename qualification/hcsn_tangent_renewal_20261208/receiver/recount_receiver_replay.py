"""Independent metric recount using only the already exported historical replay.

Never reads an original test dataset, fits a model, or changes a candidate.
Bootstrap intervals condition on the three fixed parents and resample speakers.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_ci(differences,speakers):
    names,counts=np.unique(speakers,return_counts=True)
    # Average the fixed parents within each speaker before resampling clusters.
    by_speaker=np.array([differences[:,speakers==name].mean() for name in names])
    draws=np.random.default_rng(81208).integers(len(names),size=(5000,len(names)))
    sample_means=np.take(by_speaker,draws).mean(axis=1)*100
    return np.quantile(sample_means,[.025,.975]),dict(zip(names.tolist(),counts.tolist()))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--results',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    report=json.loads((a.results/'REPLAY_RESULT.json').read_text())
    manifest=json.loads((a.results/'RUN_MANIFEST.json').read_text())
    seal=json.loads((a.results/'SEAL.json').read_text())
    if sha(a.results/'REPLAY_PREDICTIONS.npz')!=report['prediction_sha256']:
        raise ValueError('prediction artifact identity differs')
    if sha(a.results/'SEAL.json')!=report['seal_sha256']:
        raise ValueError('fit seal identity differs')
    projection_path=a.results/'PUBLIC_PROJECTION.json'
    projection=json.loads(projection_path.read_text())['files'] if projection_path.exists() else {}
    omitted_original_byte_checks=[]
    for relative,identity in seal['files'].items():
        observed=sha(a.results/relative)
        if observed==identity:continue
        public=projection.get(relative)
        if relative!='RUN_MANIFEST.json' or public is None or public['original_sha256']!=identity or public['public_sha256']!=observed:
            raise ValueError('sealed fit artifact differs: '+relative)
        omitted_original_byte_checks.append(relative)
    with np.load(a.results/'REPLAY_PREDICTIONS.npz',allow_pickle=False) as z:
        data={key:z[key] for key in z.files}
    seeds=manifest['seeds'];methods=['keep']+list(report['methods'])
    checks=[];correct={};speaker_counts={};per_parent=[]
    def close(name,actual,expected):
        error=float(np.max(np.abs(np.asarray(actual,dtype=float)-np.asarray(expected,dtype=float))))
        if error>1e-10:raise AssertionError(f'{name}: mismatch {error}')
        checks.append({'name':name,'maximum_absolute_error':error})
    rows={(r['method'],r['seed']):r for r in report['per_parent']}
    for method in methods:
        correct[method]={}
        for domain in ('old','new'):
            y=data[domain+'_labels'];speakers=data[domain+'_speakers'];outcomes=[]
            if len(y)!=len(speakers) or not len(y):raise ValueError('invalid exported labels/speakers')
            for seed in seeds:
                logits=data[f'{method}_{seed}_{domain}_scores']
                if logits.shape!=(len(y),10) or not np.isfinite(logits).all():
                    raise ValueError('invalid exported scores')
                accuracy=logits.argmax(1)==y;outcomes.append(accuracy)
                normalized=np.exp(5*(logits-logits.max(axis=1,keepdims=True)))
                normalized/=normalized.sum(axis=1,keepdims=True)
                brier=np.square(normalized-np.eye(10)[y]).sum(axis=1).mean()
                close(f'{method}/{seed}/{domain}/accuracy',accuracy.mean(),rows[(method,seed)][domain+'_accuracy'])
                close(f'{method}/{seed}/{domain}/brier',brier,rows[(method,seed)][domain+'_brier'])
            correct[method][domain]=np.asarray(outcomes,dtype=np.int64)
    for method in methods[1:]:
        metrics=report['methods'][method];deltas={};counts={}
        for domain in ('old','new'):
            deltas[domain]=correct[method][domain]-correct['keep'][domain]
            counts[domain]=deltas[domain].sum(axis=1)
            close(method+'/'+domain+'/aggregate_accuracy',correct[method][domain].mean(),metrics[domain+'_accuracy'])
            close(method+'/'+domain+'/delta_pp',100*deltas[domain].mean(),metrics[domain+'_delta_pp'])
            ci,sizes=independent_ci(deltas[domain],data[domain+'_speakers']);speaker_counts[domain]=sizes
            close(method+'/'+domain+'/speaker_ci',ci,metrics[domain+'_paired_speaker_ci95_pp'])
        passes=(100*counts['new']>=2*correct[method]['new'].shape[1]) & (100*counts['old']>=-2*correct[method]['old'].shape[1])
        if passes.tolist()!=metrics['pass_by_parent']:raise AssertionError('integer-count gate differs: '+method)
        for index,seed in enumerate(seeds):
            per_parent.append({'method':method,'seed':seed,'new_correct_count_change':int(counts['new'][index]),
                'old_correct_count_change':int(counts['old'][index]),'pass':bool(passes[index])})
    for pair,metrics in report['paired'].items():
        left,right=pair.split('_minus_')
        for domain in ('old','new'):
            diff=correct[left][domain]-correct[right][domain]
            ci,_=independent_ci(diff,data[domain+'_speakers'])
            close(pair+'/'+domain+'/delta',diff.mean()*100,metrics[domain]['delta_pp'])
            close(pair+'/'+domain+'/ci',ci,metrics[domain]['speaker_ci95_pp'])
    result={'verified':True,'source_report_sha256':sha(a.results/'REPLAY_RESULT.json'),
        'prediction_sha256':report['prediction_sha256'],'source_seal_sha256':report['seal_sha256'],
        'verification_script_sha256':sha(Path(__file__)),'numeric_checks':len(checks),
        'public_projection_original_byte_checks_omitted':omitted_original_byte_checks,
        'public_projection_scope':'The original operational manifest is unavailable in the public projection; its path-redacted public digest is checked separately. All scientific candidates and numeric outputs retain original identities.',
        'maximum_absolute_error':max(c['maximum_absolute_error'] for c in checks),
        'parents':seeds,'speaker_counts':speaker_counts,'per_parent_gates':per_parent,
        'bootstrap_scope':'5,000 paired speaker-cluster draws, seed 81208; averages the fixed three parents, does not resample parents or represent between-training-seed uncertainty.',
        'bootstrap_balanced_speaker_panels':{domain:len(set(sizes.values()))==1 for domain,sizes in speaker_counts.items()},
        'record_weighted_point_vs_equal_speaker_ci':'They use the same weighting only when each speaker panel has equal record counts.',
        'inputs':'Only sealed fit artifacts and exported historical replay predictions; no original test arrays or new cohort read.'}
    a.out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
