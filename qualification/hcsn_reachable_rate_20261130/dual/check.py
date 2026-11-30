"""Independently recompute per-query AP for the entire official evaluation cohort."""
import json
from pathlib import Path
import hashlib

import numpy as np


ROOT=Path(__file__).resolve().parent


def average_precision(score,labels,query_label):
    indices=np.argsort(-score,kind='stable')
    positive=np.flatnonzero(labels[indices]==query_label)
    return np.mean(np.arange(1,len(positive)+1)/(1+positive))


def main():
    p=ROOT/'run'
    result=json.loads((ROOT/'results.json').read_text())
    labels=[np.load(p/(m+'_labels.npy')) for m in ['speech','vision']]
    reports={}
    candidates = dict(result['results'])
    crossed = ROOT/'crossed.json'
    if crossed.exists():
        candidates.update(json.loads(crossed.read_text())['results'])
    for name,counts in candidates.items():
        vs=[np.load(p/(mod+'_'+name+'.npy')) for mod in ('speech','vision')]
        for mod,v in zip(('speech','vision'),vs):
            filename=f'{mod}_{name}.npy'
            sha=hashlib.sha256((p/filename).read_bytes()).hexdigest()
            if filename in result['prediction_sha256']:
                assert sha==result['prediction_sha256'][filename]
            assert np.isfinite(v).all()
        emb=[]
        for v in vs:
            z=v.astype(np.float64)
            z-=z.mean(1,keepdims=True)
            emb.append(z/np.sqrt(np.einsum('ij,ij->i',z,z))[:,None])
        similarity=emb[0]@emb[1].T
        errs=[]
        for y,g,scores,d in ((labels[0],labels[1],similarity,'speech_to_image'),
                            (labels[1],labels[0],similarity.T,'image_to_speech')):
            for c in range(10):
                idx=np.flatnonzero(y==c)
                ap=np.mean([average_precision(scores[j],g,c) for j in idx])
                errs.append(abs(ap-counts[d]['per_class_ap'][c]))
        assert max(errs)<1e-10
        reports[name]=dict(fully_recomputed_per_class_ap_max_difference=float(max(errs)))
    (ROOT/'verification.json').write_text(json.dumps(reports,indent=2)+'\n')


if __name__=='__main__':main()
