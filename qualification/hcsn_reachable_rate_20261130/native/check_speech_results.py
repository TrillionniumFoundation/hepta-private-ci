"""Recompute reported held scores from all emitted arrays, validate selection and cold crossings."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp


def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def candidate(rows):
    keep=max(r['accuracy'] for r in rows)-.01-1e-12
    return min((r for r in rows if r['accuracy']>=keep),key=lambda r:(r['nll'],r['elapsed_from_entry']))


def main(root,cold):
    report=json.loads((root/'scores.json').read_text())
    c=json.loads((cold/'cold.json').read_text())
    result={};checked=0;seen_checksums=set()
    for seed,data in report.items():
        family={}
        for f in sorted((root/seed).glob('*/*fit.json')):
            meta=json.loads(f.read_text());cl=[]
            for r in meta['checkpoints']:
                path=f.parent/r['file']
                if file_hash(path)!=r['sha256']:raise ValueError(str(path))
                cl.append({**r,'rate':meta['lr']})
            family.setdefault(meta['family'],[]).extend(cl)
        for label,row in data.items():
            if row is None:continue
            z=np.load(root/seed/(label+'_held.npz'),allow_pickle=False);y=z['label'];a=z['logits']
            expected=np.repeat(np.arange(10),220)
            assert np.array_equal(y,expected) and a.shape==(2200,10)
            accuracy=(a.argmax(axis=1)==y).mean()
            nll=(logsumexp(a,axis=1)-a[np.arange(len(y)),y]).mean()
            assert np.isclose(nll,row['held']['nll'],rtol=0,atol=1e-12)
            assert accuracy==row['held']['accuracy']
            checked+=1
            seen_checksums.add(file_hash(root/seed/(label+'_held.npz')))
        for name,rows in family.items():
            k=name+'_selected';chosen=candidate(rows)
            assert chosen['sha256']==data[k]['selected']['sha256']
            if name!='direct':
                chosen=candidate([r for r in rows if r['step']==48])
                assert chosen['sha256']==data[name+'_step48']['selected']['sha256']
        cs=[r for r in c if str(r['seed'])==seed]
        for r in cs:
            name=r['family']
            key=name+('_first_0.0' if name=='direct' else '_first_0.003')
            first=data[key]
            assert r['stopping_step']==first['selected']['step']
            assert r['held']['correct']==first['held']['correct']
            az=np.load(cold/f'{seed}_{name}'/'held.npz')['logits']
            bz=np.load(root/seed/(key+'_held.npz'))['logits']
            assert np.array_equal(az,bz)
    for key in ['direct_selected','bp_selected','hybrid_selected','bp_step48','hybrid_step48','bp_first_0.003']:
        rows=[r[key] for r in report.values()]
        result[key]={'correct':[z['held']['correct'] for z in rows],'mean_accuracy':float(np.mean([z['held']['accuracy'] for z in rows])),
                     'mean_nll':float(np.mean([z['held']['nll'] for z in rows])),'selected_steps':[z['selected']['step'] for z in rows]}
    return {'checked_score_arrays':checked,'distinct_predictive_files':len(seen_checksums),'independent_cold_replays':len(c),'all_cold_logits_bitwise_match_primary_first_crossings':True,'results':result}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path);p.add_argument('cold_output',type=Path)
    a=p.parse_args();print(json.dumps(main(a.output,a.cold_output),indent=2))
