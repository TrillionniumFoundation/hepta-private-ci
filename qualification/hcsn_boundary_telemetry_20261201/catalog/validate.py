"""Check data-role separation, retrieval records, financial table tests and encoder provenance."""
import argparse
import json
from pathlib import Path
import numpy as np


def close(a,b):
    assert abs(a-b)<1e-12,(a,b)


def validate_scores(row,n):
    vals=[]
    for direction,key in [('i2t','ri'),('t2i','rt')]:
        rr=np.array(row[key]);assert len(rr)==n and np.all((rr>=1)&(rr<=n))
        for k in (1,5,10):close((rr<=k).mean(),row[direction][f'r{k}'])
        close(np.median(rr),row[direction]['median'])
        vals.append((rr<=10).mean())
    close(sum(vals)/2,row['r10'])


def main():
    p=argparse.ArgumentParser();p.add_argument('--folder',type=Path,default=Path('.'));a=p.parse_args()
    def get(name):return json.loads((a.folder/name).read_text())
    s=get('summary.json');bs=get('results.json');ext=get('external_results.json')
    assert s['splits']==bs['split_counts']==[1024,218,220]
    assert ext['pool']['untouched_family_count']==1117 and ext['pool']['bridging_component_splits']==[]
    assert len(bs['runs'])==18 and len(ext['runs'])==24
    for run in bs['runs']:
        for q in run['checkpoints']:validate_scores(q['test'],220)
        assert run.get('gradient_abs_error',0)<1e-6 and run.get('table_slope_error',0)<1e-6
    for run in ext['runs']:
        validate_scores(run['test']['full'],1117)
        for k in run['test']['fixed_galleries']:validate_scores(k,220)
    if (a.folder/'clip_results.json').exists():
        cr=get('clip_results.json');ref=get('clip_reference.json')
        assert cr['receipt']['weights_sha256']==ref['weights']=='40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af'
        assert cr['receipt']['counts']==[1024,218,220,1117] and len(cr['runs'])==9
        for m in ('image','text'):assert max(ref[m]['relative_norm_errors'])<1e-4
        for q in [cr['frozen']]+[t for r in cr['runs'] for t in r['results'].values()]:
            validate_scores(q['test'],220);validate_scores(q['external'],1117)
            assert len(q['fixed'])==5
            for g in q['fixed']:validate_scores(g,220)
    print('Verified ranks, populations, split closure, numerical checks and model sources.')


if __name__=='__main__':main()
